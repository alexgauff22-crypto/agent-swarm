import logging
from core import ai
from core.ai import GEMINI_MODELS
from core.prompts import ROUTER
from core.json_safe import json_agent
from google.genai import types

logger = logging.getLogger(__name__)

ROUTER_FALLBACK = {
    "project_type": "other",
    "complexity": "medium",
    "language": "ru",
    "key_features": [],
    "client_segment": "individual",
    "proceed": True
}

@json_agent("Router", fallback=ROUTER_FALLBACK, max_retries=3)
async def route_lead(lead_text: str):
    import os
    last_err = None
    for model in GEMINI_MODELS:
        try:
            response = ai.client.models.generate_content(
                model=model,
                contents=[types.Content(role="user", parts=[types.Part(text=lead_text)])],
                config=types.GenerateContentConfig(system_instruction=ROUTER)
            )
            return response
        except Exception as e:
            last_err = e
            if "503" in str(e) or "overloaded" in str(e).lower():
                logger.warning(f"Router: {model} 503, пробую следующую...")
                continue
            break
    try:
        import anthropic
        key = os.getenv("ANTHROPIC_API_KEY")
        if key:
            logger.warning("Router: все Gemini упали, переключаюсь на Claude...")
            claude = anthropic.Anthropic(api_key=key)
            msg = claude.messages.create(
                model="claude-sonnet-4-6",
                max_tokens=2000,
                system=ROUTER,
                messages=[{"role": "user", "content": lead_text}]
            )
            class FakeResponse:
                def __init__(self, text): self.text = text
            return FakeResponse(msg.content[0].text)
    except Exception as ce:
        logger.error(f"Router: Claude fallback ошибка: {ce}")
    raise last_err
