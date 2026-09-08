import logging
import asyncio
import json
import os
from datetime import datetime
from core.ai import ask_gemini

logger = logging.getLogger(__name__)

class CompetitiveAnalyst:
    def __init__(self, bot=None, admin_id=None):
        self.bot = bot
        self.admin_id = admin_id

        self.pending_dir = "/tmp"
        self.check_interval = 7200  # 2 часа

    async def start(self):
        logger.info("CompetitiveAnalyst started")
        while True:
            try:
                await self._check_pending()
            except Exception as e:
                logger.exception(f"CompetitiveAnalyst error: {e}")
            await asyncio.sleep(self.check_interval)

    async def _check_pending(self):
        files = [f for f in os.listdir(self.pending_dir) 
                 if f.startswith("pending_") and f.endswith(".json")]
        
        for fname in files:
            fpath = os.path.join(self.pending_dir, fname)
            try:
                # Проверяем возраст файла
                age_hours = (datetime.now().timestamp() - os.path.getmtime(fpath)) / 3600
                if age_hours < 2:
                    continue  # Ждём 2 часа
                    
                with open(fpath) as f:
                    data = json.load(f)
                
                proposal = data.get("proposal", "")
                url = data.get("url", "")
                
                if not proposal:
                    os.remove(fpath)
                    continue
                
                analysis = await self._analyze(proposal, url)
                
                if analysis and self.bot:
                    msg = f"🔍 <b>Анализ отклика</b>\n\n"
                    msg += f"🔗 <a href='{url}'>Заказ</a>\n\n"
                    msg += f"<b>Твой отклик:</b>\n<i>{proposal[:300]}...</i>\n\n"
                    msg += f"<b>AI-диагноз:</b>\n{analysis}"
                    
                    await self.bot.send_message(
                        self.admin_id, 
                        msg[:4000], 
                        parse_mode="HTML"
                    )
                
                os.remove(fpath)
                
            except Exception as e:
                logger.error(f"Error processing {fname}: {e}")

    async def _analyze(self, proposal: str, url: str) -> str:
        prompt = f"""Ты эксперт по фрилансу. Проанализируй отклик на заказ.

URL заказа: {url}

Отклик фрилансера:
{proposal}

Оцени отклик по критериям:
1. Конкретность (есть ли цена, сроки)
2. Социальные доказательства (кейсы, опыт)
3. Понимание задачи клиента
4. Длина и структура
5. Уникальность (не шаблонный ли)

Дай конкретные рекомендации что улучшить. Будь краток — максимум 200 слов."""

        try:
            result = await ask_gemini(prompt)
            return result
        except Exception as e:
            logger.error(f"AI analysis error: {e}")
            return None
