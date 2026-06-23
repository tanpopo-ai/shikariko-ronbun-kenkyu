"""配信済み論文の重複防止用ステート管理。

配信済みの論文 uid とその記録日時を JSON で保持する。
GitHub Actions では実行後にこのファイルをリポジトリへコミットして永続化する
（digest.yml 参照）。ファイルが無くても安全に動作する。
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone


class SeenStore:
    def __init__(self, path: str, retention_days: int = 120) -> None:
        self.path = path
        self.retention_days = retention_days
        self._seen: dict[str, str] = {}
        self._load()

    def _load(self) -> None:
        if not os.path.exists(self.path):
            return
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                self._seen = {str(k): str(v) for k, v in data.get("seen", {}).items()}
        except (json.JSONDecodeError, OSError):
            # 壊れていても処理は継続（重複配信のリスクのみ）
            self._seen = {}

    def is_seen(self, uid: str) -> bool:
        return uid in self._seen

    def mark(self, uid: str) -> None:
        self._seen[uid] = datetime.now(timezone.utc).isoformat()

    def _prune(self) -> None:
        cutoff = datetime.now(timezone.utc) - timedelta(days=self.retention_days)
        kept: dict[str, str] = {}
        for uid, ts in self._seen.items():
            try:
                when = datetime.fromisoformat(ts)
            except ValueError:
                continue
            if when >= cutoff:
                kept[uid] = ts
        self._seen = kept

    def save(self) -> None:
        self._prune()
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(
                {"updated_at": datetime.now(timezone.utc).isoformat(), "seen": self._seen},
                f,
                ensure_ascii=False,
                indent=2,
            )
