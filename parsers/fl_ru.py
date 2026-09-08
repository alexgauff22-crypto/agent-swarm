import logging
import aiohttp
import asyncio
import xml.etree.ElementTree as ET
import html
from typing import List, Dict
from parsers.base import BaseParser

logger = logging.getLogger(__name__)

class FLParser(BaseParser):
    """Парсер проектов FL.ru через RSS."""

    def __init__(self, max_items: int = 20):
        super().__init__("FL.ru", interval=300)
        self.max_items = max_items
        
        # RSS категории: программирование
        self.rss_urls = [
            "https://www.fl.ru/rss/all.xml?subcategory=279",  # Telegram боты
            "https://www.fl.ru/rss/all.xml?subcategory=297",  # Боты и автоматизация
            "https://www.fl.ru/rss/all.xml?subcategory=308",  # Парсинг и AI агенты
            "https://www.fl.ru/rss/all.xml?subcategory=280",  # Скрипты и приложения
            "https://www.fl.ru/rss/all.xml?subcategory=220",  # AI разработка
        ]
        
        self.keywords = [
            "telegram", "бот", "bot", "python", "парсер", "парсинг",
            "автоматизация", "скрипт", "api", "backend", "django",
            "fastapi", "ai", "ml", "нейросеть", "chatgpt", "openai",
            "интеграция", "crm", "парс", "выгрузка", "excel",
            "google sheets", "уведомления", "админка", "мониторинг",
            "телеграм", "сбор", "проверка", "aiogram", "telebot"
        ]
        
        self.exclude = [
            "wordpress", "wp", "дизайн", "верстка", "seo", "копирайт",
            "логотип", "баннер", "фото", "видео", "монтаж", "озвучка",
            "перевод", "1с", "bitrix", "joomla", "drupal", "тильда",
            "wix", "tilda", "landing", "лендинг", "верстальщик"
        ]

    async def fetch(self) -> List[Dict]:
        """Парсинг RSS лент FL.ru."""
        all_leads = []
        seen_urls = set()
        
        async with aiohttp.ClientSession() as session:
            for rss_url in self.rss_urls:
                logger.info(f"FL.ru: парсинг {rss_url}")
                try:
                    leads = await self._fetch_rss(session, rss_url)
                    for lead in leads:
                        url = lead.get("url", "")
                        if url and url not in seen_urls:
                            seen_urls.add(url)
                            all_leads.append(lead)
                    logger.info(f"FL.ru: получено {len(leads)} проектов")
                except Exception as e:
                    logger.exception(f"FL.ru RSS error: {e}")
                await asyncio.sleep(2)
        
        logger.info(f"FL.ru: всего {len(all_leads)} уникальных проектов")
        return all_leads

    async def _fetch_rss(self, session: aiohttp.ClientSession, url: str) -> List[Dict]:
        """Загрузка и парсинг одной RSS ленты."""
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        }
        
        async with session.get(url, headers=headers, timeout=30) as resp:
            if resp.status != 200:
                logger.warning(f"FL.ru HTTP {resp.status}")
                return []
            
            xml_content = await resp.text()
            return self._parse_rss(xml_content)

    def _parse_rss(self, xml_content: str) -> List[Dict]:
        """Парсинг XML RSS."""
        leads = []
        
        try:
            # Убираем BOM если есть
            if xml_content.startswith('\ufeff'):
                xml_content = xml_content[1:]
            
            root = ET.fromstring(xml_content)
            
            # Находим все item
            for item in root.findall('.//item'):
                try:
                    title_elem = item.find('title')
                    link_elem = item.find('link')
                    desc_elem = item.find('description')
                    date_elem = item.find('pubDate')
                    
                    if title_elem is None or link_elem is None:
                        continue
                    
                    title = self._decode_text(title_elem.text or "")
                    link = link_elem.text or ""
                    desc = self._decode_text(desc_elem.text or "") if desc_elem is not None else ""
                    published = date_elem.text if date_elem is not None else ""
                    
                    # Извлекаем бюджет из title
                    budget = self._extract_budget(title)
                    # Очищаем title от бюджета
                    clean_title = self._clean_title(title)
                    
                    if not link or not clean_title:
                        continue
                    
                    # Фильтрация
                    text_lower = f"{clean_title} {desc}".lower()
                    has_keyword = any(k in text_lower for k in self.keywords)
                    has_exclude = any(e in text_lower for e in self.exclude)
                    
                    if not has_keyword or has_exclude:
                        continue
                    
                    leads.append({
                        "title": clean_title,
                        "url": link,
                        "description": desc[:500] if desc else "Описание не указано",
                        "source": "FL.ru",
                        "budget": budget,
                        "published_at": published,
                        "employer": "",
                    })
                    
                except Exception as e:
                    logger.debug(f"FL.ru item parse error: {e}")
                    continue
                    
        except ET.ParseError as e:
            logger.error(f"FL.ru XML parse error: {e}")
        except Exception as e:
            logger.exception(f"FL.ru RSS parse error: {e}")
        
        return leads

    def _decode_text(self, text: str) -> str:
        """Декодирует текст с фиксом кодировок."""
        if not text:
            return ""
        # Убираем CDATA
        text = text.replace("<![CDATA[", "").replace("]]>", "")
        # Декодируем HTML entities
        text = html.unescape(text)
        return text.strip()

    def _extract_budget(self, title: str) -> str:
        """Извлекает бюджет из заголовка."""
        import re
        # Ищем (Бюджет: X руб) или похожее
        match = re.search(r'\(Бюджет:\s*([^\)]+)\)', title)
        if match:
            return match.group(1).strip()
        match = re.search(r'(\d[\d\s]*\s*руб)', title, re.IGNORECASE)
        if match:
            return match.group(1).strip()
        return "Не указан"

    def _clean_title(self, title: str) -> str:
        """Убирает бюджет из заголовка."""
        import re
        # Убираем (Бюджет: ...)
        clean = re.sub(r'\s*\(Бюджет:[^\)]+\)', '', title)
        return clean.strip()
