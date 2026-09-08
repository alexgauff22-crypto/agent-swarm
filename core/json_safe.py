import json
import re
import asyncio
import logging
from functools import wraps
from typing import Callable, Optional

logger = logging.getLogger(__name__)
_semaphore = asyncio.Semaphore(5)

def _clean(raw: str) -> str:
    raw = raw.strip()
    raw = re.sub(r"^```json\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)
    raw = re.sub(r"^```\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)
    raw = raw.strip()
    raw = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]",
                 lambda m: "" if m.group() not in "\n\r\t" else m.group(), raw)
    return raw

def _extract(text: str) -> Optional[str]:
    s, e = text.find("{"), text.rfind("}")
    if s != -1 and e != -1 and e > s:
        return text[s:e+1]
    s, e = text.find("["), text.rfind("]")
    if s != -1 and e != -1 and e > s:
        return text[s:e+1]
    return None

async def safe_json_call(
    call_llm: Callable,
    agent_name: str,
    max_retries: int = 3,
    fallback: Optional[dict] = None,
    delay: float = 2.0
) -> dict:
    async with _semaphore:
        last_err = None
        for attempt in range(1, max_retries + 1):
            try:
                response = await call_llm()
                raw_text = response.text
                raw = _clean(raw_text)
                try:
                    result = json.loads(raw)
                    logger.info(f"{agent_name}: JSON OK (attempt {attempt})")
                    return result
                except json.JSONDecodeError:
                    extracted = _extract(raw)
                    if extracted:
                        try:
                            result = json.loads(extracted)
                            logger.info(f"{agent_name}: Extracted JSON OK (attempt {attempt})")
                            return result
                        except json.JSONDecodeError:
                            pass
                    if attempt < max_retries:
                        logger.warning(f"{agent_name}: JSON fail, retry {attempt}")
                        await asyncio.sleep(delay * attempt)
                    else:
                        raise json.JSONDecodeError("Failed after retries", raw, 0)
            except Exception as e:
                last_err = e
                if attempt < max_retries:
                    logger.warning(f"{agent_name}: LLM fail, retry {attempt}: {e}")
                    await asyncio.sleep(delay * attempt)
                else:
                    logger.error(f"{agent_name}: All retries exhausted: {e}")
                    if fallback is not None:
                        return fallback
                    raise last_err
    return fallback if fallback is not None else {}

def json_agent(agent_name: str, fallback: Optional[dict] = None, max_retries: int = 3):
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            async def _call():
                return await func(*args, **kwargs)
            return await safe_json_call(_call, agent_name, max_retries, fallback)
        return wrapper
    return decorator
