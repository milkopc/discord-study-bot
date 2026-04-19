"""自習Botのエントリーポイント"""
import asyncio
import logging

import discord
from discord.ext import commands

import database as db
from config import TOKEN

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("study_bot")


class StudyBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.voice_states = True
        intents.members = True
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self):
        await db.init_db()
        log.info("データベース初期化完了")

        cogs = [
            "cogs.pomodoro",
            "cogs.study_tracker",
            "cogs.ranking",
            "cogs.achievements",
        ]
        for cog in cogs:
            await self.load_extension(cog)
            log.info(f"Cog読み込み完了: {cog}")

        # スラッシュコマンドをDiscordに同期
        synced = await self.tree.sync()
        log.info(f"スラッシュコマンド同期完了: {len(synced)}件")

    async def on_ready(self):
        log.info(f"ログイン完了: {self.user} (ID: {self.user.id})")
        await self.change_presence(
            activity=discord.Activity(
                type=discord.ActivityType.watching,
                name="みんなの自習 📚",
            )
        )


async def main():
    if not TOKEN:
        log.error(
            "DISCORD_TOKENが設定されていません。\n"
            ".env ファイルを作成し DISCORD_TOKEN=... を記入してください。"
        )
        return

    bot = StudyBot()
    async with bot:
        await bot.start(TOKEN)


if __name__ == "__main__":
    asyncio.run(main())
