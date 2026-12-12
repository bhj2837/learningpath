from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Checklist, Roadmap, Week


def results_of(response):
    """페이지네이션 적용 여부와 무관하게 목록 결과를 꺼낸다."""
    data = response.data
    return data["results"] if isinstance(data, dict) and "results" in data else data


class RoadmapTestMixin:
    def setUp(self):
        # 스로틀 카운터는 캐시에 남아 테스트 간에 누적되므로 매번 비운다.
        cache.clear()
        self.owner = User.objects.create_user(username="owner", password="Owner!pass123")
        self.other = User.objects.create_user(username="other", password="Other!pass123")

        self.roadmap = Roadmap.objects.create(
            user=self.owner,
            title="React 배우기",
            goal="React 배우기",
            category="개발",
            duration_weeks=4,
            daily_hours=2,
            current_level="초급",
        )
        self.week = Week.objects.create(
            roadmap=self.roadmap,
            week_number=1,
            title="1주차",
            description="설명",
            estimated_hours=10,
        )
        self.checklist = Checklist.objects.create(week=self.week, content="항목1")

    def auth(self, user):
        self.client.force_authenticate(user=user)


class OwnershipIsolationTests(RoadmapTestMixin, APITestCase):
    """다른 사용자의 데이터에 접근할 수 없어야 한다 (IDOR 회귀 방지)."""

    def test_other_user_cannot_list_roadmaps(self):
        self.auth(self.other)
        res = self.client.get("/api/roadmaps/roadmaps/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(results_of(res)), 0)

    def test_other_user_cannot_retrieve_roadmap(self):
        self.auth(self.other)
        res = self.client.get(f"/api/roadmaps/roadmaps/{self.roadmap.id}/")
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_other_user_cannot_retrieve_week(self):
        self.auth(self.other)
        res = self.client.get(f"/api/roadmaps/weeks/{self.week.id}/")
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_other_user_cannot_edit_week(self):
        self.auth(self.other)
        res = self.client.patch(
            f"/api/roadmaps/weeks/{self.week.id}/", {"title": "침입"}, format="json"
        )
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)
        self.week.refresh_from_db()
        self.assertEqual(self.week.title, "1주차")

    def test_other_user_cannot_delete_checklist(self):
        self.auth(self.other)
        res = self.client.delete(f"/api/roadmaps/checklists/{self.checklist.id}/")
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)
        self.assertTrue(Checklist.objects.filter(id=self.checklist.id).exists())

    def test_other_user_cannot_toggle_checklist(self):
        self.auth(self.other)
        res = self.client.post(
            f"/api/roadmaps/checklists/{self.checklist.id}/toggle_complete/"
        )
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)
        self.checklist.refresh_from_db()
        self.assertFalse(self.checklist.is_completed)

    def test_other_user_cannot_patch_roadmap_status(self):
        self.auth(self.other)
        res = self.client.patch(
            f"/api/roadmaps/roadmaps/{self.roadmap.id}/",
            {"status": "completed"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)
        self.roadmap.refresh_from_db()
        self.assertEqual(self.roadmap.status, "in_progress")

    def test_cannot_attach_checklist_to_foreign_week(self):
        """FK로 남의 주차를 지정하는 쓰기 요청은 거부되어야 한다."""
        self.auth(self.other)
        res = self.client.post(
            "/api/roadmaps/checklists/",
            {"week": self.week.id, "content": "침입"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Checklist.objects.filter(content="침입").exists())

    def test_owner_can_toggle_checklist(self):
        self.auth(self.owner)
        url = f"/api/roadmaps/checklists/{self.checklist.id}/toggle_complete/"

        res = self.client.post(url)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.checklist.refresh_from_db()
        self.assertTrue(self.checklist.is_completed)
        self.assertIsNotNone(self.checklist.completed_at)

        # 다시 토글하면 완료 시각도 함께 비워져야 한다
        self.client.post(url)
        self.checklist.refresh_from_db()
        self.assertFalse(self.checklist.is_completed)
        self.assertIsNone(self.checklist.completed_at)

    def test_owner_can_patch_roadmap_status(self):
        """상세 페이지의 상태 드롭다운이 의존하는 동작."""
        self.auth(self.owner)
        res = self.client.patch(
            f"/api/roadmaps/roadmaps/{self.roadmap.id}/",
            {"status": "completed"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.roadmap.refresh_from_db()
        self.assertEqual(self.roadmap.status, "completed")

    def test_patch_cannot_reassign_owner(self):
        self.auth(self.owner)
        res = self.client.patch(
            f"/api/roadmaps/roadmaps/{self.roadmap.id}/",
            {"user": self.other.id},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.roadmap.refresh_from_db()
        self.assertEqual(self.roadmap.user, self.owner)

    def test_deleting_roadmap_cascades(self):
        self.auth(self.owner)
        res = self.client.delete(f"/api/roadmaps/roadmaps/{self.roadmap.id}/")
        self.assertEqual(res.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Week.objects.filter(id=self.week.id).exists())
        self.assertFalse(Checklist.objects.filter(id=self.checklist.id).exists())

    def test_anonymous_is_rejected(self):
        res = self.client.get("/api/roadmaps/roadmaps/")
        self.assertIn(
            res.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )


class ApiSurfaceTests(RoadmapTestMixin, APITestCase):
    """프론트가 쓰지 않는 쓰기 경로가 데이터 정합성을 깨지 않도록 막혀 있어야 한다."""

    def setUp(self):
        super().setUp()
        self.auth(self.owner)

    def test_list_is_lightweight_with_progress_counts(self):
        self.client.post(f"/api/roadmaps/checklists/{self.checklist.id}/toggle_complete/")
        res = self.client.get("/api/roadmaps/roadmaps/")
        item = results_of(res)[0]
        self.assertNotIn("weeks", item)
        self.assertEqual(item["total_checklists"], 1)
        self.assertEqual(item["completed_checklists"], 1)
        self.assertIn("count", res.data)  # 프론트 페이지네이션이 의존

    def test_list_query_count_does_not_grow_with_roadmaps(self):
        for i in range(5):
            Roadmap.objects.create(
                user=self.owner, title=f"r{i}", goal="g", category="개발",
                duration_weeks=1, daily_hours=1, current_level="초급",
            )
        # stale 정리 + count + 목록 = 로드맵 수와 무관한 상수 개수
        with self.assertNumQueries(3):
            self.client.get("/api/roadmaps/roadmaps/")

    def test_plain_create_is_not_allowed(self):
        res = self.client.post(
            "/api/roadmaps/roadmaps/",
            {"title": "x", "goal": "x", "category": "개발", "duration_weeks": 1,
             "daily_hours": 1, "current_level": "초급"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_patch_only_changes_title_and_status(self):
        res = self.client.patch(
            f"/api/roadmaps/roadmaps/{self.roadmap.id}/",
            {"title": "새 제목", "goal": "바뀌면 안 됨", "duration_weeks": 16},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.roadmap.refresh_from_db()
        self.assertEqual(self.roadmap.title, "새 제목")
        self.assertEqual(self.roadmap.goal, "React 배우기")
        self.assertEqual(self.roadmap.duration_weeks, 4)

    def test_weeks_cannot_be_created_or_deleted(self):
        res = self.client.post(
            "/api/roadmaps/weeks/",
            {"roadmap": self.roadmap.id, "week_number": 9, "title": "t",
             "description": "d", "estimated_hours": 1},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
        res = self.client.delete(f"/api/roadmaps/weeks/{self.week.id}/")
        self.assertEqual(res.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_week_patch_keeps_structure(self):
        res = self.client.patch(
            f"/api/roadmaps/weeks/{self.week.id}/",
            {"title": "고친 제목", "week_number": 7},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.week.refresh_from_db()
        self.assertEqual(self.week.title, "고친 제목")
        self.assertEqual(self.week.week_number, 1)

    def test_checklist_completion_only_via_toggle(self):
        res = self.client.patch(
            f"/api/roadmaps/checklists/{self.checklist.id}/",
            {"is_completed": True, "content": "고친 항목"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.checklist.refresh_from_db()
        self.assertEqual(self.checklist.content, "고친 항목")
        self.assertFalse(self.checklist.is_completed)

    def test_meta_matches_model_choices(self):
        res = self.client.get("/api/roadmaps/roadmaps/meta/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["categories"], [v for v, _ in Roadmap.CATEGORY_CHOICES])
        self.assertEqual(res.data["levels"], [v for v, _ in Roadmap.LEVEL_CHOICES])
        self.assertEqual(res.data["duration_weeks"]["max"], Roadmap.MAX_WEEKS)
        self.assertEqual(
            set(res.data["resource_types"]), {"video", "article", "course", "book", "docs"}
        )


GENERATE_URL = "/api/roadmaps/roadmaps/generate/"
PLAN_PATH = "roadmaps.generation.request_roadmap_plan"


def make_plan(weeks=None, title="테스트 로드맵"):
    if weeks is None:
        weeks = [
            {
                "week_number": 1,
                "title": "A",
                "description": "d",
                "estimated_hours": 5,
                "resources": [{"title": "문서", "url": "https://example.com", "type": "docs"}],
                "project_suggestion": "p",
                "checklists": ["c1", "c2"],
            }
        ]
    return {"roadmap_title": title, "weeks": weeks}


class GenerateInputValidationTests(RoadmapTestMixin, APITestCase):
    """AI를 호출하기 전에 입력이 검증되어야 한다 (비용 남용 방지)."""

    URL = GENERATE_URL

    def setUp(self):
        super().setUp()
        self.auth(self.owner)

    def _assert_rejected(self, payload):
        with patch(PLAN_PATH) as mock_plan:
            res = self.client.post(self.URL, payload, format="json")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        mock_plan.assert_not_called()

    def test_missing_goal_does_not_call_api(self):
        self._assert_rejected({"category": "개발"})

    def test_excessive_duration_is_rejected(self):
        self._assert_rejected({"goal": "React", "category": "개발", "duration_weeks": 9999})

    def test_overlong_goal_is_rejected(self):
        self._assert_rejected({"goal": "가" * 501, "category": "개발"})

    def test_non_numeric_duration_is_rejected(self):
        self._assert_rejected({"goal": "React", "category": "개발", "duration_weeks": "네주"})

    def test_unknown_category_is_rejected(self):
        """프론트 선택지에 없는 값이 저장돼 카드 색상 매칭이 깨지는 것을 막는다."""
        self._assert_rejected({"goal": "React", "category": "machine learning"})

    def test_unknown_level_is_rejected(self):
        self._assert_rejected({"goal": "React", "category": "개발", "current_level": "expert"})


@override_settings(ANTHROPIC_API_KEY="test-key-not-real", ROADMAP_GENERATION_INLINE=True)
class GenerateFlowTests(RoadmapTestMixin, APITestCase):
    """생성은 202 + pending으로 시작하고, 작업이 끝나면 ready/failed로 바뀐다."""

    def setUp(self):
        super().setUp()
        self.auth(self.owner)

    def _generate(self, **overrides):
        payload = {"goal": "테스트", "category": "개발", "duration_weeks": 2, "daily_hours": 2}
        payload.update(overrides)
        return self.client.post(GENERATE_URL, payload, format="json")

    def test_success_marks_ready_and_saves_weeks(self):
        with patch(PLAN_PATH, return_value=make_plan()):
            res = self._generate()

        self.assertEqual(res.status_code, status.HTTP_202_ACCEPTED)
        created = Roadmap.objects.get(id=res.data["id"])
        self.assertEqual(created.user, self.owner)
        self.assertEqual(created.generation_status, Roadmap.GENERATION_READY)
        self.assertEqual(created.title, "테스트 로드맵")
        self.assertEqual(created.weeks.count(), 1)
        self.assertEqual(Checklist.objects.filter(week__roadmap=created).count(), 2)

    def test_duplicate_week_numbers_do_not_break_unique_constraint(self):
        """모델이 주차 번호를 중복 반환해도 저장이 실패하지 않아야 한다."""
        week = make_plan()["weeks"][0]
        plan = make_plan(weeks=[dict(week, week_number=2), dict(week, week_number=2)])
        with patch(PLAN_PATH, return_value=plan):
            res = self._generate()

        created = Roadmap.objects.get(id=res.data["id"])
        self.assertEqual(created.generation_status, Roadmap.GENERATION_READY)
        self.assertEqual(sorted(w.week_number for w in created.weeks.all()), [2, 3])

    def test_malformed_resources_are_normalized(self):
        """자료 형식이 어긋나도 상세 페이지가 렌더링할 수 있어야 한다."""
        week = dict(
            make_plan()["weeks"][0],
            resources=[
                "문자열 자료",
                {"name": "키가 다른 자료", "url": "javascript:alert(1)", "type": "무엇"},
                {"title": "정상 자료", "url": "https://example.com", "type": "video"},
                12345,
            ],
        )
        with patch(PLAN_PATH, return_value=make_plan(weeks=[week])):
            res = self._generate()

        resources = Week.objects.get(roadmap_id=res.data["id"]).resources
        self.assertEqual(len(resources), 3)  # 숫자 항목은 버려진다
        for item in resources:
            self.assertEqual(set(item), {"title", "url", "type"})
            self.assertIn(item["type"], {"video", "article", "course", "book", "docs"})
            self.assertTrue(item["url"] == "" or item["url"].startswith("https://"))

    def test_generation_error_marks_failed_with_message(self):
        from .ai import GenerationError

        with patch(PLAN_PATH, side_effect=GenerationError("AI 응답을 해석하지 못했습니다.")):
            res = self._generate()

        self.assertEqual(res.status_code, status.HTTP_202_ACCEPTED)
        created = Roadmap.objects.get(id=res.data["id"])
        self.assertEqual(created.generation_status, Roadmap.GENERATION_FAILED)
        self.assertIn("해석하지 못했습니다", created.generation_error)
        self.assertEqual(created.weeks.count(), 0)

    def test_unexpected_error_does_not_leak_internals(self):
        with patch(PLAN_PATH, side_effect=RuntimeError("api_key=sk-ant-super-secret")):
            res = self._generate()

        detail = self.client.get(f"/api/roadmaps/roadmaps/{res.data['id']}/")
        self.assertEqual(detail.data["generation_status"], Roadmap.GENERATION_FAILED)
        self.assertNotIn("sk-ant", str(detail.data))

    def test_retry_regenerates_failed_roadmap(self):
        from .ai import GenerationError

        with patch(PLAN_PATH, side_effect=GenerationError("실패")):
            roadmap_id = self._generate().data["id"]
        with patch(PLAN_PATH, return_value=make_plan()):
            res = self.client.post(f"/api/roadmaps/roadmaps/{roadmap_id}/retry/")

        self.assertEqual(res.status_code, status.HTTP_202_ACCEPTED)
        roadmap = Roadmap.objects.get(id=roadmap_id)
        self.assertEqual(roadmap.generation_status, Roadmap.GENERATION_READY)
        self.assertEqual(roadmap.generation_error, "")
        self.assertEqual(roadmap.weeks.count(), 1)

    def test_retry_rejected_unless_failed(self):
        with patch(PLAN_PATH) as mock_plan:
            res = self.client.post(f"/api/roadmaps/roadmaps/{self.roadmap.id}/retry/")
        self.assertEqual(res.status_code, status.HTTP_409_CONFLICT)
        mock_plan.assert_not_called()

    def test_other_user_cannot_retry(self):
        self.roadmap.generation_status = Roadmap.GENERATION_FAILED
        self.roadmap.save()
        self.auth(self.other)
        with patch(PLAN_PATH) as mock_plan:
            res = self.client.post(f"/api/roadmaps/roadmaps/{self.roadmap.id}/retry/")
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)
        mock_plan.assert_not_called()

    @override_settings(ROADMAP_DAILY_LIMIT=2)
    def test_daily_limit_is_enforced(self):
        # setUp에서 만든 로드맵 1개 + 생성 1개 = 2개 → 다음 요청은 거절
        with patch(PLAN_PATH, return_value=make_plan()) as mock_plan:
            self.assertEqual(self._generate().status_code, status.HTTP_202_ACCEPTED)
            res = self._generate()
        self.assertEqual(res.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertEqual(mock_plan.call_count, 1)

    def test_stale_pending_is_expired_on_read(self):
        """서버 재시작으로 유실된 작업이 영원히 '생성 중'에 머물지 않아야 한다."""
        from datetime import timedelta

        from django.utils import timezone

        Roadmap.objects.filter(id=self.roadmap.id).update(
            generation_status=Roadmap.GENERATION_PENDING,
            updated_at=timezone.now() - timedelta(hours=1),
        )
        res = self.client.get(f"/api/roadmaps/roadmaps/{self.roadmap.id}/")
        self.assertEqual(res.data["generation_status"], Roadmap.GENERATION_FAILED)

    @override_settings(ANTHROPIC_API_KEY=None)
    def test_missing_api_key_returns_503(self):
        with patch(PLAN_PATH) as mock_plan:
            res = self._generate()
        self.assertEqual(res.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        mock_plan.assert_not_called()

    def test_generation_status_is_read_only(self):
        res = self.client.patch(
            f"/api/roadmaps/roadmaps/{self.roadmap.id}/",
            {"generation_status": "failed"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.roadmap.refresh_from_db()
        self.assertEqual(self.roadmap.generation_status, Roadmap.GENERATION_READY)


@override_settings(ANTHROPIC_API_KEY="test-key-not-real")
class ClaudeResponseHandlingTests(APITestCase):
    """Claude 응답의 stop_reason별 처리를 고정한다 (실제 API는 호출하지 않는다)."""

    PARAMS = {
        "goal": "React",
        "category": "개발",
        "duration_weeks": 2,
        "daily_hours": 2.0,
        "current_level": "초급",
    }

    def _call_with(self, stop_reason, parsed_output=None):
        from types import SimpleNamespace

        from . import ai

        message = SimpleNamespace(
            stop_reason=stop_reason,
            parsed_output=parsed_output,
            usage=SimpleNamespace(input_tokens=10, output_tokens=20),
        )
        with patch("roadmaps.ai.anthropic.Anthropic") as mock_client:
            stream = mock_client.return_value.messages.stream.return_value.__enter__.return_value
            stream.get_final_message.return_value = message
            result = ai.request_roadmap_plan(self.PARAMS)
        return result, mock_client

    def test_parsed_output_is_returned_as_dict(self):
        from .ai import RoadmapPlan

        plan = RoadmapPlan.model_validate(make_plan())
        result, mock_client = self._call_with("end_turn", plan)
        self.assertEqual(result["roadmap_title"], "테스트 로드맵")
        kwargs = mock_client.return_value.messages.stream.call_args.kwargs
        self.assertIs(kwargs["output_format"], RoadmapPlan)

    def test_truncated_response_raises_user_facing_error(self):
        from .ai import GenerationError

        with self.assertRaises(GenerationError) as ctx:
            self._call_with("max_tokens")
        self.assertIn("기간을 줄여", ctx.exception.user_message)

    def test_refusal_raises_user_facing_error(self):
        from .ai import GenerationError

        with self.assertRaises(GenerationError):
            self._call_with("refusal")

    def test_api_error_is_wrapped(self):
        import anthropic
        import httpx2

        from . import ai
        from .ai import GenerationError

        request = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
        error = anthropic.APIConnectionError(request=request)
        with patch("roadmaps.ai.anthropic.Anthropic") as mock_client:
            mock_client.return_value.messages.stream.side_effect = error
            with self.assertRaises(GenerationError):
                ai.request_roadmap_plan(self.PARAMS)


WEEK_PLAN_PATH = "roadmaps.generation.request_week_plan"


class ProductFeatureTests(RoadmapTestMixin, APITestCase):
    """Phase 3: 직접 수정, 주차 재생성, 진도 기반 상태, 시작일."""

    def setUp(self):
        super().setUp()
        self.auth(self.owner)

    def _toggle(self, checklist):
        return self.client.post(f"/api/roadmaps/checklists/{checklist.id}/toggle_complete/")

    def test_completing_all_items_marks_roadmap_completed_and_back(self):
        res = self._toggle(self.checklist)
        self.assertEqual(res.data["roadmap_status"], "completed")
        self.roadmap.refresh_from_db()
        self.assertEqual(self.roadmap.status, "completed")

        res = self._toggle(self.checklist)
        self.assertEqual(res.data["roadmap_status"], "in_progress")

    def test_paused_status_is_not_overridden(self):
        Roadmap.objects.filter(id=self.roadmap.id).update(status="paused")
        res = self._toggle(self.checklist)
        self.assertEqual(res.data["roadmap_status"], "paused")

    def test_adding_item_to_completed_roadmap_reopens_it(self):
        self._toggle(self.checklist)
        res = self.client.post(
            "/api/roadmaps/checklists/", {"week": self.week.id, "content": "추가"}, format="json"
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.roadmap.refresh_from_db()
        self.assertEqual(self.roadmap.status, "in_progress")

    def test_start_date_is_editable(self):
        res = self.client.patch(
            f"/api/roadmaps/roadmaps/{self.roadmap.id}/",
            {"start_date": "2026-12-14"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["start_date"], "2026-12-14")

    @override_settings(ANTHROPIC_API_KEY="test-key-not-real", ROADMAP_GENERATION_INLINE=True)
    def test_generate_sets_start_date_to_today(self):
        from django.utils import timezone

        with patch(PLAN_PATH, return_value=make_plan()):
            res = self.client.post(
                GENERATE_URL, {"goal": "t", "category": "개발", "duration_weeks": 1}, format="json"
            )
        self.assertEqual(res.data["start_date"], timezone.localdate().isoformat())

    def test_regenerate_week_replaces_content(self):
        self._toggle(self.checklist)
        new_week = dict(make_plan()["weeks"][0], title="새 1주차", checklists=["n1", "n2", "n3"])
        with patch(WEEK_PLAN_PATH, return_value=new_week) as mock_plan:
            res = self.client.post(
                f"/api/roadmaps/weeks/{self.week.id}/regenerate/",
                {"instruction": "실습 위주로"},
                format="json",
            )

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["title"], "새 1주차")
        self.assertEqual(res.data["week_number"], 1)
        self.assertEqual([c["content"] for c in res.data["checklists"]], ["n1", "n2", "n3"])
        args = mock_plan.call_args.args
        self.assertEqual(args[1], 1)  # week_number
        self.assertEqual(args[4], "실습 위주로")  # instruction
        # 새 항목은 미완료이므로 로드맵은 다시 진행중
        self.roadmap.refresh_from_db()
        self.assertEqual(self.roadmap.status, "in_progress")

    def test_regenerate_failure_keeps_existing_content(self):
        from .ai import GenerationError

        with patch(WEEK_PLAN_PATH, side_effect=GenerationError("AI 서비스 응답에 실패했습니다.")):
            res = self.client.post(f"/api/roadmaps/weeks/{self.week.id}/regenerate/")
        self.assertEqual(res.status_code, status.HTTP_502_BAD_GATEWAY)
        self.week.refresh_from_db()
        self.assertEqual(self.week.title, "1주차")
        self.assertTrue(Checklist.objects.filter(id=self.checklist.id).exists())

    def test_regenerate_rejects_long_instruction(self):
        with patch(WEEK_PLAN_PATH) as mock_plan:
            res = self.client.post(
                f"/api/roadmaps/weeks/{self.week.id}/regenerate/",
                {"instruction": "가" * 201},
                format="json",
            )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        mock_plan.assert_not_called()

    def test_other_user_cannot_regenerate_week(self):
        self.auth(self.other)
        with patch(WEEK_PLAN_PATH) as mock_plan:
            res = self.client.post(f"/api/roadmaps/weeks/{self.week.id}/regenerate/")
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)
        mock_plan.assert_not_called()


@override_settings(
    ANTHROPIC_API_KEY=None, ROADMAP_FAKE_AI=True, ROADMAP_GENERATION_INLINE=True
)
class FakeAiModeTests(RoadmapTestMixin, APITestCase):
    """키 없이 데모·E2E를 돌리는 가짜 AI 모드."""

    def setUp(self):
        super().setUp()
        self.auth(self.owner)
        patcher = patch("roadmaps.fake_ai.DELAY_SECONDS", 0)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_generates_without_api_key(self):
        res = self.client.post(
            GENERATE_URL, {"goal": "Rust", "category": "개발", "duration_weeks": 3}, format="json"
        )
        roadmap = Roadmap.objects.get(id=res.data["id"])
        self.assertEqual(roadmap.generation_status, Roadmap.GENERATION_READY)
        self.assertEqual(roadmap.weeks.count(), 3)

    def test_fail_keyword_simulates_failure(self):
        res = self.client.post(
            GENERATE_URL, {"goal": "FAIL", "category": "개발", "duration_weeks": 1}, format="json"
        )
        roadmap = Roadmap.objects.get(id=res.data["id"])
        self.assertEqual(roadmap.generation_status, Roadmap.GENERATION_FAILED)
