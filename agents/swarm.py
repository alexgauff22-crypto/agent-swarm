import logging
import asyncio
from agents.scout import ScoutAgent
from agents.analyzer import AnalyzerAgent
from agents.advisor import AdvisorAgent

logger = logging.getLogger(__name__)

SWARM_INTERVAL = 86400

class MarketSwarm:
    def __init__(self, bot=None, admin_id=None):
        self.bot = bot
        self.admin_id = admin_id
        self.scout = ScoutAgent()
        self.analyzer = AnalyzerAgent()
        self.advisor = AdvisorAgent(bot=bot, admin_id=admin_id)

    async def run_once(self):
        logger.info("MarketSwarm: запуск цикла")
        if self.bot and self.admin_id:
            await self.bot.send_message(self.admin_id, "🔍 Запускаю анализ рынка конкурентов...")
        listings = await self.scout.collect()
        if not listings:
            logger.warning("MarketSwarm: объявления не найдены")
            if self.bot and self.admin_id:
                await self.bot.send_message(self.admin_id, "⚠️ Анализ рынка: объявления не найдены")
            return
        analysis = await self.analyzer.analyze(listings)
        if analysis.get("error"):
            logger.error(f"MarketSwarm Analyzer error: {analysis['error']}")
            return
        recommendations = await self.advisor.advise(analysis)
        await self.advisor.send_report(analysis, recommendations)
        logger.info("MarketSwarm: цикл завершён")

    async def start(self):
        logger.info("MarketSwarm: старт (интервал 24ч)")
        while True:
            try:
                await self.run_once()
            except Exception as e:
                logger.exception(f"MarketSwarm error: {e}")
            await asyncio.sleep(SWARM_INTERVAL)
            await asyncio.sleep(SWARM_INTERVAL)
