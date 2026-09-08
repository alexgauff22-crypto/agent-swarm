import logging
import aiohttp
import asyncio
from typing import List, Dict
from parsers.base import BaseParser

logger = logging.getLogger(__name__)

class FreelancehuntParser(BaseParser):
    """Парсер проектов Freelancehunt.ru через API."""

    def __init__(self, max_pages: int = 3):
        super().__init__("Freelancehunt", interval=300)
        self.max_pages = max_pages
        self.base_url = "https://api.freelancehunt.com/v2/projects"
        
        # Категории: программирование, скрипты, боты
        self.category_ids = [
            1,   # Веб-программирование
            2,   # Скрипты и боты
            3,   # Программирование
        ]
        
        self.keywords = [
            "telegram", "бот", "bot", "python", "парсер", "парсинг",
            "автоматизация", "скрипт", "api", "backend", "django",
            "fastapi", "ai", "ml", "нейросеть", "chatgpt", "openai",
            "интеграция", "crm", "парс", "выгрузка", "excel",
            "google sheets", "уведомления", "админка", "мониторинг",
            "телеграм", "сбор", "проверка"
        ]
        
        self.exclude = [
            "wordpress", "wp", "дизайн", "верстка", "seo", "копирайт",
            "логотип", "баннер", "фото", "видео", "монтаж", "озвучка",
            "перевод", "1с", "bitrix", "joomla", "drupal", "тильда",
            "wix", "tilda", "landing", "лендинг", "верстальщик"
        ]

    async def fetch(self) -> List[Dict]:
        """Парсинг проектов с Freelancehunt."""
        all_leads = []
        seen_ids = set()
        
        async with aiohttp.ClientSession() as session:
            for cat_id in self.category_ids:
                logger.info(f"Freelancehunt: парсинг категории {cat_id}")
                for page in range(1, self.max_pages + 1):
                    params = {
                        "filter[skill_id]": cat_id,
                        "page[number]": page,
                        "page[size]": 20,
                    }
                    leads = await self._fetch_page(session, params, page)
                    
                    if not leads:
                        break
                    
                    new_leads = [l for l in leads if l.get("_id") and l["_id"] not in seen_ids]
                    for l in new_leads:
                        seen_ids.add(l["_id"])
                        l.pop("_id", None)
                    
                    all_leads.extend(new_leads)
                    await asyncio.sleep(2)
        
        logger.info(f"Freelancehunt: всего {len(all_leads)} проектов")
        return all_leads

    async def _fetch_page(self, session: aiohttp.ClientSession, params: dict, page: int) -> List[Dict]:
        """Запрос одной страницы."""
        headers = {
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36",
            "Accept": "application/json",
        }
        
        try:
            async with session.get(self.base_url, params=params, headers=headers, timeout=30) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return self._parse_projects(data)
                elif resp.status == 401:
                    logger.warning("Freelancehunt: требуется API ключ (401)")
                    return []
                else:
                    logger.warning(f"Freelancehunt: HTTP {resp.status}")
                    return []
        except Exception as e:
            logger.exception(f"Freelancehunt fetch error: {e}")
            return []

    def _parse_projects(self, data: dict) -> List[Dict]:
        """Парсинг ответа API."""
        leads = []
        
        try:
            projects = data.get("data", []) if isinstance(data, dict) else []
            
            for item in projects:
                if not isinstance(item, dict):
                    continue
                
                attrs = item.get("attributes", {})
                project_id = item.get("id")
                title = attrs.get("name", "").strip()
                description = attrs.get("description", "").strip()
                budget = attrs.get("budget", {})
                
                if not project_id or not title:
                    continue
                
                # URL проекта
                link = f"https://freelancehunt.com/project/{project_id}"
                
                # Фильтрация
                text_lower = f"{title} {description}".lower()
                has_keyword = any(k in text_lower for k in self.keywords)
                has_exclude = any(e in text_lower for e in self.exclude)
                
                if not has_keyword or has_exclude:
                    continue
                
                # Форматируем бюджет
                budget_str = self._format_budget(budget)
                
                leads.append({
                    "_id": str(project_id),
                    "title": title,
                    "url": link,
                    "description": description[:500] if description else "Описание не указано",
                    "source": "Freelancehunt",
                    "budget": budget_str,
                    "published_at": attrs.get("published_at", ""),
                    "employer": attrs.get("employer", {}).get("name", "") if isinstance(attrs.get("employer"), dict) else "",
                })
                
        except Exception as e:
            logger.exception(f"Freelancehunt parse error: {e}")
        
        return leads

    def _format_budget(self, budget: dict) -> str:
        """Форматирование бюджета."""
        if not budget or not isinstance(budget, dict):
            return "Не указан"
        
        amount = budget.get("amount", "")
        currency = budget.get("currency", "USD")
        
        if amount:
            return f"{amount} {currency}"
        
        return "Не указан"
