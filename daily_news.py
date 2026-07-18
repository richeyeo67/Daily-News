#!/usr/bin/env python3
"""
Daily Tech / Science / AI News Report
-------------------------------------
Fetches RSS feeds across AI, robotics, physics, biology, chemistry, medicine,
aerospace, psychology, sociology and information engineering; scores items by
importance; writes a Markdown report into reports/ ; emails an HTML version.

Runs inside GitHub Actions (see .github/workflows/daily-report.yml).
Timezone: report is stamped in Asia/Singapore (GMT+8).
"""

import os
import re
import smtplib
import hashlib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from datetime import datetime, timedelta, timezone
from html import escape

import feedparser

# ----------------------------------------------------------------------------
# Configuration
# ----------------------------------------------------------------------------

SGT = timezone(timedelta(hours=8))
TODAY = datetime.now(SGT)
LOOKBACK_HOURS = 26          # capture a full news day with margin
N_ITEMS = 20                 # items in the report
RECIPIENT = os.environ.get("MAIL_TO", "richeyeo@gmail.com")

# (feed_url, default_category, source_name, source_weight)
# source_weight: editorial quality / signal prior, 1.0 = baseline
FEEDS = [
    # --- AI ---
    ("https://www.technologyreview.com/topic/artificial-intelligence/feed", "AI", "MIT Technology Review", 1.6),
    ("http://export.arxiv.org/rss/cs.AI",                                   "AI", "arXiv cs.AI", 1.2),
    ("http://export.arxiv.org/rss/cs.LG",                                   "AI", "arXiv cs.LG", 1.2),
    ("https://venturebeat.com/category/ai/feed/",                           "AI", "VentureBeat", 1.1),
    ("https://spectrum.ieee.org/feeds/topic/artificial-intelligence.rss",   "AI", "IEEE Spectrum", 1.5),
    # --- Robotics ---
    ("https://spectrum.ieee.org/feeds/topic/robotics.rss",                  "Robotics", "IEEE Spectrum", 1.5),
    ("http://export.arxiv.org/rss/cs.RO",                                   "Robotics", "arXiv cs.RO", 1.2),
    # --- Basic science / multi-disciplinary ---
    ("https://www.nature.com/nature.rss",                                   "Basic Science", "Nature", 1.9),
    ("https://www.science.org/rss/news_current.xml",                        "Basic Science", "Science", 1.9),
    ("https://www.quantamagazine.org/feed/",                                "Basic Science", "Quanta Magazine", 1.7),
    ("https://phys.org/rss-feed/breaking/",                                 "Basic Science", "Phys.org", 1.0),
    # --- Physics ---
    ("https://phys.org/rss-feed/physics-news/",                             "Physics", "Phys.org", 1.0),
    ("https://physicsworld.com/feed/",                                      "Physics", "Physics World", 1.4),
    # --- Biology ---
    ("https://phys.org/rss-feed/biology-news/",                             "Biology", "Phys.org", 1.0),
    ("https://www.sciencedaily.com/rss/plants_animals.xml",                 "Biology", "ScienceDaily", 1.0),
    # --- Chemistry ---
    ("https://phys.org/rss-feed/chemistry-news/",                           "Chemistry", "Phys.org", 1.0),
    ("https://www.chemistryworld.com/rss/news",                             "Chemistry", "Chemistry World", 1.3),
    # --- Medicine ---
    ("https://www.statnews.com/feed/",                                      "Medicine", "STAT News", 1.5),
    ("https://www.sciencedaily.com/rss/health_medicine.xml",                "Medicine", "ScienceDaily", 1.0),
    # --- Aerospace ---
    ("https://www.nasa.gov/news-release/feed/",                             "Aerospace", "NASA", 1.6),
    ("https://spacenews.com/feed/",                                         "Aerospace", "SpaceNews", 1.4),
    ("https://arstechnica.com/space/feed/",                                 "Aerospace", "Ars Technica", 1.3),
    # --- Psychology / Sociology ---
    ("https://www.sciencedaily.com/rss/mind_brain.xml",                     "Psychology", "ScienceDaily", 1.0),
    ("https://www.psypost.org/feed/",                                       "Psychology", "PsyPost", 1.0),
    ("https://phys.org/rss-feed/social-sciences-news/",                     "Sociology", "Phys.org", 1.0),
    # --- Information engineering / computing ---
    ("https://spectrum.ieee.org/feeds/topic/computing.rss",                 "Information Engineering", "IEEE Spectrum", 1.5),
    ("https://arstechnica.com/information-technology/feed/",                "Information Engineering", "Ars Technica", 1.3),
    # --- Markets & Macro (quant-relevant: rates, gold, FX, vol) ---
    ("https://www.federalreserve.gov/feeds/press_all.xml",                  "Markets & Macro", "Federal Reserve", 1.8),
    ("https://www.ecb.europa.eu/rss/press.html",                            "Markets & Macro", "ECB", 1.6),
    ("https://www.bis.org/list/press_releases/rss.xml",                     "Markets & Macro", "BIS", 1.5),
    ("https://feeds.a.dj.com/rss/RSSMarketsMain.xml",                       "Markets & Macro", "WSJ Markets", 1.4),
    ("https://www.kitco.com/rss/KitcoNews.xml",                             "Markets & Macro", "Kitco (Gold/Metals)", 1.1),
]

