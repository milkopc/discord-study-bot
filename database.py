"""SQLiteデータベース管理モジュール"""
import aiosqlite
from datetime import date, datetime, timezone
from pathlib import Path

DB_PATH = Path(__file__).parent / "study_bot.db"


async def init_db() -> None:
    """テーブルを初期化する"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript("""
            CREATE TABLE IF NOT EXISTS study_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                guild_id INTEGER NOT NULL,
                start_time TEXT NOT NULL,
                end_time TEXT,
                duration_seconds INTEGER,
                session_type TEXT DEFAULT 'manual'
            );

            CREATE TABLE IF NOT EXISTS pomodoro_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                guild_id INTEGER NOT NULL,
                start_time TEXT NOT NULL,
                end_time TEXT,
                completed INTEGER DEFAULT 0,
                phase TEXT DEFAULT 'work'
            );

            CREATE TABLE IF NOT EXISTS user_streaks (
                user_id INTEGER NOT NULL,
                guild_id INTEGER NOT NULL,
                current_streak INTEGER DEFAULT 0,
                longest_streak INTEGER DEFAULT 0,
                last_study_date TEXT,
                PRIMARY KEY (user_id, guild_id)
            );

            CREATE TABLE IF NOT EXISTS achievements (
                user_id INTEGER NOT NULL,
                guild_id INTEGER NOT NULL,
                achievement_id TEXT NOT NULL,
                achieved_at TEXT NOT NULL,
                PRIMARY KEY (user_id, guild_id, achievement_id)
            );
        """)
        await db.commit()


# ─── 自習セッション ───────────────────────────────────────────

async def start_study_session(user_id: int, guild_id: int, session_type: str = "manual") -> int:
    now = datetime.now(timezone.utc).isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "INSERT INTO study_sessions (user_id, guild_id, start_time, session_type) VALUES (?, ?, ?, ?)",
            (user_id, guild_id, now, session_type),
        )
        await db.commit()
        return cursor.lastrowid


async def end_study_session(session_id: int) -> int:
    """セッションを終了し、継続時間（秒）を返す"""
    now = datetime.now(timezone.utc)
    async with aiosqlite.connect(DB_PATH) as db:
        row = await (await db.execute(
            "SELECT start_time FROM study_sessions WHERE id = ?", (session_id,)
        )).fetchone()
        if not row:
            return 0
        start = datetime.fromisoformat(row[0])
        duration = int((now - start).total_seconds())
        await db.execute(
            "UPDATE study_sessions SET end_time = ?, duration_seconds = ? WHERE id = ?",
            (now.isoformat(), duration, session_id),
        )
        await db.commit()
        return duration


async def get_active_session(user_id: int, guild_id: int) -> tuple | None:
    async with aiosqlite.connect(DB_PATH) as db:
        return await (await db.execute(
            "SELECT id, start_time, session_type FROM study_sessions "
            "WHERE user_id = ? AND guild_id = ? AND end_time IS NULL "
            "ORDER BY start_time DESC LIMIT 1",
            (user_id, guild_id),
        )).fetchone()


async def get_total_study_seconds(user_id: int, guild_id: int) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        row = await (await db.execute(
            "SELECT COALESCE(SUM(duration_seconds), 0) FROM study_sessions "
            "WHERE user_id = ? AND guild_id = ? AND duration_seconds IS NOT NULL",
            (user_id, guild_id),
        )).fetchone()
        return row[0] if row else 0


async def get_today_study_seconds(user_id: int, guild_id: int) -> int:
    today = date.today().isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        row = await (await db.execute(
            "SELECT COALESCE(SUM(duration_seconds), 0) FROM study_sessions "
            "WHERE user_id = ? AND guild_id = ? AND date(start_time) = ? AND duration_seconds IS NOT NULL",
            (user_id, guild_id, today),
        )).fetchone()
        return row[0] if row else 0


async def get_ranking(guild_id: int, period: str = "weekly") -> list[tuple]:
    """期間別ランキング (user_id, total_seconds)"""
    if period == "daily":
        date_filter = "date(start_time) = date('now')"
    elif period == "weekly":
        date_filter = "date(start_time) >= date('now', '-6 days')"
    elif period == "monthly":
        date_filter = "date(start_time) >= date('now', '-29 days')"
    else:
        date_filter = "1=1"

    async with aiosqlite.connect(DB_PATH) as db:
        rows = await (await db.execute(
            f"SELECT user_id, SUM(duration_seconds) AS total "
            f"FROM study_sessions "
            f"WHERE guild_id = ? AND duration_seconds IS NOT NULL AND {date_filter} "
            f"GROUP BY user_id ORDER BY total DESC LIMIT 10",
            (guild_id,),
        )).fetchall()
        return rows


# ─── ポモドーロ ───────────────────────────────────────────────

async def start_pomodoro(user_id: int, guild_id: int) -> int:
    now = datetime.now(timezone.utc).isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "INSERT INTO pomodoro_sessions (user_id, guild_id, start_time) VALUES (?, ?, ?)",
            (user_id, guild_id, now),
        )
        await db.commit()
        return cursor.lastrowid


async def complete_pomodoro(session_id: int) -> None:
    now = datetime.now(timezone.utc).isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE pomodoro_sessions SET end_time = ?, completed = 1 WHERE id = ?",
            (now, session_id),
        )
        await db.commit()


async def get_pomodoro_count(user_id: int, guild_id: int) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        row = await (await db.execute(
            "SELECT COUNT(*) FROM pomodoro_sessions WHERE user_id = ? AND guild_id = ? AND completed = 1",
            (user_id, guild_id),
        )).fetchone()
        return row[0] if row else 0


# ─── ストリーク ───────────────────────────────────────────────

async def update_streak(user_id: int, guild_id: int) -> tuple[int, int]:
    """ストリークを更新し (current_streak, longest_streak) を返す"""
    today = date.today().isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        row = await (await db.execute(
            "SELECT current_streak, longest_streak, last_study_date FROM user_streaks "
            "WHERE user_id = ? AND guild_id = ?",
            (user_id, guild_id),
        )).fetchone()

        if row is None:
            current, longest, last = 1, 1, today
            await db.execute(
                "INSERT INTO user_streaks VALUES (?, ?, 1, 1, ?)",
                (user_id, guild_id, today),
            )
        else:
            current, longest, last = row
            if last == today:
                return current, longest
            yesterday = (date.today() - __import__("datetime").timedelta(days=1)).isoformat()
            if last == yesterday:
                current += 1
            else:
                current = 1
            longest = max(longest, current)
            await db.execute(
                "UPDATE user_streaks SET current_streak = ?, longest_streak = ?, last_study_date = ? "
                "WHERE user_id = ? AND guild_id = ?",
                (current, longest, today, user_id, guild_id),
            )
        await db.commit()
        return current, longest


async def get_streak(user_id: int, guild_id: int) -> tuple[int, int]:
    async with aiosqlite.connect(DB_PATH) as db:
        row = await (await db.execute(
            "SELECT current_streak, longest_streak FROM user_streaks WHERE user_id = ? AND guild_id = ?",
            (user_id, guild_id),
        )).fetchone()
        return row if row else (0, 0)


# ─── 実績 ─────────────────────────────────────────────────────

async def has_achievement(user_id: int, guild_id: int, achievement_id: str) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        row = await (await db.execute(
            "SELECT 1 FROM achievements WHERE user_id = ? AND guild_id = ? AND achievement_id = ?",
            (user_id, guild_id, achievement_id),
        )).fetchone()
        return row is not None


async def grant_achievement(user_id: int, guild_id: int, achievement_id: str) -> bool:
    """実績を付与。すでに持っていればFalseを返す"""
    if await has_achievement(user_id, guild_id, achievement_id):
        return False
    now = datetime.now(timezone.utc).isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO achievements VALUES (?, ?, ?, ?)",
            (user_id, guild_id, achievement_id, now),
        )
        await db.commit()
    return True


async def get_user_achievements(user_id: int, guild_id: int) -> list[str]:
    async with aiosqlite.connect(DB_PATH) as db:
        rows = await (await db.execute(
            "SELECT achievement_id FROM achievements WHERE user_id = ? AND guild_id = ? ORDER BY achieved_at",
            (user_id, guild_id),
        )).fetchall()
        return [r[0] for r in rows]
