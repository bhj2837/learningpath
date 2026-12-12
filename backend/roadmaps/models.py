from django.contrib.auth.models import User
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Roadmap(models.Model):
    """사용자의 학습 로드맵. 주차(Week)와 체크리스트(Checklist)를 가진다."""

    # AI 생성은 백그라운드에서 진행된다. 프론트는 pending인 동안 상세 화면을 폴링한다.
    GENERATION_PENDING = "pending"
    GENERATION_READY = "ready"
    GENERATION_FAILED = "failed"
    GENERATION_STATUS_CHOICES = [
        (GENERATION_PENDING, "생성 중"),
        (GENERATION_READY, "생성 완료"),
        (GENERATION_FAILED, "생성 실패"),
    ]

    MIN_WEEKS, MAX_WEEKS = 1, 16

    STATUS_CHOICES = [
        ("in_progress", "진행중"),
        ("completed", "완료"),
        ("paused", "일시중지"),
    ]
    # ⚠️ 아래 두 목록은 frontend/lib/constants.js와 반드시 일치시킬 것.
    CATEGORY_CHOICES = [
        ("개발", "개발"),
        ("디자인", "디자인"),
        ("언어", "언어"),
        ("비즈니스", "비즈니스"),
        ("기타", "기타"),
    ]
    LEVEL_CHOICES = [
        ("입문", "입문"),
        ("초급", "초급"),
        ("중급", "중급"),
        ("고급", "고급"),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="roadmaps")
    title = models.CharField(max_length=200)
    goal = models.TextField()
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES)
    duration_weeks = models.IntegerField(
        validators=[MinValueValidator(MIN_WEEKS), MaxValueValidator(MAX_WEEKS)]
    )
    daily_hours = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        validators=[MinValueValidator(0), MaxValueValidator(24)],
    )
    current_level = models.CharField(max_length=50, choices=LEVEL_CHOICES)
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default="in_progress"
    )
    # 1주차가 시작되는 날. 주차별 날짜와 "이번 주" 표시에 쓴다.
    start_date = models.DateField(null=True, blank=True)
    generation_status = models.CharField(
        max_length=10, choices=GENERATION_STATUS_CHOICES, default=GENERATION_READY
    )
    generation_error = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "-created_at"])]

    def __str__(self) -> str:
        return f"{self.title} ({self.user.username})"

    def sync_status_with_progress(self) -> None:
        """
        체크리스트를 모두 끝내면 '완료', 완료 상태에서 하나라도 해제하면 '진행중'으로 맞춘다.
        '일시중지'는 사용자가 직접 고른 상태이므로 건드리지 않는다.
        """
        items = Checklist.objects.filter(week__roadmap=self)
        total = items.count()
        if total == 0:
            return
        all_done = not items.filter(is_completed=False).exists()
        if all_done and self.status == "in_progress":
            self.status = "completed"
        elif not all_done and self.status == "completed":
            self.status = "in_progress"
        else:
            return
        self.save(update_fields=["status", "updated_at"])


class Week(models.Model):
    roadmap = models.ForeignKey(
        Roadmap, on_delete=models.CASCADE, related_name="weeks"
    )
    week_number = models.IntegerField(validators=[MinValueValidator(1)])
    title = models.CharField(max_length=200)
    description = models.TextField()
    estimated_hours = models.IntegerField(validators=[MinValueValidator(0)])
    resources = models.JSONField(default=list)
    project_suggestion = models.TextField(blank=True)

    class Meta:
        ordering = ["week_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["roadmap", "week_number"], name="unique_week_per_roadmap"
            )
        ]

    def __str__(self) -> str:
        return f"{self.roadmap.title} - Week {self.week_number}: {self.title}"


class Checklist(models.Model):
    week = models.ForeignKey(Week, on_delete=models.CASCADE, related_name="checklists")
    content = models.CharField(max_length=500)
    is_completed = models.BooleanField(default=False)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["id"]

    def __str__(self) -> str:
        return self.content