# Keyword → (weight bonus). Signals of high-impact news.
IMPORTANCE_KEYWORDS = {
    r"\bbreakthrough\b": 2.0, r"\bfirst[- ]ever\b": 2.0, r"\bnobel\b": 3.0,
    r"\brecord\b": 1.0, r"\bmilestone\b": 1.2,
    r"\bopenai\b|\banthropic\b|\bdeepmind\b|\bgoogle\b|\bmeta\b|\bnvidia\b": 1.2,
    r"\bgpt|claude|gemini|llama\b": 1.2,
    r"\bfda approv": 2.0, r"\bclinical trial\b": 1.2, r"\bphase 3\b": 1.5,
    r"\bcrispr\b|\bgene therapy\b": 1.5,
    r"\bquantum\b": 1.2, r"\bfusion\b": 1.5, r"\bsuperconduct": 1.8,
    r"\blaunch(es|ed)?\b": 0.8, r"\bspacex\b|\bnasa\b|\bartemis\b|\bstarship\b": 1.0,
    r"\bhumanoid\b": 1.2, r"\bautonomous\b": 0.8,
    r"\bregulat|policy|law\b": 0.8, r"\bfunding|billion|acquisition\b": 0.9,
    r"\bcancer\b|\balzheimer|vaccine\b": 1.3,
    r"\bagi\b|\bfrontier model\b|\bstate[- ]of[- ]the[- ]art\b": 1.3,
    r"\bdiscover(y|ed|s)\b": 1.0, r"\bpublished in (nature|science|cell)\b": 1.5,
    # --- quant / macro signals (tuned to Richard's desk) ---
    r"\bfed\b|\bfomc\b|\brate (cut|hike|decision)\b|\bpowell\b": 2.0,
    r"\becb\b|\bboj\b|\bcentral bank\b": 1.4,
    r"\bcpi\b|\binflation\b|\bpce\b|\bjobs report\b|\bpayrolls?\b": 1.6,
    r"\bgold\b|\bxau\b|\bbullion\b|\bprecious metal": 1.8,
    r"\bdollar\b|\bforex\b|\bfx\b|\bcurrency\b|\byen\b|\beuro\b": 1.0,
    r"\bvolatility\b|\bvix\b|\bmarket (selloff|rout|crash|rally)\b": 1.3,
    r"\bmicrostructure\b|\border flow\b|\bliquidity\b|\bmarket maker\b": 1.5,
    r"\btreasur(y|ies)\b|\byield curve\b|\bbond market\b": 1.2,
    r"\bregime\b|\bquant(itative)?\b|\bsystematic\b": 1.0,
}

CATEGORY_ORDER = ["AI", "Robotics", "Basic Science", "Physics", "Biology",
                  "Chemistry", "Medicine", "Aerospace", "Psychology",
                  "Sociology", "Information Engineering", "Markets & Macro"]

# Per-category caps in the final report. Markets is kept tight so the digest
# stays a science/tech brief with a macro sidebar, not a finance feed.
CATEGORY_CAPS = {"Markets & Macro": 3}
DEFAULT_CAP = 6

# ----------------------------------------------------------------------------
# Collection
# ----------------------------------------------------------------------------

def clean(text: str, limit: int = 400) -> str:
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit].rsplit(" ", 1)[0] + ("…" if len(text) > limit else "")


def entry_time(e):
    for k in ("published_parsed", "updated_parsed"):
        t = getattr(e, k, None) or e.get(k)
        if t:
            return datetime(*t[:6], tzinfo=timezone.utc)
    return None


def score(title, summary, src_weight, age_hours):
    """Return (final_score, detail_dict). detail lists the signals that fired."""
    text = f"{title} {summary}".lower()
    base = src_weight
    signals = []
    for pat, w in IMPORTANCE_KEYWORDS.items():
        m = re.search(pat, text)
        if m:
            base += w
            signals.append((m.group(0).strip(), w))
    freshness = 0.5 ** (age_hours / 18.0)
    final = base * freshness
    # keep the 3 strongest signals for the "why" tag
    signals.sort(key=lambda x: x[1], reverse=True)
    detail = {
        "final": round(final, 2),
        "fresh": round(freshness, 2),
        "signals": signals[:3],
    }
    return final, detail


def why_tag(detail):
    """Compact human-readable explanation of the ranking."""
    if detail["signals"]:
        sig = ", ".join(f"{kw} +{w:g}" for kw, w in detail["signals"])
    else:
        sig = "source prior only"
    return f"score {detail['final']} · {sig} · freshness ×{detail['fresh']}"


