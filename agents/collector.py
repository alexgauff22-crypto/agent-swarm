import logging
import asyncio
import sqlite3
import json
from typing import List, Dict
from datetime import datetime
from parsers.kwork import KworkParser
from parsers.fl_ru import FLParser
from agents.builder import ProposalBuilder
from telegram import InlineKeyboardMarkup, InlineKeyboardButton

logger = logging.getLogger(__name__)
SEEN_DB = "/home/ubuntu/factory/parser_seen.db"

def is_new(url: str) -> bool:
    conn = sqlite3.connect(SEEN_DB)
    conn.execute("CREATE TABLE IF NOT EXISTS seen (uid TEXT PRIMARY KEY)")
    conn.commit()
    try:
        conn.execute("INSERT OR IGNORE INTO seen (uid) VALUES (?)", (url,))
        conn.commit()
        return conn.total_changes > 0
    finally:
        conn.close()

class LeadCollector:
    def __init__(self, bot=None, admin_id=None):
        self.bot = bot
        self.admin_id = admin_id
        self.builder = ProposalBuilder()
        self.parsers = [
            KworkParser(max_pages=1, headless=True),
        ]
        self.interval = 1800

    async def start(self):
        logger.info("LeadCollector started")
        while True:
            try:
                await self._collect_cycle()
            except Exception as e:
                logger.exception(f"Collector error: {e}")
            await asyncio.sleep(self.interval)

    async def _collect_cycle(self):
        hour = datetime.utcnow().hour
        if hour >= 17 or hour < 1:
            logger.info("Ночной режим")
            return

        all_leads = []
        for parser in self.parsers:
            try:
                logger.info(f"Collecting from {parser.name}")
                leads = await asyncio.wait_for(parser.fetch(), timeout=120)
                all_leads.extend(leads)
            except Exception as e:
                logger.error(f"{parser.name}: {e}")

        new_leads = [l for l in all_leads if is_new(l.get("url", ""))]

        for lead in new_leads[:5]:
            try:
                result = None
                for _attempt in range(3):
                    try:
                        result = await asyncio.wait_for(self.builder.build(lead), timeout=60)
                        break
                    except Exception as _e:
                        if "503" in str(_e) and _attempt < 2:
                            await asyncio.sleep(2 ** _attempt)
                        else:
                            raise


                lead_id = str(abs(hash(lead.get("url", ""))))[:8]
                kb = InlineKeyboardMarkup([[
                    InlineKeyboardButton("✅ Одобрить", callback_data=f"approve:{lead_id}"),
                    InlineKeyboardButton("❌ Отклонить", callback_data=f"reject:{lead_id}"),
                ]])

                if "error" in result:
                    if result.get("error") == "Задача не подходит":
                        continue
                    msg = self._format_simple(lead, error=result["error"])
                    with open(f"/tmp/pending_{lead_id}.json", "w") as f:
                        json.dump({"proposal": "", "url": lead.get("url", "")}, f)
                    await self.bot.send_message(self.admin_id, msg, parse_mode="HTML", reply_markup=kb)
                else:
                    proposal_text = result.get("proposal", "")
                    msg = result.get("formatted", self._format_simple(lead))

                    with open(f"/tmp/pending_{lead_id}.json", "w") as f:
                        json.dump({"proposal": proposal_text, "url": lead.get("url", "")}, f)

                    await self.bot.send_message(self.admin_id, msg[:4000], parse_mode="HTML")
                    await asyncio.sleep(0.5)
                    if proposal_text:
                        try:
                            await self.bot.send_message(self.admin_id, "✍️ <b>Отклик:</b><pre>" + proposal_text[:3500] + "</pre>", parse_mode="HTML", reply_markup=kb)
                        except Exception as tg_err:
                            logger.error(f"TG send error: {tg_err}")
                            await self.bot.send_message(self.admin_id, "✍️ Отклик:\n" + proposal_text[:3000], reply_markup=kb)
                    else:
                        await self.bot.send_message(self.admin_id, "⚠️ Отклик не сгенерирован", reply_markup=kb)
                await asyncio.sleep(2)

            except Exception as e:
                logger.exception(f"Builder error: {e}")
                msg = self._format_simple(lead)
                await self.bot.send_message(self.admin_id, msg, parse_mode="HTML")

        logger.info(f"Cycle: {len(new_leads)} new leads")

    def _format_simple(self, lead: Dict, error: str = None) -> str:
        import html
        title = html.escape(lead.get("title", "Без названия"))
        url = lead.get("url", "")
        source = html.escape(lead.get("source", "Unknown"))
        budget = html.escape(str(lead.get("budget", "Не указан")))
        desc = html.escape(lead.get("description", "")[:200])
        error_msg = f"\n⚠️ {error}" if error else ""
        return (
            f"🔔 <b>Новый лид — {source}</b>{error_msg}\n\n"
            f"📌 <b>{title}</b>\n"
            f"💰 {budget}\n"
            f"🔗 <a href='{url}'>Открыть</a>\n\n"
            f"📝 {desc}..."
        )
