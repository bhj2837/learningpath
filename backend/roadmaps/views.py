import logging
from datetime import timedelta

from django.conf import settings
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .ai import GenerationError
from .generation import (
    RESOURCE_TYPES,
    expire_stale_generations,
    regenerate_week,
    start_generation,
)
from .models import Checklist, Roadmap, Week
from .serializers import (
    ChecklistSerializer,
    RoadmapListSerializer,
    RoadmapSerializer,
    WeekSerializer,
)

logger = logging.getLogger(__name__)

# AI 생성 입력 허용 범위. 프론트는 /meta API로 이 값을 받아 쓴다 (하드코딩 금지).
MIN_WEEKS, MAX_WEEKS = Roadmap.MIN_WEEKS, Roadmap.MAX_WEEKS
MIN_DAILY_HOURS, MAX_DAILY_HOURS, DAILY_HOURS_STEP = 0.5, 8, 0.5
MAX_GOAL_LENGTH = 500
MAX_INSTRUCTION_LENGTH = 200

VALID_CATEGORIES = {value for value, _ in Roadmap.CATEGORY_CHOICES}
VALID_LEVELS = {value for value, _ in Roadmap.LEVEL_CHOICES}

class OwnedByUserMixin:
    """
    요청자가 소유한 로드맵에 속한 객체만 노출한다.

    ⚠️ roadmaps 앱에 ViewSet을 추가할 때는 반드시 이 믹스인을 상속하거나
       동등한 소유자 필터를 직접 구현할 것. 누락 시 IDOR 취약점이 된다.
    """

    owner_lookup = None  # 예: "roadmap__user", "week__roadmap__user"

    def get_queryset(self):
        return self.queryset.filter(**{self.owner_lookup: self.request.user})


class RoadmapViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """
    로드맵은 generate로만 만든다 (일반 POST 생성 없음).
    수정은 제목·학습 상태만 가능하다 (serializers.ROADMAP_WRITABLE_FIELDS).
    """

    permission_classes = [permissions.IsAuthenticated]

    def get_serializer_class(self):
        return RoadmapListSerializer if self.action == "list" else RoadmapSerializer

    def get_queryset(self):
        expire_stale_generations(self.request.user)
        queryset = Roadmap.objects.filter(user=self.request.user)
        if self.action == "list":
            # 목록은 주차 내용 없이 진도 집계만 DB에서 계산한다
            return queryset.annotate(
                total_checklists=Count("weeks__checklists"),
                completed_checklists=Count(
                    "weeks__checklists", filter=Q(weeks__checklists__is_completed=True)
                ),
            )
        # 상세는 중첩 직렬화(weeks → checklists)로 인한 N+1 쿼리를 막는다
        return queryset.prefetch_related("weeks__checklists")

    @action(detail=False, methods=["get"])
    def meta(self, request):
        """생성 화면이 쓰는 선택지·입력 범위. 백엔드가 단일 출처다."""
        return Response(
            {
                "categories": [value for value, _ in Roadmap.CATEGORY_CHOICES],
                "levels": [value for value, _ in Roadmap.LEVEL_CHOICES],
                "statuses": [
                    {"value": value, "label": label} for value, label in Roadmap.STATUS_CHOICES
                ],
                "resource_types": sorted(RESOURCE_TYPES),
                "duration_weeks": {"min": MIN_WEEKS, "max": MAX_WEEKS, "step": 1},
                "daily_hours": {
                    "min": MIN_DAILY_HOURS,
                    "max": MAX_DAILY_HOURS,
                    "step": DAILY_HOURS_STEP,
                },
                "max_goal_length": MAX_GOAL_LENGTH,
                "daily_generation_limit": settings.ROADMAP_DAILY_LIMIT,
            }
        )

    def get_throttles(self):
        # AI 호출은 건당 비용이 발생하므로 재시도도 같은 한도를 공유한다
        if self.action in ("generate", "retry"):
            self.throttle_scope = "roadmap_generate"
        return super().get_throttles()

    @action(detail=False, methods=["post"])
    def generate(self, request):
        """
        AI 로드맵 생성을 시작한다.

        생성은 백그라운드에서 진행되므로 즉시 202와 pending 상태의 로드맵을 돌려준다.
        프론트는 상세 API를 폴링해 generation_status가 바뀌기를 기다린다.
        """
        params, error = self._validate_generate_input(request.data)
        if error:
            return Response({"error": error}, status=status.HTTP_400_BAD_REQUEST)

        if not settings.ANTHROPIC_API_KEY and not settings.ROADMAP_FAKE_AI:
            logger.error("ANTHROPIC_API_KEY가 설정되지 않았습니다.")
            return Response(
                {"error": "AI 서비스가 설정되지 않았습니다. 관리자에게 문의해주세요."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        limit_error = self._daily_limit_error(request.user)
        if limit_error:
            return limit_error

        roadmap = Roadmap.objects.create(
            user=request.user,
            title=params["goal"][:200],
            generation_status=Roadmap.GENERATION_PENDING,
            start_date=timezone.localdate(),
            **params,
        )
        start_generation(roadmap.id)
        roadmap.refresh_from_db()
        return Response(self.get_serializer(roadmap).data, status=status.HTTP_202_ACCEPTED)

    @action(detail=True, methods=["post"])
    def retry(self, request, pk=None):
        """생성에 실패한 로드맵을 같은 입력으로 다시 생성한다."""
        roadmap = self.get_object()
        if roadmap.generation_status != Roadmap.GENERATION_FAILED:
            return Response(
                {"error": "생성에 실패한 로드맵만 다시 시도할 수 있습니다."},
                status=status.HTTP_409_CONFLICT,
            )
        roadmap.generation_status = Roadmap.GENERATION_PENDING
        roadmap.generation_error = ""
        roadmap.save(update_fields=["generation_status", "generation_error", "updated_at"])
        start_generation(roadmap.id)
        roadmap.refresh_from_db()
        return Response(self.get_serializer(roadmap).data, status=status.HTTP_202_ACCEPTED)

    @staticmethod
    def _daily_limit_error(user):
        """프로세스·재시작과 무관하게 DB 기준으로 사용자별 하루 생성 수를 제한한다."""
        since = timezone.now() - timedelta(days=1)
        used = Roadmap.objects.filter(user=user, created_at__gte=since).count()
        if used >= settings.ROADMAP_DAILY_LIMIT:
            limit = settings.ROADMAP_DAILY_LIMIT
            return Response(
                {"error": f"로드맵은 하루 {limit}개까지 생성할 수 있습니다."},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )
        return None

    @staticmethod
    def _validate_generate_input(data):
        """AI 호출 전에 입력을 검증한다(비용·토큰 남용 방지)."""
        goal = (data.get("goal") or "").strip()
        category = (data.get("category") or "").strip()

        if not goal or not category:
            return None, "goal과 category는 필수입니다."
        if len(goal) > MAX_GOAL_LENGTH:
            return None, f"학습 목표는 {MAX_GOAL_LENGTH}자 이내로 입력해주세요."
        if category not in VALID_CATEGORIES:
            return None, f"카테고리는 {', '.join(sorted(VALID_CATEGORIES))} 중 하나여야 합니다."

        current_level = (data.get("current_level") or "초급").strip()
        if current_level not in VALID_LEVELS:
            return None, f"현재 수준은 {', '.join(sorted(VALID_LEVELS))} 중 하나여야 합니다."

        try:
            duration_weeks = int(data.get("duration_weeks", 12))
            daily_hours = float(data.get("daily_hours", 2))
        except (TypeError, ValueError):
            return None, "duration_weeks와 daily_hours는 숫자여야 합니다."

        if not MIN_WEEKS <= duration_weeks <= MAX_WEEKS:
            return None, f"학습 기간은 {MIN_WEEKS}~{MAX_WEEKS}주 사이여야 합니다."
        if not MIN_DAILY_HOURS <= daily_hours <= MAX_DAILY_HOURS:
            return None, (
                f"하루 학습 시간은 {MIN_DAILY_HOURS}~{MAX_DAILY_HOURS}시간 사이여야 합니다."
            )

        return {
            "goal": goal,
            "category": category,
            "duration_weeks": duration_weeks,
            "daily_hours": daily_hours,
            "current_level": current_level,
        }, None


class WeekViewSet(
    OwnedByUserMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """주차는 AI가 만든다. 사용자는 제목·설명 등 내용만 고칠 수 있다 (생성·삭제 없음)."""

    def get_throttles(self):
        if self.action == "regenerate":
            self.throttle_scope = "roadmap_generate"
        return super().get_throttles()

    @action(detail=True, methods=["post"])
    def regenerate(self, request, pk=None):
        """이 주차만 AI로 다시 만든다. instruction으로 원하는 방향을 덧붙일 수 있다."""
        week = self.get_object()
        if week.roadmap.generation_status != Roadmap.GENERATION_READY:
            return Response(
                {"error": "로드맵 생성이 끝난 뒤에 다시 만들 수 있습니다."},
                status=status.HTTP_409_CONFLICT,
            )
        instruction = str(request.data.get("instruction") or "").strip()
        if len(instruction) > MAX_INSTRUCTION_LENGTH:
            return Response(
                {"error": f"요청 사항은 {MAX_INSTRUCTION_LENGTH}자 이내로 입력해주세요."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            week = regenerate_week(week, instruction)
        except GenerationError as exc:
            return Response({"error": exc.user_message}, status=status.HTTP_502_BAD_GATEWAY)

        week.roadmap.sync_status_with_progress()
        week = self.get_queryset().prefetch_related("checklists").get(pk=week.pk)
        return Response(self.get_serializer(week).data)

    queryset = Week.objects.all()
    serializer_class = WeekSerializer
    permission_classes = [permissions.IsAuthenticated]
    owner_lookup = "roadmap__user"


class ChecklistViewSet(OwnedByUserMixin, viewsets.ModelViewSet):
    """체크리스트 항목은 추가·수정·삭제할 수 있다. 완료 여부는 toggle_complete로만 바꾼다."""

    queryset = Checklist.objects.all()
    serializer_class = ChecklistSerializer
    permission_classes = [permissions.IsAuthenticated]
    owner_lookup = "week__roadmap__user"

    @action(detail=True, methods=["post"])
    def toggle_complete(self, request, pk=None):
        checklist = self.get_object()
        checklist.is_completed = not checklist.is_completed
        checklist.completed_at = timezone.now() if checklist.is_completed else None
        checklist.save(update_fields=["is_completed", "completed_at"])

        roadmap = checklist.week.roadmap
        roadmap.sync_status_with_progress()
        # 프론트가 로드맵 상태 배지를 바로 갱신할 수 있도록 함께 돌려준다
        return Response({**self.get_serializer(checklist).data, "roadmap_status": roadmap.status})

    def perform_create(self, serializer):
        checklist = serializer.save()
        checklist.week.roadmap.sync_status_with_progress()

    def perform_destroy(self, instance):
        roadmap = instance.week.roadmap
        instance.delete()
        roadmap.sync_status_with_progress()
