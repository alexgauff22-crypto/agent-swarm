import logging
import json
from typing import List, Dict
from core import ai
from core.ai import GEMINI_MODELS
from google.genai import types

logger = logging.getLogger(__name__)

ANALYZER_PROMPT = """Ты аналитик фриланс-рынка. Получаешь список объявлений конкурентов с Kwork и FL.ru в нише Telegram-ботов, парсинга и автоматизации на Python.

Проанализируй и верни JSON и ТОЛЬКО JSON:
{
  "price_range": {"min": 0, "max": 0, "average": 0, "comment": ""},
  "popular_services": ["услуга1", "услуга2", "услуга3"],
  "winning_phrases": ["фраза1", "фраза2"],
  "gaps": ["чего не хватает у конкурентов1", "чего не хватает2"],
  "trends": ["тренд1", "тренд2"]
}

Правила:
- price_range — реальные цифры из объявлений
- popular_services — что чаще всего предлагают
- winning_phrases — конкретные формулировки которые продают
- gaps — ниши или услуги которых нет у конкурентов
- trends — что сейчас в тренде
- Отвечай ТОЛЬКО валидным JSON"""

class AnalyzerAgent:
    async def analyze(self, listings: List[Dict]) -> Dict:
        if not listings:
            return {"error": "Нет данных для анализа"}
        lines = [f"Всего объявлений: {len(listings)}\n"]
        for i, item in enumerate(listings[:30], 1):
            line = f"{i}. [{item['source']}] {item['title']}"
            price = item.get('price') or item.get('budget', '')
            if price:
                line += f" | Цена: {price}"
            if item.get('rating'):
                line += f" | Рейтинг: {item['rating']}"
            if item.get('reviews'):
                line += f" | Отзывы: {item['reviews']}"
            lines.append(line)
        prompt = "\n".join(lines)
        try:
            response = await ai.generate_with_fallback(prompt, system=ANALYZER_PROMPT, max_tokens=4000)
            text = response.text.strip()
            if text.startswith("```"):
                text = text.split("```")[1]
                if text.startswith("json"):
                    text = text[4:]
            result = json.loads(text)
            logger.info("Analyzer: анализ готов")
            return result
        except Exception as e:
            logger.error(f"Analyzer error: {e}")
            return {"error": str(e)}
