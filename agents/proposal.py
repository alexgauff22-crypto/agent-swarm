import logging
from core import ai
from core.ai import GEMINI_MODELS
from core.prompts import PROPOSAL_AGENT
from google.genai import types

logger = logging.getLogger(__name__)

async def write_proposal(lead_text: str, research: dict, estimate: dict, language: str = "ru") -> str:
    lines = ["Язык отклика: " + language, "", "Оригинальная задача:", lead_text]
    lines += ["", "Анализ Research-агента:", str(research)]
    lines += ["", "Оценка Estimator-агента:", str(estimate)]
    prompt = "\n".join(lines)
    try:
        response = await ai.generate_with_fallback(prompt, system=PROPOSAL_AGENT)
        text = response.text.strip() if response.text else ""
        if text and len(text) > 20:
            return text
    except Exception as e:
        logger.error(f"Proposal: ошибка: {e}")
    return ""
