"""Semantic Scholar Academic Graph API 検索ソース。"""
from __future__ import annotations

import os

from ..models import Paper
from .base import PaperSource, http_get, within_since

API = "https://api.semanticscholar.org/graph/v1/paper/search"
_FIELDS = "title,abstract,authors,year,publicationDate,journal,externalIds,url"


class SemanticScholarSource(PaperSource):
    name = "semantic_scholar"

    def search(self, keywords: list[str], limit: int, match: str, since_days: int) -> list[Paper]:
        # 単一クエリ文字列。AND相当はスペース連結（全語含む方向に作用）、anyは + で関連度寄せ。
        sep = " " if match != "any" else " "
        query = sep.join(keywords)
        params = {
            "query": query,
            "limit": str(max(limit * 3, limit)),
            "fields": _FIELDS,
            "sort": "publicationDate:desc",
        }
        headers = {}
        if os.environ.get("SEMANTIC_SCHOLAR_API_KEY"):
            headers["x-api-key"] = os.environ["SEMANTIC_SCHOLAR_API_KEY"]

        resp = http_get(API, params=params)
        data = resp.json().get("data", []) or []

        papers: list[Paper] = []
        for item in data:
            published = item.get("publicationDate") or (
                str(item["year"]) if item.get("year") else None
            )
            if not within_since(published, since_days):
                continue

            ext = item.get("externalIds") or {}
            journal = (item.get("journal") or {}).get("name")
            authors = [a.get("name", "") for a in (item.get("authors") or [])]

            papers.append(
                Paper(
                    source=self.name,
                    source_id=item.get("paperId", ""),
                    title=(item.get("title") or "").strip(),
                    abstract=(item.get("abstract") or "").strip(),
                    authors=[a for a in authors if a],
                    published=published,
                    journal=journal,
                    doi=ext.get("DOI"),
                    url=item.get("url"),
                    language=None,
                )
            )
            if len(papers) >= limit:
                break
        return papers
