# 自習Bot セットアップガイド

## 1. 依存パッケージのインストール

```bash
cd study_bot
pip install -r requirements.txt
```

## 2. Discord Developer Portalでボットを作成

1. https://discord.com/developers/applications にアクセス
2. **New Application** をクリック → 名前を入力
3. 左メニュー **Bot** → **Add Bot**
4. **TOKEN** の「Reset Token」でトークンをコピー
5. 以下の **Privileged Gateway Intents** を有効化：
   - `SERVER MEMBERS INTENT` ✅
   - `PRESENCE INTENT` ✅（任意）

## 3. ボットをサーバーに招待

左メニュー **OAuth2 → URL Generator** で以下を選択：

- Scopes: `bot`, `applications.commands`
- Bot Permissions:
  - `Send Messages`
  - `Embed Links`
  - `Read Message History`
  - `View Channels`
  - `Connect`（VCチャンネル読み取り用）

生成されたURLをブラウザで開いてサーバーに招待。

## 4. .env ファイルを作成

```bash
cp .env.example .env
```

`.env` を編集：

```
DISCORD_TOKEN=ここにトークンを貼り付け

# 自習部屋にするVoiceチャンネルのIDを入力
# チャンネルを右クリック → IDをコピー（開発者モードが必要）
STUDY_VOICE_CHANNEL_IDS=123456789012345678

# 通知を送るテキストチャンネルのID（任意）
NOTIFY_CHANNEL_ID=
```

> **開発者モードの有効化**: Discordの設定 → 詳細設定 → 開発者モード をオン

## 5. ボットを起動

```bash
python main.py
```

初回起動時にスラッシュコマンドがDiscordに同期されます（反映まで最大1時間かかる場合あり）。

---

## 使えるコマンド一覧

| コマンド | 説明 |
|---|---|
| `/study start` | 手動で自習を開始 |
| `/study stop` | 手動で自習を終了（結果表示） |
| `/study status` | 現在の自習状況を確認 |
| `/study stats` | 自分の統計（今日・累計・ストリーク・ポモドーロ）|
| `/pomodoro start` | ポモドーロタイマー開始（25分集中/5分休憩）|
| `/pomodoro stop` | ポモドーロを停止 |
| `/pomodoro status` | 現在のポモドーロ状態を確認 |
| `/ranking` | サーバー内勉強時間ランキング |
| `/achievements` | 実績一覧を表示 |
| `/streak` | 連続記録を確認 |

## VC自動記録について

`.env` の `STUDY_VOICE_CHANNEL_IDS` に設定したVoiceチャンネルに参加すると
自動で自習セッションが開始され、退出時に記録・DM通知が届きます。

---

## 実績一覧

| 実績 | 条件 |
|---|---|
| 🌱 はじめの一歩 | 初回自習完了 |
| 🔥 1週間継続 | 7日連続で勉強 |
| 🏆 1ヶ月継続 | 30日連続で勉強 |
| ⏱️ 10時間達成 | 累計10時間 |
| 💎 100時間達成 | 累計100時間 |
| 🍅 ポモドーロ戦士 | ポモドーロ10回完了 |
| 👑 ポモドーロマスター | ポモドーロ100回完了 |
| 🌅 早起き | 午前8時前に自習開始 |
| 🦉 夜型 | 午後11時以降に自習開始 |
