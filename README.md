# Daily Digest

每日資訊摘要 CLI 工具。自動抓取 Podcast、YouTube 頻道的最新內容，用 AI 產生詳細繁體中文報告，推送到 Discord。

## 功能

- **Podcast** — 下載音檔，用 faster-whisper 本地轉錄
- **YouTube** — 抓字幕，沒字幕則下載音檔轉錄
- **AI 摘要** — Claude API 產生詳細報告
- **綜合思考** — 跨來源分析，找出共同主題與矛盾觀點
- **去重** — digest-state.json 記錄已處理項目，不重複摘要
- **Discord 推送** — 自動分段，支援超過 2000 字

## 安裝

```bash
# 需要 uv (https://docs.astral.sh/uv/)
uv sync
```

## 設定

```bash
# 1. 設定 API key
echo "ANTHROPIC_API_KEY=sk-ant-xxx" > .env

# 2. 設定 Discord webhook
echo "https://discord.com/api/webhooks/..." > config/discord-webhook.txt

# 3. 編輯來源
vim config/sources.yaml
```

`config/sources.yaml` 支援的來源類型見檔案內註解。

## 使用

```bash
# 乾跑（不推送 Discord）
uv run daily-digest run --dry-run

# 完整執行
uv run daily-digest run

# 指定設定目錄和輸出目錄
uv run daily-digest run --config-dir ./config --output-dir ./summaries
```

## 輸出

```
summaries/
├── 2026-03-02.md              # 當日摘要報告 + 綜合思考
└── transcripts/
    └── 2026-03-02_標題.txt     # 原始轉錄文字
```

## 排程（macOS launchd）

`scripts/daily-digest.sh` 已設定好，搭配 launchd plist 即可每日自動執行。
