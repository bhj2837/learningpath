"""
로드맵 AI 생성을 요청 스레드 밖에서 실행한다.

흐름: generate API가 Roadmap(generation_status=pending)을 만들고 즉시 202를 반환
→ 백그라운드 스레드가 Claude를 호출해 주차·체크리스트를 채우고 ready로 바꾼다
→ 프론트는 상세 화면에서 pending인 동안 폴링한다.

포트폴리오 규모에 맞춰 별도 큐(Redis/Celery) 없이 프로세스 내 스레드 풀을 쓴다.
프로세스가 재시작되면 진행 중이던 작업은 사라지므로, 오래된 pending은
expire_stale_generations()가 failed로 정리하고 사용자는 재시도할 수 있다.
"""

import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from django.conf import settings
from django.db import close_old_connections, transaction
from django.utils import timezone

from .ai import GenerationError, request_roadmap_plan, request_week_plan
from .models import Checklist, Roadmap, Week

logger = logging.getLogger(__name__)

# 프론트(constants.js RESOURCE_ICONS)가 렌더링할 수 있는 자료 형태
RESOURCE_TYPES = {"video", "article", "course", "book", "docs"}

# 이 시간이 지나도 pending이면 작업이 유실된 것으로 본다
STALE_AFTER = timedelta(minutes=10)

_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="roadmap-gen")


def _planners():
    """실제 Claude 호출 함수, 또는 로컬 데모·E2E용 가짜 함수를 고른다."""
    if settings.ROADMAP_FAKE_AI:
        from .fake_ai import fake_roadmap_plan, fake_week_plan

        return fake_roadmap_plan, fake_week_plan
    return request_roadmap_plan, request_week_plan


def start_generation(roadmap_id: int) -> None:
    """생성 작업을 예약한다. 테스트에서는 요청 안에서 바로 실행한다."""
    if settings.ROADMAP_GENERATION_INLINE:
        run_generation(roadmap_id)
    else:
        _executor.submit(_run_in_thread, roadmap_id)


def _run_in_thread(roadmap_id: int) -> None:
    close_old_connections()
    try:
        run_generation(roadmap_id)
    finally:
        close_old_connections()


def run_generation(roadmap_id: int) -> None:
    roadmap = Roadmap.objects.filter(id=roadmap_id).first()
    if roadmap is None:  # 생성 중에 삭제됨
        return

    try:
        plan = _planners()[0](_prompt_params(roadmap))
        _persist_plan(roadmap_id, plan)
    except GenerationError as exc:
        _mark_failed(roadmap_id, exc.user_message)
    except Exception:
        logger.exception("로드맵 생성 중 예기치 못한 오류")
        _mark_failed(roadmap_id, "로드맵 생성에 실패했습니다. 다시 시도해주세요.")


def _prompt_params(roadmap) -> dict:
    return {
        "goal": roadmap.goal,
        "category": roadmap.category,
        "duration_weeks": roadmap.duration_weeks,
        "daily_hours": float(roadmap.daily_hours),
        "current_level": roadmap.current_level,
    }


def regenerate_week(week, instruction: str = "") -> Week:
    """
    한 주차만 AI로 다시 만든다. 주차 하나는 출력이 작아 요청 안에서 동기로 처리한다.

    제목·설명·자료·프로젝트·체크리스트를 모두 교체하며, 기존 체크리스트 완료 기록은 사라진다.
    실패하면 GenerationError를 그대로 올려 보내고 기존 내용은 유지된다.
    """
    roadmap = week.roadmap
    outline = [f"{w.week_number}주차: {w.title}" for w in roadmap.weeks.all()]
    plan = _planners()[1](
        _prompt_params(roadmap), week.week_number, outline, week.title, instruction
    )

    with transaction.atomic():
        fields = _week_fields(plan)
        for name, value in fields.items():
            setattr(week, name, value)
        week.save(update_fields=list(fields))
        week.checklists.all().delete()
        _create_checklists(week, plan.get("checklists", []))
    return week


