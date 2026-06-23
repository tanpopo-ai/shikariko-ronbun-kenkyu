# 論文・トピックス 自動レジュメ配信

指定した **周期・キーワード・本数** に従って論文/トピックスを自動検索し、
外国語ソースは **日本語に翻訳** したうえで **要点・背景・Material&Method・結果・結論**
をまとめたレジュメを生成し、**Microsoft Teams** に配信します。

```
┌──────────┐   ┌──────────────┐   ┌────────────┐   ┌──────────────┐
│ GitHub   │→ │ 検索          │→ │ Claude       │→ │ Teams        │
│ Actions  │   │ (4ソース横断) │   │ 翻訳+要約     │   │ Webhook 配信 │
│ (cron)   │   └──────────────┘   └────────────┘   └──────────────┘
└──────────┘          ↓ 重複除去(state/seen.json)
```

## 構成

| 要素 | 採用 |
|------|------|
| 検索ソース | PubMed / arXiv / Semantic Scholar / CrossRef（横断） |
| 翻訳・要約 | Claude API (`claude-opus-4-8`) |
| 配信先 | Microsoft Teams（Incoming Webhook） |
| 実行 | GitHub Actions（cron スケジュール） |

## 仕組み（周期・キーワード・本数）

- **周期** … `.github/workflows/digest.yml` の `cron`（UTC）で制御。`config.yaml` の `schedule` は対象期間(`since_days`)とメモ。
- **キーワード** … `config.yaml` の `queries[].keywords`（`match: all`=AND / `any`=OR）。
- **本数** … `config.yaml` の `queries[].limit`（クエリ単位の最大配信本数。ソース横断で重複除去後に上限適用）。

## セットアップ

### 1. Teams Incoming Webhook URL を取得
新しい Teams では **Workflows（Power Automate）** の
「Webhook 要求を受信したらチャネルに投稿」テンプレートから Webhook URL を発行します
（旧 Office365 コネクタは 2025 年以降非推奨。その場合は `config.yaml` の
`delivery.teams.format` を `connector` にしてください）。

### 2. GitHub Secrets を登録
リポジトリの **Settings → Secrets and variables → Actions** に以下を登録:

| Secret | 必須 | 用途 |
|--------|------|------|
| `ANTHROPIC_API_KEY` | ✅ | Claude API キー |
| `TEAMS_WEBHOOK_URL` | ✅ | Teams Webhook URL |
| `NCBI_API_KEY` | 任意 | PubMed のレート制限緩和 |
| `SEMANTIC_SCHOLAR_API_KEY` | 任意 | Semantic Scholar のレート緩和 |

### 3. クエリを編集
`config.yaml` の `queries` を目的に合わせて編集します。

### 4. 動作確認
GitHub の **Actions → 論文レジュメ配信 → Run workflow** で `dry_run` を有効にして手動実行できます。

## ローカル実行

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
export TEAMS_WEBHOOK_URL=https://...

# Teamsへ送らず output/ にMarkdownで保存（動作確認）
python -m src.main --dry-run --verbose

# 検索のみ確認（Claude呼び出しなし）
python -m src.main --dry-run --no-claude --verbose

# 本番（Teamsへ配信）
python -m src.main --verbose
```

## ディレクトリ構成

```
config.yaml                 設定（周期メモ・キーワード・本数・配信先）
.github/workflows/digest.yml  スケジュール実行ワークフロー
src/
  main.py                   オーケストレーション
  config.py                 設定読み込み
  models.py                 Paper / Resume データモデル
  state.py                  配信済み重複防止
  summarize.py              Claude 翻訳+レジュメ生成
  sources/                  PubMed / arXiv / Semantic Scholar / CrossRef
  delivery/teams.py         Teams Webhook 配信
state/seen.json             配信済み論文ID（自動更新）
```

## カスタマイズのヒント

- **メール配信も追加したい** … `src/delivery/` に `EmailDelivery` を追加し `main.py` で併用すれば拡張できます（送信先質問でTeamsを選択したため現状はTeamsのみ実装）。
- **配信頻度を変える** … `digest.yml` の `cron` と `config.yaml` の `since_days` を揃えると重複が出にくいです。
- **要約の粒度を変える** … `src/summarize.py` のプロンプト（`_USER_TEMPLATE`）を編集します。