def collect():
    cutoff = datetime.now(timezone.utc) - timedelta(hours=LOOKBACK_HOURS)
    items, seen = [], set()
    for url, cat, source, w in FEEDS:
        try:
            feed = feedparser.parse(url)
        except Exception as exc:
            print(f"[warn] {source}: {exc}")
            continue
        for e in feed.entries[:30]:
            ts = entry_time(e)
            if ts and ts < cutoff:
                continue
            title = clean(getattr(e, "title", ""), 200)
            if not title:
                continue
            # dedupe on normalized title
            key = hashlib.md5(re.sub(r"\W+", "", title.lower()).encode()).hexdigest()
            if key in seen:
                continue
            seen.add(key)
            summary = clean(getattr(e, "summary", "") or getattr(e, "description", ""))
            age = ((datetime.now(timezone.utc) - ts).total_seconds() / 3600) if ts else 12
            sc, detail = score(title, summary, w, age)
            items.append({
                "category": cat, "title": title, "summary": summary,
                "source": source, "link": getattr(e, "link", ""),
                "score": sc, "why": why_tag(detail),
            })
    items.sort(key=lambda x: x["score"], reverse=True)

    # cap each category so the report stays diverse (Markets kept tight)
    picked, per_cat = [], {}
    for it in items:
        cap = CATEGORY_CAPS.get(it["category"], DEFAULT_CAP)
        if per_cat.get(it["category"], 0) >= cap:
            continue
        picked.append(it)
        per_cat[it["category"]] = per_cat.get(it["category"], 0) + 1
        if len(picked) == N_ITEMS:
            break
    return picked

# ----------------------------------------------------------------------------
# Rendering
# ----------------------------------------------------------------------------

def render_markdown(items):
    d = TODAY.strftime("%A, %d %B %Y")
    lines = [f"# Daily Tech · Science · AI Report — {d}",
             "", f"_{len(items)} items, ranked by importance. Generated "
             f"{TODAY.strftime('%H:%M')} SGT._", ""]
    for i, it in enumerate(items, 1):
        lines += [
            f"### {i}. [{it['category']}] {it['title']}",
            "",
            f"{it['summary']}",
            "",
            f"**Source:** {it['source']} · [Original article]({it['link']})",
            "",
            f"`↳ {it['why']}`",
            "",
        ]
    return "\n".join(lines)


def render_html(items):
    d = TODAY.strftime("%A, %d %B %Y")
    rows = []
    for i, it in enumerate(items, 1):
        rows.append(f"""
        <div style="margin-bottom:18px;padding-bottom:14px;border-bottom:1px solid #e0e0e0;">
          <div style="font-size:15px;font-weight:bold;">
            {i}. <span style="color:#0b6e4f;">[{escape(it['category'])}]</span>
            <a href="{escape(it['link'])}" style="color:#1a1a2e;text-decoration:none;">{escape(it['title'])}</a>
          </div>
          <div style="font-size:13px;color:#444;margin-top:4px;">{escape(it['summary'])}</div>
          <div style="font-size:12px;color:#888;margin-top:4px;">
            Source: {escape(it['source'])} ·
            <a href="{escape(it['link'])}">Read original</a>
          </div>
          <div style="font-size:11px;color:#b0b0b0;margin-top:3px;font-family:monospace;">↳ {escape(it['why'])}</div>
        </div>""")
    return (f"<html><body style='font-family:Segoe UI,Arial,sans-serif;max-width:720px;"
            f"margin:auto;padding:16px;'><h2>Daily Tech · Science · AI Report — {d}</h2>"
            f"<p style='color:#666;font-size:13px;'>{len(items)} items, ranked by "
            f"importance. Generated {TODAY.strftime('%H:%M')} SGT.</p>"
            + "".join(rows) + "</body></html>")

# ----------------------------------------------------------------------------
# Email
# ----------------------------------------------------------------------------

def send_email(html_body, subject):
    user = os.environ["MAIL_USERNAME"]
    pw = os.environ["MAIL_APP_PASSWORD"]
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = user
    msg["To"] = RECIPIENT
    msg.attach(MIMEText(html_body, "html", "utf-8"))
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
        s.login(user, pw)
        s.sendmail(user, [RECIPIENT], msg.as_string())
    print(f"Email sent to {RECIPIENT}")

# ----------------------------------------------------------------------------

def main():
    items = collect()
    if not items:
        print("No items collected — aborting without email.")
        return
    md = render_markdown(items)
    path = f"reports/{TODAY.strftime('%Y-%m-%d')}.md"
    os.makedirs("reports", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(md)
    print(f"Wrote {path} ({len(items)} items)")
    send_email(render_html(items),
               f"Daily Tech/Science/AI Report — {TODAY.strftime('%d %b %Y')}")


if __name__ == "__main__":
    main()
