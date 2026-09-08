import logging
from core import ai
from core.ai import GEMINI_MODELS
from core.prompts import RESEARCH_AGENT
from core.json_safe import json_agent
from google.genai import types

logger = logging.getLogger(__name__)

RESEARCH_FALLBACK = {
    "client_needs": "Не удалось проанализировать",
    "pain_points": [],
    "similar_solutions": [],
    "our_advantage": "",
    "red_flags": ["Ошибка анализа"]
}

@json_agent("Research", fallback=RESEARCH_FALLBACK, max_retries=3)
async def research_lead(lead_text: str):
    return await ai.generate_with_fallback(lead_text, system=RESEARCH_AGENT)
