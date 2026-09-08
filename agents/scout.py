import logging
import asyncio
import aiohttp
import xml.etree.ElementTree as ET
import html as html_lib
from typing import List, Dict

logger = logging.getLogger(__name__)

KWORK_SELLER_URLS = [
    "https://kwork.ru/projects?c=41",
    "https://kwork.ru/projects?c=17",
    "https://kwork.ru/projects?c=79",
]

FL_RSS_URLS = [
    "https://www.fl.ru/rss/projects/category3.xml",
    "https://www.fl.ru/rss/projects/category14.xml",
]

KEYWORDS = [
    "telegram", "бот", "bot", "python", "парсер", "автоматизация",
    "aiogram", "fastapi", "openai", "gemini", "crm", "интеграция",
    "нейросеть", "chatgpt", "скрипт", "api"
]
STOP_WORDS = [
    "дизайн", "верстка", "логотип", "figma", "ui", "ux", "landing",
    "лендинг", "wordpress", "seo", "копирайт", "фото", "видео"
]

class ScoutAgent:
    async def collect(self) -> List[Dict]:
        try:
            from parsers.fl_ru import FLParser
            fl = FLParser(max_items=10)
            fl_leads = await asyncio.wait_for(fl.fetch(), timeout=60)
            results = fl_leads
        except Exception as e:
            logger.error(f"Scout error: {e}")
            results = []
        logger.info(f"Scout: собрано {len(results)} объявлений")
        return results

    async def _collect_unused(self) -> List[Dict]:
        kwork_task = self._collect_kwork()
        logger.info(f"Scout: собрано {len(results)} объявлений")
        return results

    async def _collect_kwork(self) -> List[Dict]:
        results = []
        try:
            from playwright.async_api import async_playwright
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True, args=["--no-sandbox","--disable-dev-shm-usage","--disable-gpu"])
                context = await browser.new_context(locale="ru-RU", user_agent="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36")
                page = await context.new_page()
                page.set_default_timeout(30000)
                for url in KWORK_SELLER_URLS:
                    try:
                        await page.goto(url, wait_until="networkidle")
                        await asyncio.sleep(4)
                        await page.wait_for_selector(".want-card", timeout=15000)
                        cards = await page.query_selector_all(".want-card")
                        for card in cards[:20]:
                            try:
                                title_el = await card.query_selector(".wants-card__header-title a")
                                desc_el = await card.query_selector(".wants-card__description-text")
                                price_el = await card.query_selector(".wants-card__price")
                                if not title_el:
                                    continue
                                title = (await title_el.inner_text()).strip()
                                href = await title_el.get_attribute("href")
                                desc = (await desc_el.inner_text()).strip()[:200] if desc_el else ""
                                price = (await price_el.inner_text()).strip() if price_el else ""
                                text_lower = f"{title} {desc}".lower()
                                if not any(k in text_lower for k in KEYWORDS):
                                    continue
                                if any(s in text_lower for s in STOP_WORDS):
                                    continue
                                full_url = f"https://kwork.ru{href}" if href and href.startswith("/") else href or ""
                                results.append({"source":"Kwork","title":title,"price":price,"rating":"","reviews":"","url":full_url,"description":desc})
                            except Exception as e:
                                logger.debug(f"Scout card error: {e}")
                        await asyncio.sleep(2)
                    except Exception as e:
                        logger.error(f"Scout Kwork page error {url}: {e}")
                await browser.close()
        except Exception as e:
            logger.error(f"Scout Kwork fatal: {e}")
        return results

    async def _collect_fl(self) -> List[Dict]:
        results = []
        try:
            async with aiohttp.ClientSession() as session:
                for rss_url in FL_RSS_URLS:
                    try:
                        async with session.get(rss_url, timeout=aiohttp.ClientTimeout(total=30)) as resp:
                            if resp.status != 200:
                                continue
                            xml_content = await resp.text()
                            items = self._parse_fl_rss(xml_content)
                            results.extend(items)
                        await asyncio.sleep(2)
                    except Exception as e:
                        logger.error(f"Scout FL RSS error: {e}")
        except Exception as e:
            logger.error(f"Scout FL fatal: {e}")
        return results

    def _parse_fl_rss(self, xml_content: str) -> List[Dict]:
        items = []
        try:
            if xml_content.startswith('\ufeff'):
                xml_content = xml_content[1:]
            root = ET.fromstring(xml_content)
            for item in root.findall('.//item')[:20]:
                title_el = item.find('title')
                link_el = item.find('link')
                desc_el = item.find('description')
                if title_el is None or link_el is None:
                    continue
                title = html_lib.unescape(title_el.text or "").strip()
                link = link_el.text or ""
                desc = html_lib.unescape(desc_el.text or "").strip() if desc_el is not None else ""
                text_lower = f"{title} {desc}".lower()
                if not any(k in text_lower for k in KEYWORDS):
                    continue
                if any(s in text_lower for s in STOP_WORDS):
                    continue
                items.append({"source":"FL.ru","title":title,"price":"","rating":"","reviews":"","url":link,"description":desc[:300]})
        except Exception as e:
            logger.error(f"Scout FL parse error: {e}")
        return items
