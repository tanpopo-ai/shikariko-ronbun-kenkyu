"""Claude API による翻訳＋日本語レジュメ生成。"""
from __future__ import annotations

import json
import re
from typing import Any

import anthropic

from .models import Paper, Resume

_SYSTEM = """あなたは医学・科学論文を専門に扱う優秀なリサーチアナリストです。
与えられた論文情報（タイトル・抄録など。多くは英語等の外国語）を読み、
研究者向けの日本語レジュメを作成してください。

厳守事項:
- 出力はすべて自然な{lang}にする（原文が外国語でも{lang}に翻訳して記述する）。
- 抄録に書かれていない事実を創作しない。情報が無い項目は「抄録に記載なし」と書く。
- 専門用語は適切な訳語を用い、必要に応じて初出時に英語を併記する。
- 出力は指定されたJSONスキーマに厳密に従い、JSON以外の文字を一切含めない。"""

_USER_TEMPLATE = """以下の論文について日本語レジュメを作成してください。

# 論文情報
- タイトル: {title}
- 著者: {authors}
- 掲載: {journal}
- 公開日: {published}
- DOI: {doi}
- 原文言語: {language}

# 抄録（原文）
{abstract}

# 出力JSONスキーマ
{{
  "title_ja": "日本語タイトル",
  "one_line": "一言でいうと何の研究か（80字以内）",
  "key_points": ["要点1", "要点2", "要点3"],
  "background": "研究の背景・目的",
  "methods": "Material & Method（対象・素材・手法・解析方法など）",
  "results": "主な結果",
  "conclusion": "結論・臨床的/学術的意義",
  "keywords": ["キーワード1", "キーワード2"]
}}

JSONのみを出力してください。"""


class Summarizer:
    def __init__(self, api_key: str, model: str, max_tokens: int, target_language: str = "日本語") -> None:
        self.client = anthropic.Anthropic(api_key=api_key)
        self.model = model
        self.max_tokens = max_tokens
        self.target_language = target_language

    def summarize(self, paper: Paper) -> Resume:
        if not paper.abstract:
            abstract = "（抄録が取得できませんでした。タイトルから推測せず、記載なしとしてください。）"
        else:
            abstract = paper.abstract

        user = _USER_TEMPLATE.format(
            title=paper.title or "（不明）",
            authors=", ".join(paper.authors) or "（不明）",
            journal=paper.journal or "（不明）",
            published=paper.published or "（不明）",
            doi=paper.doi or "（なし）",
            language=paper.language or "（不明）",
            abstract=abstract,
        )

        msg = self.client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            system=_SYSTEM.format(lang=self.target_language),
            messages=[{"role": "user", "content": user}],
        )
        text = "".join(block.text for block in msg.content if block.type == "text")
        data = self._parse_json(text)

        return Resume(
            paper=paper,
            title_ja=str(data.get("title_ja") or paper.title),
            one_line=str(data.get("one_line") or ""),
            key_points=_as_list(data.get("key_points")),
            background=str(data.get("background") or ""),
            methods=str(data.get("methods") or ""),
            results=str(data.get("results") or ""),
            conclusion=str(data.get("conclusion") or ""),
            keywords=_as_list(data.get("keywords")),
        )

    @staticmethod
    def _parse_json(text: str) -> dict[str, Any]:
        text = text.strip()
        # ```json ... ``` フェンスを除去
        fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
        if fence:
            text = fence.group(1)
        else:
            brace = re.search(r"\{.*\}", text, re.DOTALL)
            if brace:
                text = brace.group(0)
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {}


def _as_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(v) for v in value if str(v).strip()]
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    return []


def resume_to_markdown(resume: Resume) -> str:
    """レジュメを Markdown 文字列に変換（dry-run 保存やデバッグ用）。"""
    p = resume.paper
    lines = [
        f"# {resume.title_ja}",
        "",
        f"> {resume.one_line}" if resume.one_line else "",
        "",
        f"- **原題**: {p.title}",
        f"- **著者**: {', '.join(p.authors) if p.authors else '不明'}",
        f"- **掲載**: {p.journal or '不明'}（{p.published or '日付不明'}）",
        f"- **ソース**: {p.source}" + (f" / DOI: {p.doi}" if p.doi else ""),
        f"- **URL**: {p.url or 'なし'}",
        "",
        "## 要点",
    ]
    lines += [f"- {kp}" for kp in resume.key_points] or ["- （なし）"]
    lines += [
        "",
        "## 背景",
        resume.background or "（記載なし）",
        "",
        "## Material & Method",
        resume.methods or "（記載なし）",
        "",
        "## 結果",
        resume.results or "（記載なし）",
        "",
        "## 結論・意義",
        resume.conclusion or "（記載なし）",
        "",
    ]
    if resume.keywords:
        lines += [f"**キーワード**: {', '.join(resume.keywords)}", ""]
    return "\n".join(line for line in lines if line is not None)
