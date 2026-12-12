"""
Claude API로 학습 로드맵 초안을 받아오는 모듈.

- Structured outputs(`output_format=RoadmapPlan`)로 응답 스키마를 강제하므로
  더 이상 텍스트에서 JSON을 잘라내지 않는다.
- `stop_reason`을 확인해 잘린 응답(`max_tokens`)과 거절(`refusal`)을 구분한다.
- 주차 수에 따라 출력량이 커지므로 스트리밍으로 받는다(HTTP 타임아웃 방지).

⚠️ API 키나 프롬프트 전문을 로그로 남기지 말 것. 토큰 사용량만 기록한다.
"""

import logging
from typing import Literal

import anthropic
from django.conf import settings
from pydantic import BaseModel, ValidationError

logger = logging.getLogger(__name__)


# 프론트(constants.js RESOURCE_ICONS)가 렌더링할 수 있는 자료 형태
ResourceType = Literal["video", "article", "course", "book", "docs"]


class ResourcePlan(BaseModel):
    title: str
    url: str
    type: ResourceType


class WeekPlan(BaseModel):
    week_number: int
    title: str
    description: str
    estimated_hours: int
    resources: list[ResourcePlan]
    project_suggestion: str
    checklists: list[str]


class RoadmapPlan(BaseModel):
    roadmap_title: str
    weeks: list[WeekPlan]


SYSTEM_PROMPT = """당신은 학습 로드맵 설계 전문가입니다.
학습자의 목표·수준·가용 시간에 맞춰 현실적인 주차별 커리큘럼을 한국어로 작성합니다.

작성 원칙:
- 주차는 앞 주차의 내용을 전제로 점진적으로 심화되게 배치합니다.
- 각 주차의 예상 학습 시간(estimated_hours)은 하루 학습 시간 × 7을 넘지 않게 잡습니다.
- 학습 자료는 공식 문서, 널리 알려진 강의·도서처럼 실제로 존재한다고 확신하는 것만 적습니다.
  URL이 확실하지 않으면 url을 빈 문자열로 둡니다. 지어낸 링크는 학습자에게 해가 됩니다.
- 체크리스트는 그 주차를 마쳤는지 스스로 확인할 수 있는 구체적인 행동으로 씁니다.
- 실습 프로젝트는 그 주차에 배운 내용만으로 완성할 수 있는 크기로 제안합니다."""

USER_PROMPT_TEMPLATE = """다음 학습자를 위한 로드맵을 만들어 주세요.

목표: {goal}
카테고리: {category}
기간: {duration_weeks}주
하루 학습 시간: {daily_hours}시간
현재 수준: {current_level}

정확히 {duration_weeks}개의 주차를 week_number 1부터 순서대로 만들고,
주차마다 설명(200자 이내), 학습 자료 2~3개, 실습 프로젝트 1개, 체크리스트 3개를 포함하세요."""


class GenerationError(Exception):
    """사용자에게 보여줄 수 있는 메시지를 가진 생성 실패."""

    def __init__(self, user_message: str):
        super().__init__(user_message)
        self.user_message = user_message


def _max_tokens_for(duration_weeks: int) -> int:
    # 주차당 한국어 출력 약 600~900 토큰 + 사고(thinking) 여유분
    return min(64000, 8000 + 1500 * duration_weeks)


WEEK_PROMPT_TEMPLATE = """다음 학습자의 로드맵에서 {week_number}주차 하나만 다시 만들어 주세요.

목표: {goal}
카테고리: {category}
기간: {duration_weeks}주
하루 학습 시간: {daily_hours}시간
현재 수준: {current_level}

전체 주차 구성(앞뒤 흐름을 유지하세요):
{outline}

현재 {week_number}주차 내용: {current_title}
{instruction_block}
week_number는 {week_number}로 두고, 설명(200자 이내), 학습 자료 2~3개, 실습 프로젝트 1개,
체크리스트 3개를 포함하세요."""


def _call_structured(output_format, user_prompt: str, max_tokens: int):
    """구조화 출력으로 Claude를 호출하고 파싱된 Pydantic 객체를 돌려준다."""
    if not settings.ANTHROPIC_API_KEY:
        logger.error("ANTHROPIC_API_KEY가 설정되지 않았습니다.")
        raise GenerationError("AI 서비스가 설정되지 않았습니다. 관리자에게 문의해주세요.")

    client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
    try:
        with client.messages.stream(
            model=settings.ANTHROPIC_MODEL,
            max_tokens=max_tokens,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_prompt}],
            output_format=output_format,
            output_config={"effort": settings.ANTHROPIC_EFFORT},
        ) as stream:
            message = stream.get_final_message()
    except anthropic.RateLimitError as exc:
        logger.warning("Anthropic rate limit: %s", type(exc).__name__)
        raise GenerationError("요청이 많아 잠시 후 다시 시도해주세요.") from exc
    except (anthropic.APIStatusError, anthropic.APIConnectionError) as exc:
        logger.exception("Anthropic API 호출 실패")
        raise GenerationError("AI 서비스 응답에 실패했습니다. 잠시 후 다시 시도해주세요.") from exc
    except (ValidationError, ValueError) as exc:
        logger.exception("AI 응답 파싱 실패")
        raise GenerationError("AI 응답을 해석하지 못했습니다. 다시 시도해주세요.") from exc

    usage = getattr(message, "usage", None)
    if usage is not None:
        logger.info(
            "claude call schema=%s model=%s stop=%s input_tokens=%s output_tokens=%s",
            output_format.__name__,
            settings.ANTHROPIC_MODEL,
            message.stop_reason,
            usage.input_tokens,
            usage.output_tokens,
        )

    if message.stop_reason == "refusal":
        raise GenerationError(
            "이 목표로는 로드맵을 만들 수 없습니다. 목표를 바꿔서 다시 시도해주세요."
        )
    if message.stop_reason == "max_tokens":
        raise GenerationError(
            "로드맵이 너무 길어 생성이 중단됐습니다. 기간을 줄여 다시 시도해주세요."
        )

    parsed = getattr(message, "parsed_output", None)
    if parsed is None:
        logger.error("구조화 응답이 비어 있음 stop=%s", message.stop_reason)
        raise GenerationError("AI 응답을 해석하지 못했습니다. 다시 시도해주세요.")
    return parsed


def _as_dict(parsed) -> dict:
    return parsed.model_dump() if isinstance(parsed, BaseModel) else parsed


def request_roadmap_plan(params: dict) -> dict:
    """
    Claude에게 로드맵 초안을 요청해 dict로 돌려준다.

    실패하면 GenerationError(사용자용 메시지)를 던진다. 내부 오류 내용은 로그에만 남긴다.
    """
    prompt = USER_PROMPT_TEMPLATE.format(**params)
    return _as_dict(
        _call_structured(RoadmapPlan, prompt, _max_tokens_for(params["duration_weeks"]))
    )


def request_week_plan(
    params: dict, week_number: int, outline: list[str], current_title: str, instruction: str
) -> dict:
    """로드맵의 한 주차만 다시 만든다. 앞뒤 주차 제목을 함께 줘서 흐름을 유지한다."""
    instruction_block = f"학습자의 요청: {instruction}\n" if instruction else ""
    prompt = WEEK_PROMPT_TEMPLATE.format(
        **params,
        week_number=week_number,
        outline="\n".join(outline),
        current_title=current_title,
        instruction_block=instruction_block,
    )
    return _as_dict(_call_structured(WeekPlan, prompt, 8000))
