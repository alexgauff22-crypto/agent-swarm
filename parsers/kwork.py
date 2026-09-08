import logging
import asyncio
import json
import os
from typing import List, Dict
from parsers.base import BaseParser

logger = logging.getLogger(__name__)

class KworkParser(BaseParser):
    def __init__(self, max_pages=3, headless=True):
        super().__init__("Kwork.ru", interval=300)
        self.max_pages = max_pages
        self.headless = headless
        self.email = os.getenv("KWORK_USER", "")
        self.password = os.getenv("KWORK_PASS", "")
        self.category_urls = [
            "https://kwork.ru/projects?c=41",
            "https://kwork.ru/projects?c=11",
            "https://kwork.ru/projects?c=79",
            "https://kwork.ru/projects?c=181",
        ]
        self.keywords = ["telegram","бот","bot","python","парсер","парсинг","автоматизация","скрипт","api","backend","django","fastapi","ai","ml","нейросеть","chatgpt","openai","интеграция","crm","парс","выгрузка","excel","google sheets","уведомления","админка","мониторинг","телеграм","сбор","проверка"]
        self.exclude = ["wordpress","wp","дизайн","верстка","seo","копирайт","логотип","баннер","фото","видео","монтаж","озвучка","перевод","1с","joomla","drupal","тильда","wix","tilda","landing","лендинг","мебель","чертеж","smm","продвижен","комментари","раскрутк","подписчик","текст для","контент","дизайнер","иллюстрац","нарисовать"]
        self.rate_limit_delay = 3.0

    async def _login(self, page):
        try:
            await page.goto("https://kwork.ru/login", wait_until="domcontentloaded", timeout=60000)
            await page.wait_for_selector('input[placeholder="Электронная почта или логин"]', timeout=30000)
            await asyncio.sleep(2)
            await page.fill('input[placeholder="Электронная почта или логин"]', self.email)
            await asyncio.sleep(0.5)
            await page.fill('input[placeholder="Пароль"]', self.password)
            await asyncio.sleep(0.5)
            await page.click('.auth-form__button')
            await asyncio.sleep(3)
            url = page.url
            if "login" not in url:
                logger.info("Kwork: авторизация успешна")
                return True
            else:
                logger.warning("Kwork: авторизация не удалась")
                return False
        except Exception as e:
            logger.exception(f"Kwork login error: {e}")
            return False

    async def fetch(self) -> List[Dict]:
        from playwright.async_api import async_playwright
        all_leads = []
        seen_ids = set()
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=self.headless, args=["--no-sandbox","--disable-setuid-sandbox","--disable-dev-shm-usage","--disable-gpu","--window-size=1920,1080"])
            context = await browser.new_context(viewport={"width":1920,"height":1080}, user_agent="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36", locale="ru-RU", timezone_id="Europe/Moscow")
            page = await context.new_page()
            try:
                from playwright_stealth import stealth_async
                await stealth_async(page)
            except Exception:
                pass
            page.set_default_timeout(30000)
            try:
                logged_in = await self._login(page)
                if not logged_in:
                    logger.error("Kwork: не удалось войти, пропускаем парсинг")
                    return []
                for category_url in self.category_urls:
                    logger.info(f"Kwork: парсинг {category_url}")
                    for page_num in range(1, self.max_pages + 1):
                        page_url = f"{category_url}&page={page_num}"
                        leads = await self._fetch_page(page, page_url, page_num)
                        if not leads:
                            break
                        new_leads = [l for l in leads if l.get("_id") and l["_id"] not in seen_ids]
                        for l in new_leads:
                            seen_ids.add(l["_id"])
                            l.pop("_id", None)
                        all_leads.extend(new_leads)
                        logger.info(f"Kwork: страница {page_num}, {len(new_leads)} новых")
                        if page_num < self.max_pages:
                            await asyncio.sleep(self.rate_limit_delay)
                    await asyncio.sleep(self.rate_limit_delay)
            finally:
                await browser.close()
        logger.info(f"Kwork: всего {len(all_leads)} проектов")
        return all_leads

    async def _fetch_page(self, page, url, page_num):
        try:
            import random
            await page.goto(url, wait_until="domcontentloaded", timeout=60000)
            await asyncio.sleep(random.uniform(2.5, 4.5))
            await page.mouse.move(random.randint(300, 900), random.randint(200, 600))
            await asyncio.sleep(random.uniform(0.5, 1.5))
            html = await page.content()
            if "Доступ заблокирован" in html or "SmartCaptcha" in html:
                logger.warning(f"Kwork: капча на странице {page_num}, ждём 30 сек")
                await asyncio.sleep(30)
                return []
            return self._parse_json(html, url)
        except Exception as e:
            logger.exception(f"Kwork error page {page_num}: {e}")
            return []

    def _parse_json(self, html, base_url):
        try:
            idx = html.find('"pagination"')
            if idx < 0:
                logger.warning("Kwork: pagination не найден")
                return []
            data_idx = html.find('"data":[', idx)
            if data_idx < 0:
                logger.warning("Kwork: data array не найден")
                return []
            arr_start = data_idx + len('"data":[') - 1
            bracket_count = 0
            in_string = False
            escape = False
            arr_end = None
            for i in range(arr_start, min(arr_start + 500000, len(html))):
                ch = html[i]
                if escape:
                    escape = False
                    continue
                if ch == '\\':
                    escape = True
                    continue
                if ch == '"':
                    in_string = not in_string
                    continue
                if not in_string:
                    if ch == '[':
                        bracket_count += 1
                    elif ch == ']':
                        bracket_count -= 1
                        if bracket_count == 0:
                            arr_end = i + 1
                            break
            if arr_end is None:
                return []
            json_str = html[arr_start:arr_end]
            projects_data = json.loads(json_str)
            if not isinstance(projects_data, list):
                return []
            return self._process_projects(projects_data)
        except Exception as e:
            logger.exception(f"Kwork JSON parse error: {e}")
            return []

    def _process_projects(self, projects_data):
        leads = []
        for item in projects_data:
            try:
                if not isinstance(item, dict):
                    continue
                project_id = item.get("id")
                title = item.get("name", "").strip()
                description = item.get("description", "").strip()
                price_limit = item.get("priceLimit", "")
                max_days = item.get("max_days", "")
                if not project_id or not title:
                    continue
                link = f"https://kwork.ru/projects/{project_id}"
                user = item.get("user", {})
                employer = user.get("username", "") if isinstance(user, dict) else ""
                text_lower = f"{title} {description}".lower()
                has_keyword = any(k in text_lower for k in self.keywords)
                has_exclude = any(e in text_lower for e in self.exclude)
                if not has_keyword or has_exclude:
                    continue
                budget = self._format_price(price_limit, max_days)
                leads.append({
                    "_id": str(project_id),
                    "title": title,
                    "url": link,
                    "description": description[:1500] if description else "Описание не указано",
                    "source": "Kwork.ru",
                    "budget": budget,
                    "employer": employer,
                })
            except Exception as e:
                logger.debug(f"Kwork process error: {e}")
                continue
        return leads

    def _format_price(self, price_limit, max_days):
        parts = []
        if price_limit:
            try:
                price_val = float(price_limit)
                parts.append(f"до {price_val:,.0f} ₽".replace(",", " "))
            except:
                parts.append(f"до {price_limit} ₽")
        if max_days:
            parts.append(f"{max_days} дн.")
        return " | ".join(parts) if parts else "Не указана"
