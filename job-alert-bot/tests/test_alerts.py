from datetime import datetime, timezone

import alerts
from feeds import Item, parse_feed
from filters import Rule
from notifiers import EmailNotifier, TelegramNotifier, Alert
from store import SeenStore

RSS = b"""<?xml version="1.0"?><rss version="2.0"><channel>
<item><title>Python developer for &lt;b&gt;web scraping&lt;/b&gt;</title><link>https://x/1</link>
<guid>job-1</guid><description>&lt;p&gt;Build a Selenium bot&lt;/p&gt;</description>
<pubDate>Mon, 07 Dec 2026 10:00:00 +0000</pubDate></item>
<item><title>Robotics engineer</title><link>https://x/2</link><description>C++</description></item>
</channel></rss>"""

ATOM = b"""<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom">
<entry><id>t3_abc</id><title>[Hiring] Need Excel automation</title>
<link rel="alternate" href="https://reddit.example/abc"/><updated>2026-12-08T09:00:00Z</updated>
<content type="html">&lt;p&gt;Paying $200&lt;/p&gt;</content></entry></feed>"""


def item(title, summary="", id_="1", when=None):
    return Item(id_, title, f"https://x/{id_}", summary, when, "Test")


def test_parse_rss_and_atom():
    rss = parse_feed(RSS, "rss")
    assert [i.id for i in rss] == ["job-1", "https://x/2"]   # guid, else link
    assert rss[0].title == "Python developer for web scraping"  # HTML stripped
    assert rss[0].summary == "Build a Selenium bot"
    assert rss[0].published == datetime(2026, 12, 7, 10, tzinfo=timezone.utc)
    atom = parse_feed(ATOM, "atom")
    assert atom[0].link == "https://reddit.example/abc" and atom[0].summary == "Paying $200"


def test_rule_whole_words_exclude_require():
    r = Rule("r", include=["bot", "python"], exclude=["unpaid"])
    assert r.matches(item("Telegram bot in Python")) == ["bot", "python"]
    assert r.matches(item("Robotics lead")) == []                 # "bot" inside a word
    assert r.matches(item("Python bot", "unpaid internship")) == []
    assert Rule("r", include=["python"], title_only=True).matches(item("Dev", "python")) == []
    assert Rule("r", include=["python"], require=["remote"]).matches(item("Python, remote")) == ["python"]


def test_match_first_rule_wins_and_newest_first():
    old = item("python job", id_="a", when=datetime(2026, 1, 1, tzinfo=timezone.utc))
    new = item("scraping python", id_="b", when=datetime(2026, 2, 1, tzinfo=timezone.utc))
    out = alerts.match([old, new], [Rule("Scraping", ["scraping"]), Rule("Python", ["python"])])
    assert [(a.item.id, a.rule) for a in out] == [("b", "Scraping"), ("a", "Python")]


def test_store(tmp_path):
    s = SeenStore(str(tmp_path / "s.sqlite"))
    assert s.is_empty()
    s.mark([("a", "x")])
    assert s.filter_new(["a", "b"]) == {"b"}


def test_message_formats_escape_html():
    a = Alert(item("<script> & co", "x"), "Rule", ["python"])
    assert "&lt;script&gt; &amp; co" in TelegramNotifier.format(a)
    msg = EmailNotifier.build([a], "me@x", "you@x")
    assert msg["Subject"] == "1 new matching post"
    assert "&lt;script&gt;" in msg.get_body(("html",)).get_content()


def test_first_run_remembers_backlog_then_alerts_on_new(tmp_path, monkeypatch, capsys):
    feed = [item("python job", id_="1")]
    monkeypatch.setattr(alerts, "fetch", lambda name, url, session: list(feed))
    cfg = {"settings": {"database": str(tmp_path / "s.sqlite")},
           "feeds": [{"name": "f", "url": "u"}], "rules": [{"name": "Py", "include": ["python"]}],
           "notify": {"console": True}}
    assert alerts.run_once(cfg) == 0
    assert "python job" not in capsys.readouterr().out      # backlog not sent
    feed.append(item("new python gig", id_="2"))
    assert alerts.run_once(cfg) == 0
    out = capsys.readouterr().out
    assert "new python gig" in out and "python job" not in out
    assert alerts.run_once(cfg) == 0
    assert "new python gig" not in capsys.readouterr().out  # never sent twice
