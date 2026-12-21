import asyncio
import sqlite3
import asyncpg
from config import BotInfoConfig

class BanDB:
    def __init__(self, db_url=None):
        self.db_url = db_url
        self.sqlite_conn = None
        self.pg_pool = None

    async def init(self):
        if self.pg_pool is not None or self.sqlite_conn is not None:
            return
        if self.db_url:
            pool = await asyncpg.create_pool(self.db_url)
            try:
                async with pool.acquire() as conn:
                    await conn.execute("CREATE TABLE IF NOT EXISTS bans (user_id BIGINT PRIMARY KEY, reason TEXT, banned_at TIMESTAMP DEFAULT NOW())")
            except Exception:
                await pool.close()
                raise
            self.pg_pool = pool
        else:
            conn = sqlite3.connect("bans.db", check_same_thread=False)
            try:
                conn.execute("CREATE TABLE IF NOT EXISTS bans (user_id INTEGER PRIMARY KEY, reason TEXT, banned_at TEXT DEFAULT CURRENT_TIMESTAMP)")
                conn.commit()
            except Exception:
                conn.close()
                raise
            self.sqlite_conn = conn

    async def add_ban(self, user_id: int, reason: str = None):
        if self.pg_pool:
            async with self.pg_pool.acquire() as conn:
                await conn.execute("INSERT INTO bans (user_id, reason) VALUES ($1, $2) ON CONFLICT (user_id) DO NOTHING", user_id, reason)
        else:
            self.sqlite_conn.execute("INSERT OR IGNORE INTO bans (user_id, reason) VALUES (?, ?)", (user_id, reason))
            self.sqlite_conn.commit()

    async def remove_ban(self, user_id: int):
        if self.pg_pool:
            async with self.pg_pool.acquire() as conn:
                await conn.execute("DELETE FROM bans WHERE user_id = $1", user_id)
        else:
            self.sqlite_conn.execute("DELETE FROM bans WHERE user_id = ?", (user_id,))
            self.sqlite_conn.commit()

    async def get_bans(self):
        if self.pg_pool:
            async with self.pg_pool.acquire() as conn:
                rows = await conn.fetch("SELECT user_id, reason, banned_at FROM bans ORDER BY banned_at DESC")
                return [(row["user_id"], row["reason"], str(row["banned_at"])) for row in rows]
        return self.sqlite_conn.execute("SELECT user_id, reason, banned_at FROM bans ORDER BY banned_at DESC").fetchall()

db = BanDB(BotInfoConfig.DATABASE_URL or None)
_db_init_lock = asyncio.Lock()

async def ensure_db_ready(timeout: float | None = None):
    if db.pg_pool is not None or db.sqlite_conn is not None:
        return
    async with _db_init_lock:
        if db.pg_pool is None and db.sqlite_conn is None:
            if timeout is None:
                await db.init()
            else:
                await asyncio.wait_for(db.init(), timeout=timeout)
