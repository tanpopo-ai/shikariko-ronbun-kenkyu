"""arXiv API 検索ソース。"""
from __future__ import annotations

import xml.etree.ElementTree as ET

from ..models import Paper
from .base import PaperSource, http_get, within_since

API = "http://export.arxiv.org/api/query"
_ATOM = "{http://www.w3.org/2005/Atom}"


class ArxivSource(PaperSource):
    name = "arxiv"

    def search(self, keywords: list[str], limit: int, match: str, since_days: int) -> list[Paper]:
        op = " OR " if match == "any" else " AND "
        query = op.join(f'all:"{k}"' if " " in k else f"all:{k}" for k in keywords)
        params = {
            "search_query": query,
            "start": "0",
            # 日付フィルタはAPIに無いので多めに取得してクライアント側で絞る
            "max_results": str(max(limit * 4, limit)),
            "sortBy": "submittedDate",
            "sortOrder": "descending",
        }
        resp = http_get(API, params=params)
        root = ET.fromstring(resp.content)

        papers: list[Paper] = []
        for entry in root.findall(f"{_ATOM}entry"):
            published_raw = entry.findtext(f"{_ATOM}published") or ""
            published = published_raw[:10] or None
            if not within_since(published, since_days):
                continue

            arxiv_id = (entry.findtext(f"{_ATOM}id") or "").rsplit("/", 1)[-1]
            title = (entry.findtext(f"{_ATOM}title") or "").strip().replace("\n", " ")
            abstract = (entry.findtext(f"{_ATOM}summary") or "").strip().replace("\n", " ")
            authors = [
                (a.findtext(f"{_ATOM}name") or "").strip()
                for a in entry.findall(f"{_ATOM}author")
            ]
            doi = entry.findtext("{http://arxiv.org/schemas/atom}doi")

            papers.append(
                Paper(
                    source=self.name,
                    source_id=arxiv_id,
                    title=title,
                    abstract=abstract,
                    authors=[a for a in authors if a],
                    published=published,
                    journal="arXiv preprint",
                    doi=doi,
                    url=f"https://arxiv.org/abs/{arxiv_id}" if arxiv_id else None,
                    language="en",
                )
            )
            if len(papers) >= limit:
                break
        return papers
