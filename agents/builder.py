import logging
import asyncio
from typing import Dict
from agents.router import route_lead
from agents.research import research_lead
from agents.estimator import estimate_lead
from agents.proposal import write_proposal

logger = logging.getLogger(__name__)

class ProposalBuilder:
    """
    Builder — собирает полный отклик из лидов.
    
    Pipeline:
    1. Router — анализирует тип задачи, сложность, язык
    2. Research — исследует потребности клиента
    3. Estimator — оценивает сроки и бюджет
    4. Proposal — генерирует текст отклика
    """
    
    async def build(self, lead: Dict) -> Dict:
        """
        Собирает полный отклик для одного лида.
        
        Args:
            lead: {"title", "url", "description", "source", "budget"}
        
        Returns:
            {"route", "research", "estimate", "proposal", "formatted"}
        """
        # Формируем текст задачи для агентов
        lead_text = self._format_lead_text(lead)
        
        logger.info(f"Builder: обработка лида '{lead['title'][:50]}...'")
        
        # Шаг 1: Router — определяем тип и сложность
        route = await route_lead(lead_text)
        if not route.get("proceed", True):
            logger.info("Builder: задача отклонена роутером")
            return {"error": "Задача не подходит", "route": route}
        
        complexity = route.get("complexity", "medium")
        language = route.get("language", "ru")
        
        # Шаг 2-3: Research + Estimate (параллельно)
        research_task = asyncio.wait_for(research_lead(lead_text), timeout=30)
        estimate_task = asyncio.wait_for(estimate_lead(lead_text, complexity), timeout=25)
        
        research, estimate = await asyncio.gather(research_task, estimate_task, return_exceptions=True)
        if isinstance(research, Exception):
            logger.error(f"Research failed: {research}")
            research = {"error": "timeout", "client_needs": "", "pain_points": [], "similar_solutions": [], "our_advantage": "", "red_flags": []}
        if isinstance(estimate, Exception):
            logger.error(f"Estimate failed: {estimate}")
            estimate = {"days_min": 3, "days_max": 7, "price_usd_min": 200, "price_usd_max": 500, "stack": [], "milestones": [], "hourly_rate": 25}
        
        # Шаг 4: Proposal
        try:
            proposal = await asyncio.wait_for(write_proposal(lead_text, research, estimate, language), timeout=45)
        except asyncio.TimeoutError:
            logger.error("Proposal таймаут")
            proposal = "Готов обсудить детали и подготовить предложение."
        except Exception as e:
            logger.error(f"Proposal ошибка: {e}")
            proposal = "Готов обсудить детали задачи."
        # Защита от неправильного типа данных
        if isinstance(research, list):
            research = {"client_needs": str(research), "pain_points": [], "similar_solutions": [], "our_advantage": "", "red_flags": []}
        if isinstance(route, list):
            route = {"project_type": "telegram_bot", "complexity": "medium", "language": "ru", "key_features": [], "client_segment": "individual", "proceed": True}
        if isinstance(estimate, list):
            estimate = {"days_min": 3, "days_max": 7, "price_usd_min": 200, "price_usd_max": 500, "stack": [], "milestones": [], "hourly_rate": 25}
        # Форматируем результат для Telegram
        formatted = self._format_result(lead, route, research, estimate, proposal)
        
        logger.info("Builder: отклик готов")
        
        return {
            "route": route,
            "research": research,
            "estimate": estimate,
            "proposal": proposal,
            "formatted": formatted,
        }
    
    def _format_lead_text(self, lead: Dict) -> str:
        """Формирует текст задачи из лида."""
        lines = [
            f"Задача: {lead.get('title', '')}",
            f"Источник: {lead.get('source', '')}",
            f"Бюджет: {lead.get('budget', 'Не указан')}",
            f"Описание: {lead.get('description', '')}",
            f"Ссылка: {lead.get('url', '')}",
        ]
        return "\n".join(lines)
    
    def _format_result(self, lead: Dict, route: Dict, research: Dict, estimate: Dict, proposal: str) -> str:
        """Форматирует финальный результат для Telegram."""
        title = lead.get("title", "")
        url = lead.get("url", "")
        source = lead.get("source", "")
        budget = lead.get("budget", "Не указан")
        
        proj_type = route.get("project_type", "—")
        complexity = route.get("complexity", "—")
        
        days_min = estimate.get("days_min", "?")
        days_max = estimate.get("days_max", "?")
        price_min = estimate.get("price_usd_min", "?")
        price_max = estimate.get("price_usd_max", "?")
        stack = ", ".join(estimate.get("stack", []))
        
        # Обрезаем proposal для preview
        proposal_preview = proposal
        
        return (
            f"🔔 <b>Новый лид — {source}</b>\n\n"
            f"📌 <b>{title}</b>\n"
            f"💰 Источник: {budget}\n"
            f"🔗 <a href='{url}'>Открыть заказ</a>\n\n"
            f"📋 <b>Анализ:</b>\n"
            f"Тип: {proj_type} | Сложность: {complexity} | Язык: {route.get('language', 'ru')}\n"
            f"💵 Оценка: ${price_min}–${price_max} | 📅 {days_min}–{days_max} дн.\n"
            f"🛠 Стек: {stack}\n\n"
            
        )


import os
import json
import zipfile
import tempfile
import asyncio
import logging
from google.genai import types
from core import ai
from core.ai import GEMINI_MODELS
from core.json_safe import json_agent

logger = logging.getLogger(__name__)

