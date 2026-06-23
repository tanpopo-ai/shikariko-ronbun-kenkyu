"""エントリポイント: 検索 → 翻訳/要約 → Teams配信 を実行する。

使い方:
    python -m src.main                 # config.yaml で本番実行（Teamsへ配信）
    python -m src.main --dry-run       # Teamsへ送らず output/ にMarkdown保存
    python -m src.main --config x.yaml # 設定ファイル指定
    python -m src.main --no-claude     # Claude呼び出しを省略（検索のみ確認）
"""
from __future__ import annotations

import argparse
import logging
import os
import sys
from datetime import datetime, timezone

from .config import Config, QueryConfig, load_config
from .delivery import TeamsWebhookDelivery
from .models import Paper, Resume
from .sources import get_source
from .state import SeenStore
from .summarize import Summarizer, resume_to_markdown

log = logging.getLogger("ronbun")


def collect_papers(cfg: Config, q: QueryConfig, store: SeenStore, seen_run: set[str]) -> list[Paper]:
    """1クエリ分の論文を各ソースから集めて重複除去・本数制限する。"""
    since = cfg.since_days_for(q)
    collected: list[Paper] = []
    for source_name in q.sources:
        try:
            source = get_source(source_name)
            results = source.search(q.keywords, q.limit, q.match, since)
            log.info("[%s] %s: %d件取得", q.name, source_name, len(results))
        except Exception as exc:  # 1ソースの失敗で全体を止めない
            log.warning("[%s] %s の検索に失敗: %s", q.name, source_name, exc)
            continue

        for paper in results:
            if not paper.source_id or not paper.title:
                continue
            if paper.uid in seen_run or store.is_seen(paper.uid):
                continue
            # DOI重複（別ソースで同一論文）も除外
            if paper.doi and any(p.doi == paper.doi for p in collected):
                continue
            seen_run.add(paper.uid)
            collected.append(paper)

    # 公開日の新しい順、本数制限
    collected.sort(key=lambda p: p.published or "", reverse=True)
    return collected[: q.limit]


def run(cfg: Config, dry_run: bool, use_claude: bool) -> int:
    store = SeenStore(cfg.state_path, cfg.state_retention_days)
    seen_run: set[str] = set()

    # 配信先の準備
    delivery = None
    if not dry_run:
        if not cfg.teams_webhook_url:
            log.error("環境変数 %s が未設定です。Teams配信できません。", cfg.teams_webhook_url_env)
            return 2
        delivery = TeamsWebhookDelivery(cfg.teams_webhook_url, cfg.teams_format)

    # 要約器の準備
    summarizer = None
    if use_claude:
        if not cfg.claude_api_key:
            log.error("環境変数 %s が未設定です。要約できません。", cfg.claude_api_key_env)
            return 2
        summarizer = Summarizer(
            cfg.claude_api_key, cfg.claude_model, cfg.claude_max_tokens, cfg.target_language
        )

    all_resumes: list[Resume] = []
    delivered_query_names: list[str] = []

    for q in cfg.queries:
        papers = collect_papers(cfg, q, store, seen_run)
        if not papers:
            log.info("[%s] 新着なし", q.name)
            continue
        delivered_query_names.append(q.name)

        for paper in papers:
            if summarizer:
                try:
                    resume = summarizer.summarize(paper)
                except Exception as exc:
                    log.warning("要約に失敗（スキップ）: %s / %s", paper.title[:40], exc)
                    continue
            else:
                # Claude未使用時は原文をそのまま詰めたプレースホルダ
                resume = Resume(
                    paper=paper, title_ja=paper.title, one_line="(要約スキップ)",
                    key_points=[], background=paper.abstract, methods="", results="",
                    conclusion="", keywords=[],
                )
            all_resumes.append(resume)
            store.mark(paper.uid)

    if not all_resumes:
        log.info("配信対象の新着論文はありませんでした。")
        store.save()
        return 0

    # 配信 / 保存
    if dry_run:
        _save_markdown(all_resumes)
    else:
        title = f"📚 論文レジュメ配信 ({datetime.now(timezone.utc).astimezone().strftime('%Y-%m-%d')})"
        delivery.send_header(title, len(all_resumes), delivered_query_names)
        for resume in all_resumes:
            try:
                delivery.send_resume(resume)
            except Exception as exc:
                log.warning("配信に失敗（スキップ）: %s / %s", resume.title_ja[:40], exc)

    store.save()
    log.info("完了: %d件を処理しました。", len(all_resumes))
    return 0


def _save_markdown(resumes: list[Resume]) -> None:
    os.makedirs("output", exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = os.path.join("output", f"resumes-{stamp}.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n\n---\n\n".join(resume_to_markdown(r) for r in resumes))
    log.info("dry-run: %d件を %s に保存しました。", len(resumes), path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="論文・トピックス自動レジュメ配信")
    parser.add_argument("--config", default="config.yaml", help="設定ファイルパス")
    parser.add_argument("--dry-run", action="store_true", help="Teamsへ送らず output/ に保存")
    parser.add_argument("--no-claude", action="store_true", help="Claude要約を省略（検索確認用）")
    parser.add_argument("--verbose", "-v", action="store_true", help="詳細ログ")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    cfg = load_config(args.config)
    return run(cfg, dry_run=args.dry_run, use_claude=not args.no_claude)


if __name__ == "__main__":
    sys.exit(main())
