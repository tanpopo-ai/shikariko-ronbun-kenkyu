"""設定ファイル(config.yaml)の読み込みと検証。"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Optional

import yaml


@dataclass
class QueryConfig:
    name: str
    keywords: list[str]
    sources: list[str]
    limit: int = 5
    match: str = "all"
    since_days: Optional[int] = None


@dataclass
class Config:
    queries: list[QueryConfig]
    claude_model: str
    claude_max_tokens: int
    claude_api_key_env: str
    target_language: str
    teams_webhook_url_env: str
    teams_format: str
    state_path: str
    state_retention_days: int
    default_since_days: int
    raw: dict[str, Any] = field(default_factory=dict)

    # ---- 環境変数から解決する秘匿値 ----
    @property
    def claude_api_key(self) -> Optional[str]:
        return os.environ.get(self.claude_api_key_env)

    @property
    def teams_webhook_url(self) -> Optional[str]:
        return os.environ.get(self.teams_webhook_url_env)

    def since_days_for(self, q: QueryConfig) -> int:
        return q.since_days if q.since_days is not None else self.default_since_days


_VALID_SOURCES = {"pubmed", "arxiv", "semantic_scholar", "crossref"}


def load_config(path: str) -> Config:
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}

    claude = data.get("claude", {})
    delivery = data.get("delivery", {})
    teams = delivery.get("teams", {})
    state = data.get("state", {})
    schedule = data.get("schedule", {})

    queries: list[QueryConfig] = []
    for i, q in enumerate(data.get("queries", [])):
        name = q.get("name") or f"query-{i + 1}"
        keywords = [k for k in (q.get("keywords") or []) if str(k).strip()]
        if not keywords:
            raise ValueError(f"クエリ '{name}' に keywords がありません。")
        sources = q.get("sources") or []
        invalid = set(sources) - _VALID_SOURCES
        if invalid:
            raise ValueError(
                f"クエリ '{name}' に未知のソース {sorted(invalid)} があります。"
                f" 使用可能: {sorted(_VALID_SOURCES)}"
            )
        if not sources:
            raise ValueError(f"クエリ '{name}' に sources がありません。")
        queries.append(
            QueryConfig(
                name=name,
                keywords=keywords,
                sources=sources,
                limit=int(q.get("limit", 5)),
                match=str(q.get("match", "all")).lower(),
                since_days=q.get("since_days"),
            )
        )

    if not queries:
        raise ValueError("config.yaml に queries が定義されていません。")

    return Config(
        queries=queries,
        claude_model=claude.get("model", "claude-opus-4-8"),
        claude_max_tokens=int(claude.get("max_tokens", 3000)),
        claude_api_key_env=claude.get("api_key_env", "ANTHROPIC_API_KEY"),
        target_language=claude.get("target_language", "日本語"),
        teams_webhook_url_env=teams.get("webhook_url_env", "TEAMS_WEBHOOK_URL"),
        teams_format=str(teams.get("format", "workflows")).lower(),
        state_path=state.get("path", "state/seen.json"),
        state_retention_days=int(state.get("retention_days", 120)),
        default_since_days=int(schedule.get("since_days", 7)),
        raw=data,
    )
