import asyncio
import sys
import os
import requests
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

sys.path.insert(0, "/home/ubuntu/factory")

from core.ai import init_gemini
from db import save_lead
from agents.orchestrator import process_lead

def tg_send(text, markup=None):
    data = {"chat_id": ADMIN_ID, "text": text, "parse_mode": "HTML"}
    if markup:
        data["reply_markup"] = markup
    r = requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage", json=data)
    return r.json().get("result", {}).get("message_id")

def tg_edit(msg_id, text, markup=None):
    data = {"chat_id": ADMIN_ID, "message_id": msg_id, "text": text, "parse_mode": "HTML"}
    if markup:
        data["reply_markup"] = markup
    requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/editMessageText", json=data)

async def run(title, url, source):
    init_gemini()
    lead_text = title + "\nИсточник: " + source + "\nСсылка: " + url
    msg_id = tg_send("🤖 Авто-рой обрабатывает лид...\n📌 " + title[:80])
    
    try:
        result = await process_lead(lead_text)
        if "error" in result:
            tg_edit(msg_id, "❌ " + result["error"])
            return
        
        proposal = result["proposal"]
        estimate = result["estimate"]
        
        lines = [
            "📋 <b>Лид обработан</b>",
            "",
            "🎯 Тип: " + result["route"].get("project_type", "—"),
            "📊 Сложность: " + result["route"].get("complexity", "—"),
            "💰 Оценка: $" + str(estimate.get("price_usd_min", 0)) + "-" + str(estimate.get("price_usd_max", 0)),
            "⏱ Срок: " + str(estimate.get("days_min", 0)) + "-" + str(estimate.get("days_max", 0)) + " дней",
            "",
            "📝 <b>Предложение:</b>",
            proposal[:800] + "..."
        ]
        
        tg_edit(msg_id, "\n".join(lines))
        save_lead(title, source, url, proposal)
        
    except Exception as e:
        tg_edit(msg_id, "❌ Ошибка роя: " + str(e))

if __name__ == "__main__":
    if len(sys.argv) < 4:
        print("Usage: python trigger_lead.py <title> <url> <source>")
        sys.exit(1)
    asyncio.run(run(sys.argv[1], sys.argv[2], sys.argv[3]))
