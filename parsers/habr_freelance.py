import logging
import aiohttp
import asyncio
from typing import List, Dict
from parsers.base import BaseParser

logger = logging.getLogger(__name__)

class HabrFreelanceParser(BaseParser):
    """Парсер проектов Habr Freelance через API."""

    def __init__(self, max_pages: int = 3):
        super().__init__("Habr Freelance", interval=300)
        self.max_pages = max_pages
        self.base_url = "https://freelance.habr.com/api/projects"
        
        # Категории: разработка, боты, парсинг
        self.categories = [
            "development",      # Разработка
            "scripts",          # Скрипты
            "bots",             # Боты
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
        """Парсинг проектов с Habr Freelance."""
        all_leads = []
        seen_ids = set()
        
        async with aiohttp.ClientSession() as session:
            for category in self.categories:
                logger.info(f"Habr: парсинг категории {category}")
                for page in range(1, self.max_pages + 1):
                    params = {
                        "category": category,
                        "page": page,
                        "per_page": 20,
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
        
        logger.info(f"Habr: всего {len(all_leads)} проектов")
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
                elif resp.status == 404:
                    logger.warning(f"Habr: API недоступен (404)")
                    return []
                else:
                    logger.warning(f"Habr: HTTP {resp.status}")
                    return []
        except Exception as e:
            logger.exception(f"Habr fetch error: {e}")
            return []

    def _parse_projects(self, data: dict) -> List[Dict]:
        """Парсинг ответа API."""
        leads = []
        
        try:
            projects = data.get("projects", []) or data.get("data", []) or data.get("items", [])
            
            for item in projects:
                if not isinstance(item, dict):
                    continue
                
                project_id = item.get("id")
                title = item.get("title", "").strip()
                description = item.get("description", "").strip()
                budget = item.get("budget", "") or item.get("price", "")
                
                if not project_id or not title:
                    continue
                
                # URL проекта
                link = f"https://freelance.habr.com/projects/{project_id}"
                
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
                    "source": "Habr Freelance",
                    "budget": budget_str,
                    "published_at": item.get("published_at", ""),
                    "employer": item.get("employer", {}).get("name", "") if isinstance(item.get("employer"), dict) else "",
                })
                
        except Exception as e:
            logger.exception(f"Habr parse error: {e}")
        
        return leads

    def _format_budget(self, budget) -> str:
        """Форматирование бюджета."""
        if not budget:
            return "Не указан"
        if isinstance(budget, dict):
            from_val = budget.get("from", "")
            to_val = budget.get("to", "")
            currency = budget.get("currency", "₽")
            if from_val and to_val:
                return f"{from_val}-{to_val} {currency}"
            elif from_val:
                return f"от {from_val} {currency}"
            elif to_val:
                return f"до {to_val} {currency}"
        return str(budget)
