"""実績・ストリーク管理Cog"""
from datetime import datetime, timezone

import discord
from discord import app_commands
from discord.ext import commands

import database as db
from config import ACHIEVEMENTS


class AchievementsCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # ─── イベントリスナー ─────────────────────────────────────

    @commands.Cog.listener()
    async def on_study_session_ended(self, user_id: int, guild_id: int, duration_seconds: int):
        """自習セッション終了時に実績チェック"""
        await self._check_and_grant(user_id, guild_id)

    @commands.Cog.listener()
    async def on_study_session_started(self, user_id: int, guild_id: int):
        """自習セッション開始時刻で早起き/夜型チェック"""
        now = datetime.now(timezone.utc).astimezone()
        hour = now.hour

        guild = self.bot.get_guild(guild_id)
        member = guild.get_member(user_id) if guild else None

        if hour < 8:
            granted = await db.grant_achievement(user_id, guild_id, "early_bird")
            if granted and member:
                await self._notify(member, "early_bird")
        if hour >= 23:
            granted = await db.grant_achievement(user_id, guild_id, "night_owl")
            if granted and member:
                await self._notify(member, "night_owl")

    @commands.Cog.listener()
    async def on_pomodoro_completed(self, user_id: int, guild_id: int):
        """ポモドーロ完了時の実績チェック"""
        count = await db.get_pomodoro_count(user_id, guild_id)
        guild = self.bot.get_guild(guild_id)
        member = guild.get_member(user_id) if guild else None

        for threshold, achievement_id in [(10, "pomodoro_10"), (100, "pomodoro_100")]:
            if count >= threshold:
                granted = await db.grant_achievement(user_id, guild_id, achievement_id)
                if granted and member:
                    await self._notify(member, achievement_id)

    async def _check_and_grant(self, user_id: int, guild_id: int):
        guild = self.bot.get_guild(guild_id)
        member = guild.get_member(user_id) if guild else None

        total_sec = await db.get_total_study_seconds(user_id, guild_id)
        current_streak, _ = await db.get_streak(user_id, guild_id)

        checks = [
            ("first_step", True),
            ("total_10h", total_sec >= 36000),
            ("total_100h", total_sec >= 360000),
            ("streak_7", current_streak >= 7),
            ("streak_30", current_streak >= 30),
        ]

        for achievement_id, condition in checks:
            if condition:
                granted = await db.grant_achievement(user_id, guild_id, achievement_id)
                if granted and member:
                    await self._notify(member, achievement_id)

    async def _notify(self, member: discord.Member, achievement_id: str):
        """実績取得をDMまたはサーバーチャンネルで通知"""
        info = ACHIEVEMENTS.get(achievement_id)
        if not info:
            return
        try:
            await member.send(
                f"🎉 **実績解除！**\n"
                f"{info['emoji']} **{info['name']}**\n"
                f"_{info['desc']}_"
            )
        except discord.Forbidden:
            pass

    # ─── スラッシュコマンド ────────────────────────────────────

    @app_commands.command(name="achievements", description="実績一覧を表示します")
    @app_commands.describe(member="確認するメンバー（省略時は自分）")
    async def achievements_cmd(
        self,
        interaction: discord.Interaction,
        member: discord.Member = None,
    ):
        target = member or interaction.user
        earned_ids = await db.get_user_achievements(target.id, interaction.guild_id)
        earned_set = set(earned_ids)

        embed = discord.Embed(
            title=f"🏅 {target.display_name} の実績",
            color=discord.Color.purple(),
        )

        lines = []
        for ach_id, info in ACHIEVEMENTS.items():
            if ach_id in earned_set:
                lines.append(f"{info['emoji']} **{info['name']}** — {info['desc']}")
            else:
                lines.append(f"🔒 ~~{info['name']}~~ — {info['desc']}")

        embed.description = "\n".join(lines)
        embed.set_footer(text=f"取得済み: {len(earned_set)} / {len(ACHIEVEMENTS)}")
        embed.set_thumbnail(url=target.display_avatar.url)

        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="streak", description="連続記録を確認します")
    @app_commands.describe(member="確認するメンバー（省略時は自分）")
    async def streak_cmd(
        self,
        interaction: discord.Interaction,
        member: discord.Member = None,
    ):
        target = member or interaction.user
        current, longest = await db.get_streak(target.id, interaction.guild_id)

        fire = "🔥" * min(current, 10)
        embed = discord.Embed(
            title=f"🔥 {target.display_name} の連続記録",
            color=discord.Color.orange(),
        )
        embed.add_field(name="現在の連続日数", value=f"**{current}日**\n{fire}", inline=True)
        embed.add_field(name="最長記録", value=f"**{longest}日**", inline=True)
        embed.set_thumbnail(url=target.display_avatar.url)

        await interaction.response.send_message(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(AchievementsCog(bot))
