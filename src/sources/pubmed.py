"""PubMed (NCBI E-utilities) 検索ソース。"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from typing import Optional

from ..models import Paper
from .base import PaperSource, http_get

ESEARCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
EFETCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"


class PubMedSource(PaperSource):
    name = "pubmed"

    def search(self, keywords: list[str], limit: int, match: str, since_days: int) -> list[Paper]:
        term = self._join(keywords, match)
        params = {
            "db": "pubmed",
            "term": term,
            "retmax": str(limit),
            "retmode": "json",
            "sort": "date",
            "datetype": "pdat",
            "reldate": str(since_days),
        }
        # PubMed E-utilities はキーを env から読めるが任意。あれば利用。
        import os

        if os.environ.get("NCBI_API_KEY"):
            params["api_key"] = os.environ["NCBI_API_KEY"]

        resp = http_get(ESEARCH, params=params)
        ids = resp.json().get("esearchresult", {}).get("idlist", [])
        if not ids:
            return []
        return self._fetch_details(ids, params.get("api_key"))

    def _fetch_details(self, ids: list[str], api_key: Optional[str]) -> list[Paper]:
        params = {"db": "pubmed", "id": ",".join(ids), "retmode": "xml"}
        if api_key:
            params["api_key"] = api_key
        resp = http_get(EFETCH, params=params)
        root = ET.fromstring(resp.content)

        papers: list[Paper] = []
        for art in root.findall(".//PubmedArticle"):
            pmid = art.findtext(".//PMID") or ""
            title = "".join(art.find(".//ArticleTitle").itertext()) if art.find(".//ArticleTitle") is not None else ""

            # 抄録（ラベル付きの場合は結合）
            abstract_parts = []
            for ab in art.findall(".//Abstract/AbstractText"):
                label = ab.get("Label")
                text = "".join(ab.itertext())
                abstract_parts.append(f"{label}: {text}" if label else text)
            abstract = "\n".join(p for p in abstract_parts if p)

            authors = []
            for a in art.findall(".//AuthorList/Author"):
                last = a.findtext("LastName")
                fore = a.findtext("ForeName")
                if last:
                    authors.append(" ".join(x for x in [fore, last] if x))

            journal = art.findtext(".//Journal/Title")
            published = self._extract_date(art)
            doi = None
            for idnode in art.findall(".//ArticleIdList/ArticleId"):
                if idnode.get("IdType") == "doi":
                    doi = idnode.text
            language = art.findtext(".//Language")

            papers.append(
                Paper(
                    source=self.name,
                    source_id=pmid,
                    title=title.strip(),
                    abstract=abstract.strip(),
                    authors=authors,
                    published=published,
                    journal=journal,
                    doi=doi,
                    url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid else None,
                    language=(language.lower() if language else None),
                )
            )
        return papers

    @staticmethod
    def _extract_date(art: ET.Element) -> Optional[str]:
        node = art.find(".//Article/Journal/JournalIssue/PubDate")
        if node is None:
            node = art.find(".//PubDate")
        if node is None:
            return None
        year = node.findtext("Year")
        if not year:
            medline = node.findtext("MedlineDate")  # 例 "2024 Jan-Feb"
            return medline.split()[0] if medline else None
        month = node.findtext("Month") or "01"
        day = node.findtext("Day") or "01"
        months = {
            "jan": "01", "feb": "02", "mar": "03", "apr": "04", "may": "05", "jun": "06",
            "jul": "07", "aug": "08", "sep": "09", "oct": "10", "nov": "11", "dec": "12",
        }
        month = months.get(month.lower()[:3], month.zfill(2) if month.isdigit() else "01")
        return f"{year}-{month}-{str(day).zfill(2)}"