def _week_fields(week_data: dict) -> dict:
    try:
        estimated_hours = max(0, int(week_data.get("estimated_hours", 10)))
    except (TypeError, ValueError):
        estimated_hours = 10
    return {
        "title": str(week_data.get("title", ""))[:200],
        "description": str(week_data.get("description", "")),
        "estimated_hours": estimated_hours,
        "resources": normalize_resources(week_data.get("resources")),
        "project_suggestion": str(week_data.get("project_suggestion", "")),
    }


def _create_checklists(week, contents) -> None:
    Checklist.objects.bulk_create(
        [Checklist(week=week, content=str(content)[:500]) for content in contents if content]
    )


def _mark_failed(roadmap_id: int, message: str) -> None:
    Roadmap.objects.filter(id=roadmap_id).update(
        generation_status=Roadmap.GENERATION_FAILED,
        generation_error=message[:200],
        updated_at=timezone.now(),
    )


def expire_stale_generations(user) -> None:
    """유실된 작업(서버 재시작 등)으로 영원히 pending에 머무는 로드맵을 정리한다."""
    Roadmap.objects.filter(
        user=user,
        generation_status=Roadmap.GENERATION_PENDING,
        updated_at__lt=timezone.now() - STALE_AFTER,
    ).update(
        generation_status=Roadmap.GENERATION_FAILED,
        generation_error="생성이 시간 안에 끝나지 않았습니다. 다시 시도해주세요.",
    )


def normalize_resources(raw):
    """
    AI가 돌려준 학습 자료를 프론트가 렌더링할 수 있는 형태로 정규화한다.

    구조화 출력으로 스키마는 보장되지만, URL 스킴과 길이는 여기서 한 번 더 막는다.
    """
    if not isinstance(raw, list):
        return []

    normalized = []
    for item in raw:
        if isinstance(item, str):
            title, url, type_ = item.strip(), "", "docs"
        elif isinstance(item, dict):
            title = str(item.get("title") or item.get("name") or "").strip()
            url = str(item.get("url") or "").strip()
            type_ = str(item.get("type") or "docs").strip().lower()
        else:
            continue

        if not title:
            continue
        if not url.startswith(("http://", "https://")):
            url = ""
        normalized.append(
            {
                "title": title[:200],
                "url": url[:500],
                "type": type_ if type_ in RESOURCE_TYPES else "docs",
            }
        )
    return normalized


@transaction.atomic
def _persist_plan(roadmap_id: int, plan: dict) -> None:
    """AI 응답을 저장한다. 중간 실패 시 주차·체크리스트는 전부 롤백된다."""
    roadmap = Roadmap.objects.select_for_update().filter(id=roadmap_id).first()
    if roadmap is None:
        return

    # 재시도일 수 있으므로 이전 시도의 잔재를 지운다
    roadmap.weeks.all().delete()

    seen_week_numbers = set()
    for index, week_data in enumerate(plan.get("weeks", []), start=1):
        # 모델이 주차 번호를 중복/누락해도 유니크 제약을 위반하지 않도록 보정
        try:
            week_number = int(week_data.get("week_number", index))
        except (TypeError, ValueError):
            week_number = index
        if week_number < 1 or week_number in seen_week_numbers:
            week_number = max(seen_week_numbers, default=0) + 1
        seen_week_numbers.add(week_number)

        week = Week.objects.create(
            roadmap=roadmap, week_number=week_number, **_week_fields(week_data)
        )
        _create_checklists(week, week_data.get("checklists", []))

    roadmap.title = str(plan.get("roadmap_title") or roadmap.goal)[:200]
    roadmap.generation_status = Roadmap.GENERATION_READY
    roadmap.generation_error = ""
    roadmap.save(update_fields=["title", "generation_status", "generation_error", "updated_at"])
