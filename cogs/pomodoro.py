"""ポモドーロタイマーCog"""
import asyncio
from datetime import datetime, timezone

import discord
from discord import app_commands
from discord.ext import commands

import database as db
from config import (
    POMODORO_WORK_MINUTES,
    POMODORO_BREAK_MINUTES,
    POMODORO_LONG_BREAK_MINUTES,
    POMODORO_SESSIONS_BEFORE_LONG_BREAK,
)

# ユーザーごとの進行中ポモドーロ情報
# {user_id: {"task": asyncio.Task, "session_id": int, "phase": str, "count": int}}
_active: dict[int, dict] = {}


def _fmt_time(minutes: int) -> str:
    return f"{minutes}分" if minutes < 60 else f"{minutes // 60}時間{minutes % 60}分"


class PomodoroCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # ─── スラッシュコマンド ────────────────────────────────────

    pomodoro_group = app_commands.Group(name="pomodoro", description="ポモドーロタイマー")

    @pomodoro_group.command(name="start", description="ポモドーロタイマーを開始します（デフォルト25分集中/5分休憩）")
    @app_commands.describe(
        work="集中時間（分）",
        short_break="短い休憩（分）",
    )
    async def pomodoro_start(
        self,
        interaction: discord.Interaction,
        work: int = POMODORO_WORK_MINUTES,
        short_break: int = POMODORO_BREAK_MINUTES,
    ):
        uid = interaction.user.id
        if uid in _active:
            await interaction.response.send_message(
                "⚠️ すでにポモドーロを実行中です。`/pomodoro stop` で停止してください。",
                ephemeral=True,
            )
            return

        await interaction.response.send_message(
            f"🍅 ポモドーロ開始！\n"
            f"**集中 {_fmt_time(work)}** → 休憩 {_fmt_time(short_break)} のサイクルを開始します。\n"
            f"（{POMODORO_SESSIONS_BEFORE_LONG_BREAK}セット後に長い休憩 {_fmt_time(POMODORO_LONG_BREAK_MINUTES)}）\n"
            f"集中してください！⏱️"
        )

        task = asyncio.create_task(
            self._run_pomodoro(interaction, uid, work, short_break)
        )
        _active[uid] = {"task": task, "count": 0}

    async def _run_pomodoro(
        self,
        interaction: discord.Interaction,
        uid: int,
        work: int,
        short_break: int,
    ):
        count = 0
        try:
            while uid in _active:
                count += 1
                session_id = await db.start_pomodoro(uid, interaction.guild_id)
                _active[uid]["session_id"] = session_id
                _active[uid]["phase"] = "work"
                _active[uid]["count"] = count

                # 集中フェーズ
                await asyncio.sleep(work * 60)
                if uid not in _active:
                    break

                await db.complete_pomodoro(session_id)
                # 実績チェックはachievements cogに委任
                self.bot.dispatch("pomodoro_completed", uid, interaction.guild_id)

                # 休憩フェーズ
                is_long = count % POMODORO_SESSIONS_BEFORE_LONG_BREAK == 0
                break_min = POMODORO_LONG_BREAK_MINUTES if is_long else short_break
                break_label = "長い休憩" if is_long else "休憩"

                try:
                    await interaction.user.send(
                        f"🍅 **{count}セット目完了！** {break_label}は {_fmt_time(break_min)} です。\n"
                        f"終わったら自動で次のセットが始まります。\n"
                        f"（止める場合は `/pomodoro stop`）"
                    )
                except discord.Forbidden:
                    pass  # DMが無効なユーザーは無視

                _active[uid]["phase"] = "break"
                await asyncio.sleep(break_min * 60)
                if uid not in _active:
                    break

                try:
                    await interaction.user.send(
                        f"⏰ 休憩終了！第{count + 1}セット目を始めましょう！💪"
                    )
                except discord.Forbidden:
                    pass

        except asyncio.CancelledError:
            pass
        finally:
            _active.pop(uid, None)

    @pomodoro_group.command(name="stop", description="進行中のポモドーロを停止します")
    async def pomodoro_stop(self, interaction: discord.Interaction):
        uid = interaction.user.id
        if uid not in _active:
            await interaction.response.send_message(
                "ポモドーロは実行中ではありません。", ephemeral=True
            )
            return

        info = _active.pop(uid)
        info["task"].cancel()

        count = info.get("count", 0)
        phase = info.get("phase", "work")
        phase_label = "集中中" if phase == "work" else "休憩中"

        await interaction.response.send_message(
            f"⏹️ ポモドーロを停止しました。\n"
            f"完了セット数: **{count}**（現在 {phase_label}）\n"
            f"お疲れさまでした！"
        )

    @pomodoro_group.command(name="status", description="現在のポモドーロの状態を確認します")
    async def pomodoro_status(self, interaction: discord.Interaction):
        uid = interaction.user.id
        if uid not in _active:
            await interaction.response.send_message(
                "ポモドーロは実行中ではありません。", ephemeral=True
            )
            return

        info = _active[uid]
        phase = "集中中 🔥" if info.get("phase") == "work" else "休憩中 ☕"
        await interaction.response.send_message(
            f"🍅 ポモドーロ実行中！\n"
            f"現在のフェーズ: **{phase}**\n"
            f"完了セット数: **{info.get('count', 0)}**",
            ephemeral=True,
        )


async def setup(bot: commands.Bot):
    await bot.add_cog(PomodoroCog(bot))
