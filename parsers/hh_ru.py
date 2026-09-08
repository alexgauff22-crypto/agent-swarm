import logging
import aiohttp
import asyncio
from typing import List, Dict, Optional
from parsers.base import BaseParser

logger = logging.getLogger(__name__)

class HHParser(BaseParser):
    """Парсер вакансий HH.ru с пагинацией, retry и умной фильтрацией."""
    
    def __init__(self, max_pages: int = 3, per_page: int = 100):
        super().__init__("HH.ru", interval=300)
        self.max_pages = max_pages
        self.per_page = min(per_page, 100)
        
        self.search_queries = [
            "python telegram bot",
            "python automation",
            "python parsing",
            "python backend удаленно",
            "python разработчик удаленно",
        ]
        
        self.keywords = [
            "telegram", "бот", "bot", "python", "парсер", "парсинг",
            "автоматизация", "crm", "ai", "ml", "удаленно", "remote",
            "backend", "api", "django", "fastapi", "asyncio"
        ]
        
        self.exclude = [
            "wordpress", "wp", "дизайн", "верстка", "seo", "копирайт",
            "офис", "офлайн", "1с", "bitrix", "joomla", "drupal"
        ]
        
        self.max_retries = 3
        self.retry_delay = 2
        self.rate_limit_delay = 1.0

    async def fetch(self) -> List[Dict]:
        """Основной метод: собирает вакансии по всем запросам с пагинацией."""
        all_leads = []
        seen_ids = set()
        
        async with aiohttp.ClientSession() as session:
            for query in self.search_queries:
                logger.info(f"HH.ru: поиск по запросу '{query}'")
                
                for page in range(self.max_pages):
                    params = {
                        "text": query,
                        "schedule": "remote",
                        "per_page": self.per_page,
                        "page": page,
                        "order_by": "publication_time",
                    }
                    
                    leads = await self._fetch_page(session, params, page, query)
                    
                    if not leads:
                        break
                    
                    new_leads = []
                    for lead in leads:
                        vac_id = lead.get("_id")
                        if vac_id and vac_id not in seen_ids:
                            seen_ids.add(vac_id)
                            # Убираем _id из финального лида
                            lead.pop("_id", None)
                            new_leads.append(lead)
                    
                    all_leads.extend(new_leads)
                    logger.debug(f"HH.ru: страница {page}, получено {len(new_leads)} новых")
                    
                    if page < self.max_pages - 1:
                        await asyncio.sleep(self.rate_limit_delay)
                
                await asyncio.sleep(self.rate_limit_delay)
        
        logger.info(f"HH.ru: всего собрано {len(all_leads)} уникальных вакансий")
        return all_leads

    async def _fetch_page(self, session, params, page, query):
        """Запрос одной страницы с retry логикой."""
        url = "https://api.hh.ru/vacancies"
        headers = {
            "User-Agent": "FactoryBot/1.0 (bot@example.com)",
            "Accept": "application/json",
        }
        
        for attempt in range(self.max_retries):
            try:
                async with session.get(url, params=params, headers=headers, timeout=aiohttp.ClientTimeout(total=30)) as resp:
                    
                    if resp.status == 200:
                        data = await resp.json()
                        return self._parse_api(data)
                    
                    elif resp.status == 429:
                        wait = self.retry_delay * (2 ** attempt)
                        logger.warning(f"HH.ru 429, ждём {wait}s (попытка {attempt + 1}/{self.max_retries})")
                        await asyncio.sleep(wait)
                    
                    elif resp.status == 403:
                        logger.error("HH.ru 403 Forbidden")
                        return []
                    
                    else:
                        logger.warning(f"HH.ru HTTP {resp.status} для '{query}' page={page}")
                        if attempt < self.max_retries - 1:
                            await asyncio.sleep(self.retry_delay)
                        
            except asyncio.TimeoutError:
                logger.warning(f"HH.ru timeout (попытка {attempt + 1}/{self.max_retries})")
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(self.retry_delay * (attempt + 1))
                    
            except Exception as e:
                logger.exception(f"HH.ru fetch error: {e}")
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(self.retry_delay)
        
        logger.error(f"HH.ru: все попытки исчерпаны для '{query}' page={page}")
        return []

    def _parse_api(self, data: dict) -> List[Dict]:
        """Парсинг ответа API."""
        leads = []
        
        try:
            items = data.get("items", [])
            
            for item in items:
                vac_id = item.get("id")
                title = item.get("name", "").strip()
                link = item.get("alternate_url", "")
                
                if not link or not title:
                    continue
                
                snippet = item.get("snippet", {})
                requirement = snippet.get("requirement", "") or ""
                responsibility = snippet.get("responsibility", "") or ""
                desc = f"{requirement} {responsibility}".strip()
                
                employer_name = item.get("employer", {}).get("name", "")
                text_lower = f"{title} {desc} {employer_name}".lower()
                
                has_keyword = any(k in text_lower for k in self.keywords)
                has_exclude = any(e in text_lower for e in self.exclude)
                
                if not has_keyword or has_exclude:
                    continue
                
                salary = item.get("salary", {})
                salary_str = self._format_salary(salary)
                published_at = item.get("published_at", "")
                
                leads.append({
                    "_id": vac_id,
                    "title": title,
                    "url": link,
                    "description": desc[:500] if desc else "Описание не указано",
                    "source": "HH.ru",
                    "budget": salary_str,
                    "published_at": published_at,
                    "employer": employer_name,
                })
                
        except Exception as e:
            logger.exception(f"HH.ru API parse error: {e}")
        
        return leads

    def _format_salary(self, salary: Optional[dict]) -> str:
        """Форматирование зарплаты."""
        if not salary:
            return "Не указана"
        
        from_s = salary.get("from")
        to_s = salary.get("to")
        currency = salary.get("currency", "RUR")
        gross = salary.get("gross", False)
        
        currency_map = {
            "RUR": "₽", "USD": "$", "EUR": "€",
            "KZT": "₸", "UAH": "₴", "BYR": "Br"
        }
        symbol = currency_map.get(currency, currency)
        
        parts = []
        if from_s:
            parts.append(f"от {from_s:,}")
        if to_s:
            parts.append(f"до {to_s:,}")
        
        if parts:
            salary_str = " ".join(parts) + f" {symbol}"
            if gross:
                salary_str += " (до вычета налогов)"
            return salary_str
        
        return "Не указана"
