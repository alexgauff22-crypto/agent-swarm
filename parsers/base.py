import logging
import asyncio
import sqlite3
import os
from abc import ABC, abstractmethod
from typing import List, Dict

logger = logging.getLogger(__name__)
SEEN_DB = "/home/ubuntu/factory/parser_seen.db"

def _db_conn():
    conn = sqlite3.connect(SEEN_DB)
    conn.execute("CREATE TABLE IF NOT EXISTS seen (uid TEXT PRIMARY KEY)")
    conn.commit()
    return conn

class BaseParser(ABC):
    def __init__(self, name: str, interval: int = 300):
        self.name = name
        self.interval = interval

    @abstractmethod
    async def fetch(self) -> List[Dict]:
        pass

    def is_new(self, url: str) -> bool:
        conn = _db_conn()
        exists = conn.execute("SELECT 1 FROM seen WHERE uid=?", (url,)).fetchone()
        if exists:
            conn.close()
            return False
        conn.execute("INSERT OR IGNORE INTO seen (uid) VALUES (?)", (url,))
        conn.commit()
        conn.close()
        return True

    async def run(self, callback):
        logger.info(f"{self.name} parser started")
        while True:
            try:
                leads = await self.fetch()
                for lead in leads:
                    if self.is_new(lead["url"]):
                        await callback(lead)
            except Exception as e:
                logger.error(f"{self.name} error: {e}")
            await asyncio.sleep(self.interval)
