import os
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN", "")

# 自習VC: カンマ区切りのチャンネルIDを読み込む
_vc_ids = os.getenv("STUDY_VOICE_CHANNEL_IDS", "")
STUDY_VOICE_CHANNEL_IDS: set[int] = {
    int(x.strip()) for x in _vc_ids.split(",") if x.strip().isdigit()
}

NOTIFY_CHANNEL_ID: int | None = (
    int(os.getenv("NOTIFY_CHANNEL_ID", "0")) or None
)

# ポモドーロのデフォルト設定（分）
POMODORO_WORK_MINUTES = 25
POMODORO_BREAK_MINUTES = 5
POMODORO_LONG_BREAK_MINUTES = 15
POMODORO_SESSIONS_BEFORE_LONG_BREAK = 4

# 実績の定義
ACHIEVEMENTS = {
    "first_step": {
        "name": "はじめの一歩",
        "emoji": "🌱",
        "desc": "初めての自習セッションを完了",
    },
    "streak_7": {
        "name": "1週間継続",
        "emoji": "🔥",
        "desc": "7日連続で勉強",
    },
    "streak_30": {
        "name": "1ヶ月継続",
        "emoji": "🏆",
        "desc": "30日連続で勉強",
    },
    "total_10h": {
        "name": "10時間達成",
        "emoji": "⏱️",
        "desc": "累計勉強時間10時間",
    },
    "total_100h": {
        "name": "100時間達成",
        "emoji": "💎",
        "desc": "累計勉強時間100時間",
    },
    "pomodoro_10": {
        "name": "ポモドーロ戦士",
        "emoji": "🍅",
        "desc": "ポモドーロを10回完了",
    },
    "pomodoro_100": {
        "name": "ポモドーロマスター",
        "emoji": "👑",
        "desc": "ポモドーロを100回完了",
    },
    "early_bird": {
        "name": "早起き",
        "emoji": "🌅",
        "desc": "午前8時前に勉強を開始",
    },
    "night_owl": {
        "name": "夜型",
        "emoji": "🦉",
        "desc": "午後11時以降に勉強を開始",
    },
}
