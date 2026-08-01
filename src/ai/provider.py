from datetime import date

from openai import AsyncOpenAI

from src.ai.fallback import build_template_message
from src.ai.prompts import SYSTEM_PROMPT, build_user_prompt
from src.config import settings
from src.core.custom_logging import get_logger
from src.leave_requests.enums import MessageSource

log = get_logger(__name__)

_client: AsyncOpenAI | None = None


def _get_client() -> AsyncOpenAI:
    """Lazily build the OpenAI-compatible client.

    `settings.AI_BASE_URL` points at any OpenAI-compatible endpoint
    (OpenRouter, OpenAI, Gemini, Claude...). The approval status change must
    never depend on this succeeding, so the client is built cheaply and all
    failures are handled by the caller's fallback path.
    """
    global _client
    if _client is None:
        _client = AsyncOpenAI(
            api_key=settings.AI_API_KEY or "not-set",
            base_url=settings.AI_BASE_URL,
            timeout=20.0,
            max_retries=0,
        )
    return _client


async def generate_approval_message(
    employee_name: str,
    start_date: date,
    end_date: date,
    manager_name: str,
) -> tuple[str, MessageSource]:
    """Generate an approval message with the AI provider.

    Never raises: on any provider failure (timeout, rate limit, bad key,
    empty response) it falls back to a deterministic template and reports
    `MessageSource.template`.
    """
    try:
        client = _get_client()
        response = await client.chat.completions.create(
            model=settings.AI_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": build_user_prompt(
                        employee_name, start_date, end_date, manager_name
                    ),
                },
            ],
            max_tokens=150,
            temperature=0.7,
        )
        content = response.choices[0].message.content
        if content is None or not content.strip():
            raise ValueError("empty response from AI provider")

        return content.strip(), MessageSource.ai
    except Exception:
        log.warning("ai.fallback_to_template", exc_info=True)
        return (
            build_template_message(employee_name, start_date, end_date, manager_name),
            MessageSource.template,
        )