ARCHITECT_PROMPT = (
    "You are an architect of Telegram bots on Python/aiogram 3. "
    "User sends bot description in Russian. "
    "Before generating structure, think step by step: "
    "1. Analyze the requirements carefully. "
    "2. Identify all needed modules and their responsibilities. "
    "3. Plan file structure so every file has real content. "
    "4. Only then generate JSON. "
    "IMPORTANT: never include a file unless you know exactly what code goes in it. "
    "Return JSON and ONLY JSON:\n"
    "{\n"
    '  \"bot_name\": \"snake_case_name\",\n'
    '  \"description\": \"what the bot does\",\n'
    '  \"files\": [\n'
    '    {\"path\": \"main.py\", \"purpose\": \"entry point with full bot setup\"},\n'
    '    {\"path\": \"handlers/start.py\", \"purpose\": \"start and menu handlers\"},\n'
    '    {\"path\": \"requirements.txt\", \"purpose\": \"dependencies\"},\n'
    '    {\"path\": \".env.example\", \"purpose\": \"env vars example\"}\n'
    "  ],\n"
    '  \"dependencies\": [\"aiogram==3.7.0\", \"python-dotenv\"],\n'
    '  \"env_vars\": [\"BOT_TOKEN\"],\n'
    '  \"features\": [\"feature 1\", \"feature 2\"]\n'
    "}\n"
    "Rules: aiogram 3, aiosqlite if DB needed, max 8 files. "
    "Every file in the list MUST have substantial code - no empty files. "
    "Reply ONLY with valid JSON."
)

CODER_PROMPT = (
    "You are a senior Python developer of Telegram bots on aiogram 3. "
    "You receive bot description, architecture, file path and purpose. "
    'Return JSON and ONLY JSON: {\"code\": \"full file code\"}\n'
    "Rules:\n"
    "- aiogram 3.x, Router(), @router.message(), @router.callback_query()\n"
    "- Comments in Russian, try/except, logging\n"
    "- main.py: asyncio.run(main()), dotenv\n"
    "- .env.example: BOT_TOKEN=your_token_here\n"
    "- requirements.txt: one dependency per line with versions\n"
    "- Reply ONLY with valid JSON"
)

ARCHITECT_FALLBACK = {
    "bot_name": "telegram_bot",
    "description": "Telegram bot",
    "files": [
        {"path": "main.py", "purpose": "entry point"},
        {"path": "handlers/start.py", "purpose": "start handler"},
        {"path": "requirements.txt", "purpose": "dependencies"},
        {"path": ".env.example", "purpose": "env example"},
    ],
    "dependencies": ["aiogram==3.7.0", "python-dotenv"],
    "env_vars": ["BOT_TOKEN"],
    "features": [],
}


@json_agent("Architect", fallback=ARCHITECT_FALLBACK, max_retries=3)
async def _architect(task: str):
    return await ai.generate_with_fallback("Task: " + task, system=ARCHITECT_PROMPT)


@json_agent("Coder", fallback={"code": "# generation error"}, max_retries=3)
async def _code_file(task: str, architecture: dict, file_path: str, file_purpose: str):
    prompt = (
        "Bot description: " + task + "\n\n"
        "Architecture:\n" + json.dumps(architecture, ensure_ascii=False, indent=2) + "\n\n"
        "Write file: " + file_path + "\n"
        "Purpose: " + file_purpose
    )
    return await ai.generate_with_fallback(prompt, system=CODER_PROMPT)


async def build_bot(task: str) -> dict:
    logger.info("build_bot: start for task: " + task[:60])
    architecture = await _architect(task)
    bot_name = architecture.get("bot_name", "telegram_bot")
    files = architecture.get("files", [])
    logger.info("build_bot: architecture ready, files: " + str(len(files)))

    generated = {}
    for i in range(0, len(files), 3):
        batch = files[i:i+3]
        results = await asyncio.gather(*[
            _code_file(task, architecture, f["path"], f["purpose"])
            for f in batch
        ], return_exceptions=True)
        for file_info, result in zip(batch, results):
            path = file_info["path"]
            if isinstance(result, Exception):
                logger.error("build_bot: error " + path + ": " + str(result))
                generated[path] = "# generation error: " + str(result) + "\n"
            else:
                generated[path] = result.get("code", "# empty file\n")
        await asyncio.sleep(1)

    logger.info("build_bot: generated " + str(len(generated)) + " files")
    tmp = tempfile.mktemp(suffix=".zip", prefix="bot_" + bot_name + "_")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zf:
        for file_path, code in generated.items():
            zf.writestr(bot_name + "/" + file_path, code)
        features = architecture.get("features", [])
        env_vars = architecture.get("env_vars", [])
        features_md = "\n".join("- " + f for f in features)
        env_md = "\n".join("- " + v for v in env_vars)
        desc = architecture.get("description", "")
        readme = (
            "# " + bot_name + "\n\n" + desc + "\n\n"
            "## Features\n" + features_md + "\n\n"
            "## Install\n```\npip install -r requirements.txt\n"
            "cp .env.example .env\npython main.py\n```\n\n"
            "## Env vars\n" + env_md + "\n"
        )
        zf.writestr(bot_name + "/README.md", readme)
        dockerfile = (
            "FROM python:3.11-slim\n"
            "WORKDIR /app\n"
            "COPY requirements.txt .\n"
            "RUN pip install --no-cache-dir -r requirements.txt\n"
            "COPY . .\n"
            "CMD [\"python\", \"main.py\"]\n"
        )
        zf.writestr(bot_name + "/Dockerfile", dockerfile)

    logger.info("build_bot: ZIP ready " + tmp)
    return {
        "zip_path": tmp,
        "bot_name": bot_name,
        "files": list(generated.keys()),
        "architecture": architecture,
    }
