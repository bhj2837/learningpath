"""
API 키 없이 전체 흐름을 돌려 보기 위한 가짜 AI 응답 (로컬 데모·E2E 테스트 전용).

ROADMAP_FAKE_AI=True 이고 DEBUG=True일 때만 쓰인다. 운영(DEBUG=False)에서는 켤 수 없다.
목표에 "FAIL"이 들어 있으면 생성 실패를 흉내 내 실패·재시도 화면을 확인할 수 있다.
"""

import time

from .ai import GenerationError

DELAY_SECONDS = 2


def _week(week_number: int, title: str, instruction: str = "") -> dict:
    suffix = f" ({instruction})" if instruction else ""
    return {
        "week_number": week_number,
        "title": f"{title}{suffix}",
        "description": f"{week_number}주차에는 {title}을(를) 학습합니다.",
        "estimated_hours": 6,
        "resources": [
            {"title": "공식 문서", "url": "https://example.com/docs", "type": "docs"},
            {"title": "입문 강의", "url": "", "type": "course"},
        ],
        "project_suggestion": f"{title}을(를) 활용한 작은 프로젝트 만들기",
        "checklists": [f"{title} 개념 정리", f"{title} 예제 따라 하기", "학습 내용 회고 작성"],
    }


def fake_roadmap_plan(params: dict) -> dict:
    time.sleep(DELAY_SECONDS)
    if "FAIL" in params["goal"]:
        raise GenerationError("AI 응답을 해석하지 못했습니다. 다시 시도해주세요.")
    weeks = [_week(n, f"{n}주차 핵심 주제") for n in range(1, params["duration_weeks"] + 1)]
    return {"roadmap_title": f"{params['goal']} 로드맵", "weeks": weeks}


def fake_week_plan(params, week_number, outline, current_title, instruction) -> dict:
    time.sleep(DELAY_SECONDS / 2)
    return _week(week_number, "새로 구성한 주제", instruction)
