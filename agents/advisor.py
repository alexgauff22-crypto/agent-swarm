import logging
import json
from typing import Dict
from core import ai
from core.ai import GEMINI_MODELS
from google.genai import types

logger = logging.getLogger(__name__)

ADVISOR_PROMPT = """Ты персональный советник фрилансера Александра — Python-разработчика Telegram-ботов и AI-инструментов.

Получаешь анализ рынка конкурентов. Дай конкретные рекомендации лично для Александра.

Верни JSON и ТОЛЬКО JSON:
{
  "kwork_title": "предложи улучшенный заголовок кворка",
  "kwork_description_tips": ["совет1", "совет2"],
  "pricing": "конкретный совет по ценообразованию с цифрами",
  "new_service": "какую новую услугу стоит добавить",
  "response_tips": ["как улучшить отклики1", "совет2"],
  "quick_win": "одно действие которое можно сделать прямо сейчас"
}

Правила:
- Только конкретика, никакой воды
- Цифры везде где возможно
- quick_win — реально выполнимое за 10 минут
- Отвечай ТОЛЬКО валидным JSON"""

def _format_report(analysis: Dict, recommendations: Dict) -> str:
    msg = "📊 <b>Анализ конкурентов</b>\n\n"
    if analysis.get("price_range"):
        pr = analysis["price_range"]
        msg += f"💰 <b>Цены на рынке:</b> {pr.get('min','?')}–{pr.get('max','?')} ₽"
        if pr.get('comment'):
            msg += f" ({pr['comment']})"
        msg += "\n\n"
    if analysis.get("popular_services"):
        msg += "🔥 <b>Популярные услуги:</b>\n"
        for s in analysis["popular_services"][:3]:
            msg += f"  • {s}\n"
        msg += "\n"
    if analysis.get("winning_phrases"):
        msg += "✍️ <b>Продающие фразы:</b>\n"
        for p in analysis["winning_phrases"][:3]:
            msg += f"  • {p}\n"
        msg += "\n"
    if analysis.get("gaps"):
        msg += "🎯 <b>Незанятые ниши:</b>\n"
        for g in analysis["gaps"][:2]:
            msg += f"  • {g}\n"
        msg += "\n"
    msg += "💡 <b>Рекомендации для тебя</b>\n\n"
    if recommendations.get("kwork_title"):
        msg += f"📌 <b>Новый заголовок кворка:</b>\n{recommendations['kwork_title']}\n\n"
    if recommendations.get("pricing"):
        msg += f"💵 <b>Цена:</b> {recommendations['pricing']}\n\n"
    if recommendations.get("new_service"):
        msg += f"➕ <b>Добавь услугу:</b> {recommendations['new_service']}\n\n"
    if recommendations.get("quick_win"):
        msg += f"⚡️ <b>Сделай прямо сейчас:</b>\n{recommendations['quick_win']}"
    return msg

class AdvisorAgent:
    def __init__(self, bot=None, admin_id=None):
        self.bot = bot
        self.admin_id = admin_id

    async def advise(self, analysis: Dict) -> Dict:
        if analysis.get("error"):
            return {"error": analysis["error"]}
        prompt = json.dumps(analysis, ensure_ascii=False, indent=2)
        try:
            response = await ai.generate_with_fallback(prompt, system=ADVISOR_PROMPT)
            text = response if isinstance(response, str) else response.text
            text = text.strip()
            if "```" in text:
                text = text.split("```")[1]
                if text.startswith("json"):
                    text = text[4:]
            text = text.strip()
            recommendations = json.loads(text)
            logger.info("Advisor: рекомендации готовы")
            return recommendations
        except Exception as e:
            logger.error(f"Advisor error: {e}")
            return {"error": str(e)}

    async def send_report(self, analysis: Dict, recommendations: Dict):
        if not self.bot or not self.admin_id:
            return
        try:
            report = _format_report(analysis, recommendations)
            await self.bot.send_message(self.admin_id, report[:4000], parse_mode="HTML")
            logger.info("Advisor: отчёт отправлен")
        except Exception as e:
            logger.error(f"Advisor send error: {e}")
