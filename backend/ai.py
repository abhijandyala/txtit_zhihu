"""One place for every OpenAI call Bridge makes.

- ask_json:      structured answers (gpt-6.2-sol), checked against a Pydantic model
- embed:         meaning-search vectors (text-embedding-3-small, 1536 numbers each)
- quick_yes_no:  fast, cheap yes/no checks (gpt-6-luna)

The OpenAI client retries rate limits and server errors itself (MAX_RETRIES) and gives up
after TIMEOUT_S. Every call is logged with its model, tokens and time.
"""
import logging
import time
from typing import Optional, Sequence, Type, TypeVar

from openai import AsyncOpenAI
from pydantic import BaseModel

from settings import settings

logger = logging.getLogger("bridge.ai")

BRAIN_MODEL = "gpt-6.2-sol"
FAST_MODEL = "gpt-6-luna"
EMBED_MODEL = "text-embedding-3-small"
EMBED_DIM = 1536
TIMEOUT_S = 40   # per attempt; with the retries a dead or stuck service gives up in about 2 minutes, never hangs
MAX_RETRIES = 2
EMBED_BATCH = 100

T = TypeVar("T", bound=BaseModel)

_client: Optional[AsyncOpenAI] = None


class AIError(RuntimeError):
    """The model could not give a usable answer (refusal, cut off, or unreadable)."""


class AIUnavailable(AIError):
    """OpenAI is down, too slow or rate-limiting us: the user sees a friendly message, nothing is left half done."""


UNAVAILABLE = "The AI service is busy or unreachable right now. Please try again in a minute."
_client_key: tuple = ()


def client() -> AsyncOpenAI:
    global _client, _client_key
    key = (settings.openai_api_key, settings.openai_base_url)
    if _client is None or key != _client_key:
        settings.require("OPENAI_API_KEY")
        _client = AsyncOpenAI(api_key=settings.openai_api_key, base_url=settings.openai_base_url or None,
                              timeout=TIMEOUT_S, max_retries=MAX_RETRIES)
        _client_key = key
    return _client


def _unavailable(e: Exception) -> AIUnavailable:
    import openai
    kind = ("rate limited" if isinstance(e, openai.RateLimitError) else "timed out" if isinstance(e, openai.APITimeoutError)
            else "unreachable" if isinstance(e, openai.APIConnectionError) else f"error {getattr(e, 'status_code', '')}")
    logger.warning(f"OpenAI {kind}: {type(e).__name__}: {str(e)[:160]}")
    return AIUnavailable(UNAVAILABLE)


def _log(kind: str, model: str, started: float, usage) -> None:
    ms = int((time.monotonic() - started) * 1000)
    if usage is None:
        logger.info(f"ai.{kind} model={model} {ms}ms")
        return
    prompt = getattr(usage, "prompt_tokens", None)
    total = getattr(usage, "total_tokens", None)
    out = getattr(usage, "completion_tokens", None)
    logger.info(f"ai.{kind} model={model} tokens_in={prompt} tokens_out={out} total={total} {ms}ms")


async def ask_json(system: str, user: str, schema: Type[T], *, model: str = BRAIN_MODEL) -> T:
    """Ask for an answer shaped exactly like `schema` (a Pydantic model) and return it validated."""
    import guard
    await guard.before_ai()
    started = time.monotonic()
    import openai
    try:
        resp = await client().chat.completions.parse(
            model=model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            response_format=schema,
        )
    except (openai.APIConnectionError, openai.APITimeoutError, openai.RateLimitError, openai.InternalServerError) as e:
        raise _unavailable(e) from e
    _log("ask_json", model, started, resp.usage)
    if resp.usage:
        await guard.note_spend(guard.token_cost(model, resp.usage.prompt_tokens or 0, resp.usage.completion_tokens or 0))
    msg = resp.choices[0].message
    if getattr(msg, "refusal", None):
        raise AIError(f"The model refused: {msg.refusal}")
    if msg.parsed is None:
        raise AIError("The model's answer could not be read as the expected JSON")
    return _clean(msg.parsed, schema)


def _no_nul(v):
    if isinstance(v, str):
        return v.replace("\x00", "")
    if isinstance(v, list):
        return [_no_nul(x) for x in v]
    if isinstance(v, dict):
        return {k: _no_nul(x) for k, x in v.items()}
    return v


def _clean(parsed: T, schema: Type[T]) -> T:
    """Answers can echo odd characters from web pages or emails; NUL can't be stored in Postgres, so it goes."""
    dumped = parsed.model_dump()
    cleaned = _no_nul(dumped)
    return parsed if cleaned == dumped else schema.model_validate(cleaned)


async def embed(texts: Sequence[str]) -> list[list[float]]:
    """Vectors for each text, in the same order. Batches large lists."""
    import guard
    await guard.before_ai()
    items = [t if t.strip() else " " for t in texts]
    out: list[list[float]] = []
    for i in range(0, len(items), EMBED_BATCH):
        started = time.monotonic()
        import openai
        try:
            resp = await client().embeddings.create(model=EMBED_MODEL, input=items[i:i + EMBED_BATCH])
        except (openai.APIConnectionError, openai.APITimeoutError, openai.RateLimitError, openai.InternalServerError) as e:
            raise _unavailable(e) from e
        _log("embed", EMBED_MODEL, started, resp.usage)
        if resp.usage:
            await guard.note_spend(guard.token_cost(EMBED_MODEL, resp.usage.prompt_tokens or 0, 0))
        out.extend(d.embedding for d in sorted(resp.data, key=lambda d: d.index))
    return out


class _YesNo(BaseModel):
    reason: str  # asked for first: a short reason makes the yes/no far more reliable
    answer: bool


async def quick_yes_no(question: str, context: str = "") -> bool:
    """A fast yes/no judgement, e.g. "Do these two lessons contradict each other?"."""
    user = f"{question}\n\n{context}".strip()
    result = await ask_json(
        "Answer the question with yes (true) or no (false). Judge by meaning, not wording: "
        "two texts that say the same thing in different words count as the same. "
        "Give a one-sentence reason first, then the answer.",
        user, _YesNo, model=FAST_MODEL,
    )
    return result.answer
