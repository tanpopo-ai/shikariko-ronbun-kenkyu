"""論文検索ソース群。"""
from __future__ import annotations

from .arxiv import ArxivSource
from .base import PaperSource
from .crossref import CrossRefSource
from .pubmed import PubMedSource
from .semantic_scholar import SemanticScholarSource

_REGISTRY: dict[str, type[PaperSource]] = {
    "pubmed": PubMedSource,
    "arxiv": ArxivSource,
    "semantic_scholar": SemanticScholarSource,
    "crossref": CrossRefSource,
}


def get_source(name: str) -> PaperSource:
    try:
        return _REGISTRY[name]()
    except KeyError as exc:
        raise ValueError(f"未知の検索ソース: {name}") from exc


__all__ = ["PaperSource", "get_source"]
