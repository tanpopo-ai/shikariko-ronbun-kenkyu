"""CrossRef REST API 検索ソース。"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from ..models import Paper
from .base import PaperSource, http_get

API = "https://api.crossref.org/works"


class CrossRefSource(PaperSource):
    name = "crossref"

    def search(self, keywords: list[str], limit: int, match: str, since_days: int) -> list[Paper]:
        query = " ".join(keywords)
        from_date = (datetime.now(timezone.utc) - timedelta(days=since_days)).strftime("%Y-%m-%d")
        params = {
            "query": query,
            "rows": str(limit),
            "sort": "published",
            "order": "desc",
            "filter": f"from-pub-date:{from_date}",
            "select": "DOI,title,abstract,author,container-title,published,URL,language",
            # 礼儀として連絡先を付与（CrossRef推奨）
            "mailto": "s-fujikado@tanpopo-dc.com",
        }
        resp = http_get(API, params=params)
        items = resp.json().get("message", {}).get("items", []) or []

        papers: list[Paper] = []
        for item in items:
            title_list = item.get("title") or []
            title = title_list[0] if title_list else ""
            authors = []
            for a in item.get("author", []) or []:
                name = " ".join(x for x in [a.get("given"), a.get("family")] if x)
                if name:
                    authors.append(name)
            container = item.get("container-title") or []
            journal = container[0] if container else None

            papers.append(
                Paper(
                    source=self.name,
                    source_id=item.get("DOI", ""),
                    title=self._strip_jats(title),
                    abstract=self._strip_jats(item.get("abstract", "")),
                    authors=authors,
                    published=self._published(item),
                    journal=journal,
                    doi=item.get("DOI"),
                    url=item.get("URL"),
                    language=item.get("language"),
                )
            )
            if len(papers) >= limit:
                break
        return papers

    @staticmethod
    def _published(item: dict) -> str | None:
        parts = (item.get("published") or {}).get("date-parts") or [[]]
        p = parts[0]
        if not p:
            return None
        y = p[0]
        m = p[1] if len(p) > 1 else 1
        d = p[2] if len(p) > 2 else 1
        return f"{y:04d}-{m:02d}-{d:02d}"

    @staticmethod
    def _strip_jats(text: str) -> str:
        """CrossRef の abstract に含まれる JATS タグを軽く除去。"""
        import re

        if not text:
            return ""
        text = re.sub(r"<[^>]+>", " ", text)
        return re.sub(r"\s+", " ", text).strip()
