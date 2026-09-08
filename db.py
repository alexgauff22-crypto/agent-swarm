import os
import aiosqlite

DB_PATH = os.path.join(os.path.dirname(__file__), "leads.db")

async def init_db():
    async with aiosqlite.connect(DB_PATH) as conn:
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS leads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT,
                source TEXT,
                url TEXT,
                proposal TEXT,
                status TEXT DEFAULT "pending",
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await conn.commit()

async def save_lead(title, source, url, proposal):
    async with aiosqlite.connect(DB_PATH) as conn:
        await conn.execute(
            "INSERT INTO leads (title, source, url, proposal) VALUES (?, ?, ?, ?)",
            (title, source, url, proposal)
        )
        await conn.commit()

async def approve_lead(url):
    async with aiosqlite.connect(DB_PATH) as conn:
        await conn.execute("UPDATE leads SET status='approved' WHERE url=?", (url,))
        await conn.commit()

async def reject_lead(url):
    async with aiosqlite.connect(DB_PATH) as conn:
        await conn.execute("UPDATE leads SET status='rejected' WHERE url=?", (url,))
        await conn.commit()

async def get_stats():
    async with aiosqlite.connect(DB_PATH) as conn:
        cursor = await conn.execute("SELECT COUNT(*) FROM leads")
        total = (await cursor.fetchone())[0]
        cursor = await conn.execute("SELECT COUNT(*) FROM leads WHERE status='approved'")
        approved = (await cursor.fetchone())[0]
        cursor = await conn.execute("SELECT COUNT(*) FROM leads WHERE status='rejected'")
        rejected = (await cursor.fetchone())[0]
        return total, approved, rejected
