"""ランキング表示Cog"""
import discord
from discord import app_commands
from discord.ext import commands

import database as db


def _fmt(seconds: int) -> str:
    h = seconds // 3600
    m = (seconds % 3600) // 60
    if h > 0:
        return f"{h}h{m:02d}m"
    return f"{m}m"


MEDALS = ["🥇", "🥈", "🥉"]


class RankingCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="ranking", description="サーバー内の勉強時間ランキングを表示します")
    @app_commands.describe(period="集計期間（daily / weekly / monthly / all）")
    @app_commands.choices(period=[
        app_commands.Choice(name="今日", value="daily"),
        app_commands.Choice(name="今週（直近7日）", value="weekly"),
        app_commands.Choice(name="今月（直近30日）", value="monthly"),
        app_commands.Choice(name="全期間", value="all"),
    ])
    async def ranking(
        self,
        interaction: discord.Interaction,
        period: app_commands.Choice[str] = None,
    ):
        period_value = period.value if period else "weekly"
        period_label = period.name if period else "今週（直近7日）"

        rows = await db.get_ranking(interaction.guild_id, period_value)

        if not rows:
            await interaction.response.send_message(
                "まだ記録がありません。`/study start` で自習を始めましょう！",
                ephemeral=True,
            )
            return

        embed = discord.Embed(
            title=f"📚 勉強時間ランキング — {period_label}",
            color=discord.Color.gold(),
        )

        lines = []
        my_rank = None
        uid = interaction.user.id

        for i, (user_id, total_sec) in enumerate(rows):
            medal = MEDALS[i] if i < 3 else f"`{i + 1}.`"
            member = interaction.guild.get_member(user_id)
            name = member.display_name if member else f"ユーザー({user_id})"
            line = f"{medal} **{name}** — {_fmt(total_sec)}"
            lines.append(line)
            if user_id == uid:
                my_rank = i + 1

        embed.description = "\n".join(lines)

        if my_rank:
            embed.set_footer(text=f"あなたの順位: {my_rank}位")
        else:
            embed.set_footer(text="あなたはまだランキング外です。自習を始めましょう！")

        await interaction.response.send_message(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(RankingCog(bot))
