"""Teams Incoming Webhook への配信。

format:
  - "workflows": 新しい Teams Workflows(Power Automate) 用の Adaptive Card 形式（推奨）
  - "connector": 旧 Office365 コネクタ用の MessageCard 形式（非推奨だが互換用）
"""
from __future__ import annotations

import json

import requests

from ..models import Resume

_TIMEOUT = 30


class TeamsWebhookDelivery:
    def __init__(self, webhook_url: str, fmt: str = "workflows") -> None:
        self.webhook_url = webhook_url
        self.fmt = fmt

    # ---- 公開メソッド ----
    def send_header(self, title: str, count: int, query_names: list[str]) -> None:
        text = (
            f"**{title}**\n\n"
            f"本日のレジュメ: **{count}件**\n\n"
            f"対象クエリ: {', '.join(query_names)}"
        )
        self._post(self._wrap_text(title, text))

    def send_resume(self, resume: Resume) -> None:
        self._post(self._build_card(resume))

    # ---- ペイロード構築 ----
    def _build_card(self, resume: Resume):
        p = resume.paper
        if self.fmt == "connector":
            return self._message_card(resume)

        facts = [
            {"title": "著者", "value": ", ".join(p.authors[:6]) + (" 他" if len(p.authors) > 6 else "") or "不明"},
            {"title": "掲載", "value": f"{p.journal or '不明'}（{p.published or '日付不明'}）"},
            {"title": "ソース", "value": f"{p.source}" + (f" / DOI: {p.doi}" if p.doi else "")},
        ]
        body = [
            {"type": "TextBlock", "text": resume.title_ja, "weight": "Bolder", "size": "Large", "wrap": True},
        ]
        if resume.one_line:
            body.append({"type": "TextBlock", "text": resume.one_line, "isSubtle": True, "wrap": True, "spacing": "Small"})
        body.append({"type": "FactSet", "facts": facts, "spacing": "Medium"})
        body += self._section("要点", "\n".join(f"- {kp}" for kp in resume.key_points) or "（なし）")
        body += self._section("背景", resume.background)
        body += self._section("Material & Method", resume.methods)
        body += self._section("結果", resume.results)
        body += self._section("結論・意義", resume.conclusion)
        if resume.keywords:
            body += self._section("キーワード", ", ".join(resume.keywords))

        actions = []
        if p.url:
            actions.append({"type": "Action.OpenUrl", "title": "原文を開く", "url": p.url})

        card = {
            "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
            "type": "AdaptiveCard",
            "version": "1.4",
            "body": body,
            "actions": actions,
        }
        return {
            "type": "message",
            "attachments": [
                {"contentType": "application/vnd.microsoft.card.adaptive", "content": card}
            ],
        }

    @staticmethod
    def _section(heading: str, text: str) -> list[dict]:
        return [
            {"type": "TextBlock", "text": heading, "weight": "Bolder", "spacing": "Medium", "wrap": True},
            {"type": "TextBlock", "text": text or "（記載なし）", "wrap": True, "spacing": "Small"},
        ]

    def _wrap_text(self, title: str, text: str):
        if self.fmt == "connector":
            return {"@type": "MessageCard", "@context": "http://schema.org/extensions", "summary": title, "text": text}
        card = {
            "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
            "type": "AdaptiveCard",
            "version": "1.4",
            "body": [{"type": "TextBlock", "text": text, "wrap": True}],
        }
        return {
            "type": "message",
            "attachments": [
                {"contentType": "application/vnd.microsoft.card.adaptive", "content": card}
            ],
        }

    def _message_card(self, resume: Resume) -> dict:
        p = resume.paper
        sections = [{
            "activityTitle": resume.title_ja,
            "activitySubtitle": resume.one_line,
            "facts": [
                {"name": "著者", "value": ", ".join(p.authors[:6]) or "不明"},
                {"name": "掲載", "value": f"{p.journal or '不明'}（{p.published or '日付不明'}）"},
                {"name": "ソース", "value": p.source},
            ],
            "markdown": True,
        }]
        text = "\n\n".join([
            "**要点**\n" + ("\n".join(f"- {kp}" for kp in resume.key_points) or "（なし）"),
            f"**背景**\n{resume.background or '（記載なし）'}",
            f"**Material & Method**\n{resume.methods or '（記載なし）'}",
            f"**結果**\n{resume.results or '（記載なし）'}",
            f"**結論・意義**\n{resume.conclusion or '（記載なし）'}",
        ])
        sections.append({"text": text, "markdown": True})
        card = {
            "@type": "MessageCard",
            "@context": "http://schema.org/extensions",
            "summary": resume.title_ja,
            "themeColor": "0076D7",
            "title": resume.title_ja,
            "sections": sections,
        }
        if p.url:
            card["potentialAction"] = [{
                "@type": "OpenUri",
                "name": "原文を開く",
                "targets": [{"os": "default", "uri": p.url}],
            }]
        return card

    def _post(self, payload: dict) -> None:
        resp = requests.post(
            self.webhook_url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            timeout=_TIMEOUT,
        )
        # Workflows は 202、コネクタは 200 を返す
        if resp.status_code not in (200, 202):
            raise RuntimeError(f"Teams 配信に失敗しました: HTTP {resp.status_code} {resp.text[:300]}")
