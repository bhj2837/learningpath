import logging
from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .generation import expire_stale_generations, start_generation
from .models import Checklist, Roadmap, Week
from .serializers import ChecklistSerializer, RoadmapSerializer, WeekSerializer

logger = logging.getLogger(__name__)

# AI 생성 입력 허용 범위 (프론트 슬라이더 범위와 일치시킬 것)
MIN_WEEKS, MAX_WEEKS = 1, 16
MIN_DAILY_HOURS, MAX_DAILY_HOURS = 0.5, 12
MAX_GOAL_LENGTH = 500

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


class RoadmapViewSet(viewsets.ModelViewSet):
    serializer_class = RoadmapSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        expire_stale_generations(self.request.user)
        # 중첩 직렬화(weeks → checklists)로 인한 N+1 쿼리 방지
        return Roadmap.objects.filter(user=self.request.user).prefetch_related(
            "weeks__checklists"
        )

    def get_throttles(self):
        # AI 호출은 건당 비용이 발생하므로 재시도도 같은 한도를 공유한다
        if self.action in ("generate", "retry"):
            self.throttle_scope = "roadmap_generate"
        return super().get_throttles()

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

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

        if not settings.ANTHROPIC_API_KEY:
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


class WeekViewSet(OwnedByUserMixin, viewsets.ModelViewSet):
    queryset = Week.objects.all()
    serializer_class = WeekSerializer
    permission_classes = [permissions.IsAuthenticated]
    owner_lookup = "roadmap__user"


class ChecklistViewSet(OwnedByUserMixin, viewsets.ModelViewSet):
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
        serializer = self.get_serializer(checklist)
        return Response(serializer.data)
