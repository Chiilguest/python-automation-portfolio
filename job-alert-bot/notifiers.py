"""Where alerts go: console, Telegram and email. Secrets come from environment variables."""

from __future__ import annotations

import html
import logging
import os
import smtplib
import time
from dataclasses import dataclass
from email.message import EmailMessage

import requests

from feeds import Item

log = logging.getLogger(__name__)


@dataclass
class Alert:
    item: Item
    rule: str
    keywords: list[str]


class NotifyError(RuntimeError):
    pass


def _need(*names: str) -> dict[str, str]:
    missing = [n for n in names if not os.environ.get(n)]
    if missing:
        raise NotifyError(f"Missing environment variables: {', '.join(missing)} (see .env.example)")
    return {n: os.environ[n] for n in names}


class ConsoleNotifier:
    def send(self, alerts: list[Alert]) -> None:
        for a in alerts:
            print(f"\n[{a.rule}] {a.item.title}\n  {a.item.source} | keywords: {', '.join(a.keywords)}"
                  f"\n  {a.item.link}")


class TelegramNotifier:
    """One message per alert through the Telegram Bot API."""

    def __init__(self, session: requests.Session):
        env = _need("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID")
        self.url = f"https://api.telegram.org/bot{env['TELEGRAM_BOT_TOKEN']}/sendMessage"
        self.chat_id = env["TELEGRAM_CHAT_ID"]
        self.session = session

    @staticmethod
    def format(a: Alert) -> str:
        e = html.escape
        summary = e(a.item.summary[:300])
        return (f"<b>{e(a.item.title)}</b>\n<i>{e(a.item.source)} · {e(a.rule)}</i>\n\n{summary}\n\n"
                f"Keywords: {e(', '.join(a.keywords))}\n<a href=\"{e(a.item.link, quote=True)}\">Open post</a>")

    def send(self, alerts: list[Alert]) -> None:
        for a in alerts:
            payload = {"chat_id": self.chat_id, "text": self.format(a),
                       "parse_mode": "HTML", "disable_web_page_preview": "true"}
            resp = self.session.post(self.url, data=payload, timeout=20)
            if resp.status_code == 429:  # rate limited: wait as told, then retry once
                time.sleep(int(resp.json().get("parameters", {}).get("retry_after", 5)))
                resp = self.session.post(self.url, data=payload, timeout=20)
            if not resp.ok:
                raise NotifyError(f"Telegram error {resp.status_code}: {resp.text[:200]}")
            time.sleep(0.5)


class EmailNotifier:
    """One digest email per run, HTML with a plain-text fallback."""

    def __init__(self):
        self.env = _need("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "EMAIL_TO")
        self.port = int(os.environ.get("SMTP_PORT", "587"))

    @staticmethod
    def build(alerts: list[Alert], sender: str, to: str) -> EmailMessage:
        msg = EmailMessage()
        msg["Subject"] = f"{len(alerts)} new matching post{'s' if len(alerts) != 1 else ''}"
        msg["From"], msg["To"] = sender, to
        msg.set_content("\n\n".join(
            f"{a.item.title}\n{a.item.source} · {a.rule} · {', '.join(a.keywords)}\n{a.item.link}"
            for a in alerts))
        e = html.escape
        rows = "".join(
            f"<tr><td style='padding:8px;border-bottom:1px solid #eee'>"
            f"<a href='{e(a.item.link, quote=True)}' style='font-weight:bold'>{e(a.item.title)}</a><br>"
            f"<span style='color:#666'>{e(a.item.summary[:250])}</span></td>"
            f"<td style='padding:8px;border-bottom:1px solid #eee;white-space:nowrap'>{e(a.item.source)}</td>"
            f"<td style='padding:8px;border-bottom:1px solid #eee'>{e(', '.join(a.keywords))}</td></tr>"
            for a in alerts)
        msg.add_alternative(
            "<table style='border-collapse:collapse;font-family:sans-serif;font-size:14px'>"
            "<tr style='background:#1f4e79;color:#fff'><th style='padding:8px;text-align:left'>Post</th>"
            f"<th style='padding:8px'>Source</th><th style='padding:8px'>Keywords</th></tr>{rows}</table>",
            subtype="html")
        return msg

    def send(self, alerts: list[Alert]) -> None:
        msg = self.build(alerts, self.env["SMTP_USER"], self.env["EMAIL_TO"])
        try:
            if self.port == 465:
                with smtplib.SMTP_SSL(self.env["SMTP_HOST"], self.port, timeout=30) as s:
                    s.login(self.env["SMTP_USER"], self.env["SMTP_PASSWORD"])
                    s.send_message(msg)
            else:
                with smtplib.SMTP(self.env["SMTP_HOST"], self.port, timeout=30) as s:
                    s.starttls()
                    s.login(self.env["SMTP_USER"], self.env["SMTP_PASSWORD"])
                    s.send_message(msg)
        except (smtplib.SMTPException, OSError) as exc:
            raise NotifyError(f"Email failed: {exc}") from exc
