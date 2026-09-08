import logging
from core import ai
from core.ai import GEMINI_MODELS
from core.prompts import ESTIMATOR_AGENT
from core.json_safe import json_agent
from google.genai import types

logger = logging.getLogger(__name__)

ESTIMATOR_FALLBACK = {
    "days_min": 5,
    "days_max": 14,
    "price_usd_min": 300,
    "price_usd_max": 700,
    "stack": ["aiogram", "SQLite"],
    "milestones": [{"name": "Разработка", "days": 5}],
    "hourly_rate": 25
}

@json_agent("Estimator", fallback=ESTIMATOR_FALLBACK, max_retries=3)
async def estimate_lead(lead_text: str, complexity: str = "medium"):
    prompt = "Сложность: " + complexity + "\n\nЗадача:\n" + lead_text
    return await ai.generate_with_fallback(prompt, system=ESTIMATOR_AGENT)
