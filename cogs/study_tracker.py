"""自習セッション追跡Cog（手動コマンド＆VC自動連動）"""
from datetime import datetime, timezone

import discord
from discord import app_commands
from discord.ext import commands

import database as db
from config import STUDY_VOICE_CHANNEL_IDS

# VC自習中のユーザー管理: {(user_id, guild_id): session_id}
_vc_sessions: dict[tuple[int, int], int] = {}


def _format_duration(seconds: int) -> str:
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    if h > 0:
        return f"{h}時間{m}分{s}秒"
    if m > 0:
        return f"{m}分{s}秒"
    return f"{s}秒"


class StudyTrackerCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # ─── VC自動連動 ───────────────────────────────────────────

    @commands.Cog.listener()
    async def on_voice_state_update(
        self,
        member: discord.Member,
        before: discord.VoiceState,
        after: discord.VoiceState,
    ):
        if member.bot:
            return

        key = (member.id, member.guild.id)

        # 自習VCに入室
        if (
            after.channel is not None
            and after.channel.id in STUDY_VOICE_CHANNEL_IDS
            and (before.channel is None or before.channel.id not in STUDY_VOICE_CHANNEL_IDS)
        ):
            if key not in _vc_sessions:
                session_id = await db.start_study_session(member.id, member.guild.id, session_type="vc")
                _vc_sessions[key] = session_id
                self.bot.dispatch("study_session_started", member.id, member.guild.id)

        # 自習VCから退室
        elif (
            before.channel is not None
            and before.channel.id in STUDY_VOICE_CHANNEL_IDS
            and (after.channel is None or after.channel.id not in STUDY_VOICE_CHANNEL_IDS)
        ):
            if key in _vc_sessions:
                session_id = _vc_sessions.pop(key)
                duration = await db.end_study_session(session_id)
                await db.update_streak(member.id, member.guild.id)
                self.bot.dispatch("study_session_ended", member.id, member.guild.id, duration)

                try:
                    await member.send(
                        f"📚 お疲れさまでした！\n"
                        f"今回の自習時間: **{_format_duration(duration)}**\n"
                        f"引き続き頑張りましょう！"
                    )
                except discord.Forbidden:
                    pass

    # ─── 手動コマンド ─────────────────────────────────────────

    study_group = app_commands.Group(name="study", description="自習セッション管理")

    @study_group.command(name="start", description="手動で自習セッションを開始します")
    async def study_start(self, interaction: discord.Interaction):
        uid = interaction.user.id
        gid = interaction.guild_id
        existing = await db.get_active_session(uid, gid)
        if existing:
            start_dt = datetime.fromisoformat(existing[1])
            elapsed = int((datetime.now(timezone.utc) - start_dt).total_seconds())
            await interaction.response.send_message(
                f"⚠️ すでに自習中です（{_format_duration(elapsed)} 経過）。\n"
                f"停止するには `/study stop` を使ってください。",
                ephemeral=True,
            )
            return

        session_id = await db.start_study_session(uid, gid)
        self.bot.dispatch("study_session_started", uid, gid)
        await interaction.response.send_message(
            f"📖 自習開始！集中して頑張ってください！\n"
            f"（終了時は `/study stop`）",
            ephemeral=True,
        )

    @study_group.command(name="stop", description="手動で自習セッションを終了します")
    async def study_stop(self, interaction: discord.Interaction):
        uid = interaction.user.id
        gid = interaction.guild_id
        session = await db.get_active_session(uid, gid)
        if not session:
            await interaction.response.send_message(
                "自習セッションを開始していません。`/study start` で開始できます。",
                ephemeral=True,
            )
            return

        session_id = session[0]
        duration = await db.end_study_session(session_id)
        current_streak, longest_streak = await db.update_streak(uid, gid)
        self.bot.dispatch("study_session_ended", uid, gid, duration)

        today_total = await db.get_today_study_seconds(uid, gid)

        await interaction.response.send_message(
            f"✅ 自習終了！お疲れさまでした！\n"
            f"今回: **{_format_duration(duration)}**\n"
            f"今日の合計: **{_format_duration(today_total)}**\n"
            f"🔥 連続記録: **{current_streak}日**（最長: {longest_streak}日）"
        )

    @study_group.command(name="status", description="現在の自習状況を確認します")
    async def study_status(self, interaction: discord.Interaction):
        uid = interaction.user.id
        gid = interaction.guild_id
        session = await db.get_active_session(uid, gid)

        if not session:
            today = await db.get_today_study_seconds(uid, gid)
            total = await db.get_total_study_seconds(uid, gid)
            current_streak, longest_streak = await db.get_streak(uid, gid)
            await interaction.response.send_message(
                f"📊 **{interaction.user.display_name}** の自習状況\n"
                f"今日: **{_format_duration(today)}**\n"
                f"累計: **{_format_duration(total)}**\n"
                f"🔥 連続: **{current_streak}日**（最長: {longest_streak}日）",
                ephemeral=True,
            )
            return

        start_dt = datetime.fromisoformat(session[1])
        elapsed = int((datetime.now(timezone.utc) - start_dt).total_seconds())
        session_type = "VC自動" if session[2] == "vc" else "手動"

        await interaction.response.send_message(
            f"📖 **自習中** ({session_type})\n"
            f"経過時間: **{_format_duration(elapsed)}**",
            ephemeral=True,
        )

    @study_group.command(name="stats", description="自分の統計情報を表示します")
    async def study_stats(self, interaction: discord.Interaction):
        uid = interaction.user.id
        gid = interaction.guild_id

        today = await db.get_today_study_seconds(uid, gid)
        total = await db.get_total_study_seconds(uid, gid)
        current_streak, longest_streak = await db.get_streak(uid, gid)
        pomodoro_count = await db.get_pomodoro_count(uid, gid)

        embed = discord.Embed(
            title=f"📊 {interaction.user.display_name} の自習統計",
            color=discord.Color.blue(),
        )
        embed.add_field(name="今日の勉強時間", value=_format_duration(today), inline=True)
        embed.add_field(name="累計勉強時間", value=_format_duration(total), inline=True)
        embed.add_field(name="\u200b", value="\u200b", inline=True)
        embed.add_field(name="🔥 連続記録", value=f"{current_streak}日", inline=True)
        embed.add_field(name="🏆 最長連続", value=f"{longest_streak}日", inline=True)
        embed.add_field(name="🍅 ポモドーロ完了", value=f"{pomodoro_count}回", inline=True)
        embed.set_thumbnail(url=interaction.user.display_avatar.url)

        await interaction.response.send_message(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(StudyTrackerCog(bot))
