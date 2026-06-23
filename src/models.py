"""データモデル定義。"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Paper:
    """検索ソースから取得した論文・トピック1件。"""

    source: str                       # 取得元 (pubmed / arxiv / ...)
    source_id: str                    # ソース内の一意ID
    title: str
    abstract: str = ""
    authors: list[str] = field(default_factory=list)
    published: Optional[str] = None   # 公開日 (ISO 8601 文字列 / 取得できた範囲)
    journal: Optional[str] = None     # 掲載誌・会議名など
    doi: Optional[str] = None
    url: Optional[str] = None
    language: Optional[str] = None     # 分かれば言語コード (en など)

    @property
    def uid(self) -> str:
        """配信済み判定に使うグローバル一意キー。"""
        return f"{self.source}:{self.source_id}"


@dataclass
class Resume:
    """Claude が生成した日本語レジュメ。"""

    paper: Paper
    title_ja: str
    one_line: str                       # 一言要約
    key_points: list[str]               # 要点
    background: str                     # 背景
    methods: str                        # Material & Method
    results: str                        # 結果
    conclusion: str                     # 結論・意義
    keywords: list[str] = field(default_factory=list)
