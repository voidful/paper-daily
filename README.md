# 📰 Daily Paper Scout

[![Daily Paper Crawl](https://github.com/voidful/paper-daily/actions/workflows/daily-crawl.yml/badge.svg)](https://github.com/voidful/paper-daily/actions/workflows/daily-crawl.yml)

GitHub Actions 每日自動從 **6 個來源** 抓取 ML / AI / Speech 論文，去重合併後存成結構化 JSON。  
作為論文資料庫供 LLM（Grok、Claude、GPT 等）讀取並產出個人化篩選報告。

---

## ✨ Features

- 🕐 **每日自動執行** — GitHub Actions 在 UTC+8 08:30 自動抓取
- 🔀 **六來源聚合** — HuggingFace / arXiv / Semantic Scholar / Papers With Code / alphaXiv
- 🧹 **智慧去重** — 以 arXiv ID 為主鍵，合併多來源 metadata
- 📊 **預排序優先級** — 基於關鍵字命中、多來源交叉、社群熱度、追蹤作者
- 🤖 **LLM-Ready** — JSON 可直接被 Grok Task / Claude / GPT 讀取篩選

---

## 從最近三份日報找語音辨識論文

在專案根目錄用 Python 3.9 以上版本執行。只讀本機資料，可離線使用，不需安裝套件或設定 API 金鑰。

```bash
python3 scripts/search.py ASR "speech recognition" --title-only --days 3
```

搜尋詞命中任一個就會列出。大小寫和全半形視為相同，`ASR` 不會命中 `ASR2`。拿掉 `--title-only` 可一併搜尋摘要。

想重跑同一段時間，請保留資料版本，搭配 `--through` 指定最後日期。以 2026-12-26 為止的三份日報為例，標題共命中 44 筆，合併後為 17 篇。

```bash
python3 scripts/search.py ASR "speech recognition" --title-only --days 3 --through 2026-12-26 --limit 20 --json
```

- `reports` 是實際搜尋的日報日期。`--days` 按索引從新到舊取最多幾份，含指定日，遇到日期間隔時往前補。缺檔或格式錯誤會中止並回傳 2。
- `matched_rows` 是合併前的命中筆數，`unique` 是合併後篇數。`--limit` 只影響列出的結果，預設 10 篇。無命中時結果為空，回傳 0。
- 有 ID 時依移除版本尾碼的 arXiv ID 合併，其次依網址，兩者皆無才用標題。無 ID 的同名作品可能合併，跨識別方式的紀錄仍保留。請依來源核對。
- 每篇保留命中日期 `dates` 和來源集合 `sources`，依最近一次命中的 `priority` 由高到低排序。這是日報預排序分數，和論文品質無關。

執行 `python3 -m unittest discover -s tests` 可用合成日報核對篩選與合併規則。

## 📁 目錄結構

```
paper-daily/
├── .github/workflows/
│   └── daily-crawl.yml      ← GitHub Actions 定時排程
├── scripts/
│   ├── search.py             ← 離線跨日搜尋
│   └── crawl.py              ← 爬蟲主程式
├── data/
│   ├── index.json             ← 所有日期的索引
│   ├── 2026-04-16.json        ← 當天所有論文（去重、預排序）
│   ├── 2026-04-15.json
│   └── ...
├── grok-task-prompt.md        ← Grok Task 用的 prompt 範本
├── .gitignore
└── README.md
```

---

## 📄 JSON 格式

### `data/index.json`

```json
{
  "latest": "2026-04-16",
  "entries": [
    {
      "date": "2026-04-16",
      "file": "2026-04-16.json",
      "total_papers": 185,
      "keyword_matched": 32,
      "crawled_at": "2026-04-16T00:30:00Z"
    }
  ]
}
```

### `data/{YYYY-MM-DD}.json`

```json
{
  "date": "2026-04-16",
  "crawled_at": "2026-04-16T00:30:00Z",
  "stats": {
    "sources": { "huggingface": 45, "arxiv_cs.CL": 80, "..." : "..." },
    "total_crawled": 350,
    "after_dedup": 280,
    "keyword_matched": 35
  },
  "papers": [
    {
      "id": "2406.12345",
      "title": "Neural Audio Codec with Semantic Alignment",
      "authors": ["Alice", "Bob"],
      "abstract": "We propose a novel ...",
      "sources": ["huggingface", "arxiv_cs.CL"],
      "url": "https://arxiv.org/abs/2406.12345",
      "keyword_hits": 5,
      "priority": 65.0,
      "upvotes": 12,
      "tracked_author": "Hung-yi Lee"
    }
  ]
}
```

---

## 🌐 資料來源

| Source | Method | Rate Limit | Notes |
|--------|--------|------------|-------|
| HuggingFace Daily Papers | REST API | None | 社群投票數 (`upvotes`) |
| arXiv (cs.CL, cs.SD, cs.AI, eess.AS) | Atom API | 3s interval | 按分類抓最新 80 篇 |
| arXiv keyword search | Atom API | 3s interval | 5 組關鍵字各抓 15 篇 |
| Semantic Scholar | Graph API v1 | 1s interval | 追蹤特定作者的最新論文 |
| Papers With Code | REST API v1 | None | 最新 50 篇 |
| alphaXiv trending | Web scraping | Best effort | 熱門論文排名 |

### 追蹤研究者

| Researcher | Semantic Scholar ID |
|------------|---------------------|
| Hung-yi Lee | `2364785` |
| Abdelrahman Mohamed | `40aborahman` |
| Shinji Watanabe | `1757803` |
| Kaiming He | `1771551` |

---

## 🔑 關鍵字系統

爬蟲會計算每篇論文的 `keyword_hits`，匹配的關鍵字涵蓋：

- **Audio/Speech**: audio codec, neural codec, TTS, ASR, voice cloning, HuBERT, wav2vec ...
- **Methods**: continual fine-tuning, inference-time scaling, early exit, DPO ...
- **Models**: LoRA, PEFT, multimodal, large language model, Qwen2-Audio ...

完整列表見 [`scripts/crawl.py`](scripts/crawl.py) 中的 `KEYWORDS` 變數。

---

## 🤖 LLM 讀取方式

### 直接讀取 Raw URL

```
https://raw.githubusercontent.com/voidful/paper-daily/main/data/index.json
https://raw.githubusercontent.com/voidful/paper-daily/main/data/{YYYY-MM-DD}.json
```

### 搭配 Grok Task

參考 [`grok-task-prompt.md`](grok-task-prompt.md) 的 prompt 範本，設定 Grok 每日自動讀取 JSON 並產出個人化論文報告。

### 篩選建議

| 欄位 | 用途 |
|------|------|
| `keyword_hits ≥ 3` | 強候選，與研究方向高度相關 |
| `priority ≥ 50` | 綜合評分高（多來源 + 關鍵字 + 熱度） |
| `tracked_author` 不為空 | 追蹤研究者的新論文 |
| `sources` 長度 ≥ 2 | 多平台同時出現，值得注意 |

---

## 🚀 Setup

### 使用方式（推薦）

1. **Fork** 這個 repository
2. GitHub Actions 會自動啟用
3. 每天 **UTC 00:30**（台北時間 08:30）自動執行爬蟲
4. 資料會自動 commit 到 `data/` 資料夾

> **不需要任何 API key。** 所有資料來源都使用公開 API。

### 手動觸發

到 **Actions → Daily Paper Crawl → Run workflow**，可以指定日期或留空使用今天。

### 本地開發

```bash
# 執行爬蟲
python scripts/crawl.py

# 指定日期
SCOUT_DATE=2026-04-15 python scripts/crawl.py
```

---

## 📊 排序邏輯

每篇論文的 `priority` 分數計算方式：

| 因子 | 加分 |
|------|------|
| 每個關鍵字命中 | +10 |
| 每多出現一個來源 | +15 |
| HuggingFace upvotes（上限 50） | +0.5/vote |
| 追蹤研究者 | +20 |
| 引用數（上限 100） | +0.1/cite |
| alphaXiv 趨勢排名 | +max(0, 20-rank) |

---

## 📝 License

MIT
