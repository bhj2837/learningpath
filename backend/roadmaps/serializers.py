from rest_framework import serializers

from .models import Checklist, Roadmap, Week


class OwnedRelationMixin:
    """
    관계 필드(roadmap/week)가 요청자 소유인지 검증한다.

    ViewSet의 get_queryset() 필터만으로는 쓰기 요청에서 남의 객체를 FK로
    지정하는 것을 막지 못하므로 여기서 한 번 더 확인한다.
    """

    owner_field = None  # 검증할 관계 필드명
    owner_path = None  # 해당 객체에서 User까지의 경로

    def validate(self, attrs):
        related = attrs.get(self.owner_field)
        if related is not None:
            request = self.context.get("request")
            owner = related
            for part in self.owner_path.split("__"):
                owner = getattr(owner, part)
            if not request or owner != request.user:
                raise serializers.ValidationError(
                    {self.owner_field: "접근 권한이 없습니다."}
                )
        return super().validate(attrs)


class ChecklistSerializer(OwnedRelationMixin, serializers.ModelSerializer):
    owner_field = "week"
    owner_path = "roadmap__user"

    class Meta:
        model = Checklist
        fields = "__all__"
        # 완료 여부는 toggle_complete로만 바꾼다 (completed_at 일관성 보장)
        read_only_fields = ("id", "is_completed", "completed_at")

    def update(self, instance, validated_data):
        # 항목을 다른 주차로 옮기는 것은 지원하지 않는다
        validated_data.pop("week", None)
        return super().update(instance, validated_data)


class WeekSerializer(serializers.ModelSerializer):
    checklists = ChecklistSerializer(many=True, read_only=True)

    class Meta:
        model = Week
        fields = "__all__"
        # 주차 구성(소속 로드맵·번호·자료)은 AI 생성 결과로만 정해진다
        read_only_fields = ("id", "roadmap", "week_number", "resources")


# 사용자가 수정할 수 있는 로드맵 필드. 나머지(목표·기간 등)는 생성 입력이라 고정한다.
ROADMAP_WRITABLE_FIELDS = ("title", "status", "start_date")


class RoadmapListSerializer(serializers.ModelSerializer):
    """대시보드 카드용. 주차 내용 없이 진도 집계만 담는다 (집계는 쿼리에서 annotate)."""

    total_checklists = serializers.IntegerField(read_only=True)
    completed_checklists = serializers.IntegerField(read_only=True)

    class Meta:
        model = Roadmap
        exclude = ("user",)
        read_only_fields = [
            f.name for f in Roadmap._meta.fields if f.name not in ROADMAP_WRITABLE_FIELDS
        ]


class RoadmapSerializer(serializers.ModelSerializer):
    """상세 화면용. 주차와 체크리스트를 중첩해서 담는다."""

    weeks = WeekSerializer(many=True, read_only=True)
    total_checklists = serializers.SerializerMethodField()
    completed_checklists = serializers.SerializerMethodField()

    class Meta:
        model = Roadmap
        exclude = ("user",)
        read_only_fields = [
            f.name for f in Roadmap._meta.fields if f.name not in ROADMAP_WRITABLE_FIELDS
        ]

    def get_total_checklists(self, obj) -> int:
        return sum(len(week.checklists.all()) for week in obj.weeks.all())

    def get_completed_checklists(self, obj) -> int:
        return sum(
            1
            for week in obj.weeks.all()
            for item in week.checklists.all()
            if item.is_completed
        )
