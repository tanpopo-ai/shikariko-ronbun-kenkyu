"""検索ソースの共通基盤。"""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date, datetime, timezone
from typing import Optional

import requests

from ..models import Paper

USER_AGENT = (
    "shikariko-ronbun-kenkyu/1.0 "
    "(https://github.com/tanpopo-ai/shikariko-ronbun-kenkyu; mailto:s-fujikado@tanpopo-dc.com)"
)

_SESSION = requests.Session()
_SESSION.headers.update({"User-Agent": USER_AGENT})


def http_get(url: str, params: Optional[dict] = None, timeout: int = 30) -> requests.Response:
    resp = _SESSION.get(url, params=params, timeout=timeout)
    resp.raise_for_status()
    return resp


def parse_iso_date(value: Optional[str]) -> Optional[date]:
    """YYYY / YYYY-MM / YYYY-MM-DD などをゆるくパースする。"""
    if not value:
        return None
    value = value.strip()[:10]
    for fmt in ("%Y-%m-%d", "%Y-%m", "%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    return None


def within_since(published: Optional[str], since_days: int) -> bool:
    """公開日が直近 since_days 以内か。日付不明なら通す（取りこぼし防止）。"""
    d = parse_iso_date(published)
    if d is None:
        return True
    today = datetime.now(timezone.utc).date()
    return (today - d).days <= since_days


class PaperSource(ABC):
    name: str = "base"

    @abstractmethod
    def search(self, keywords: list[str], limit: int, match: str, since_days: int) -> list[Paper]:
        """キーワードに合致する新着論文を返す。"""
        raise NotImplementedError

    @staticmethod
    def _join(keywords: list[str], match: str, op_all: str = " AND ", op_any: str = " OR ") -> str:
        sep = op_any if match == "any" else op_all
        return sep.join(f'"{k}"' if " " in k else k for k in keywords)
