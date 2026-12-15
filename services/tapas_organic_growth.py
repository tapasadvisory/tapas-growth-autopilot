"""Tapas-only organic discovery workflow. No outbound writes or paid APIs."""
import json
import os
import re
from datetime import datetime, timezone
from services.organic_content_optimizer import optimize, measured_change

def configured_owner(provider):
    key = {"youtube": "TAPAS_YOUTUBE_CHANNEL_ID", "linkedin": "TAPAS_LINKEDIN_MEMBER_ID"}.get(provider)
    if not key or os.getenv("TAPAS_ORGANIC_GROWTH_ENABLED", "").lower() != "true":
        return ""
    return os.getenv(key, "").strip()

def youtube_record(item, owner):
    snippet, status = item.get("snippet") or {}, item.get("status") or {}
    pid = item.get("id", "")
    if not owner or snippet.get("channelId") != owner or status.get("privacyStatus") != "public" or status.get("uploadStatus") != "processed" or not isinstance(pid, str) or not re.fullmatch(r"[A-Za-z0-9_-]{11}", pid):
        return None
    views = (item.get("statistics") or {}).get("viewCount")
    return dict(provider="youtube", post_id=pid, owner=owner, url="https://www.youtube.com/watch?v="+pid, published_at=snippet.get("publishedAt"), title=str(snippet.get("title") or "")[:100], description=str(snippet.get("description") or "")[:5000], views=int(views) if isinstance(views,str) and views.isascii() and views.isdigit() and len(views)<20 else None)

def linkedin_record(item, owner):
    pid = item.get("id") or item.get("urn") or ""
    if not owner or item.get("author") != "urn:li:person:"+owner or item.get("visibility") != "PUBLIC" or item.get("lifecycleState") != "PUBLISHED" or item.get("adContext") or not isinstance(pid,str) or not re.fullmatch(r"urn:li:(share|ugcPost):[0-9]+",pid):
        return None
    text = str(item.get("commentary") or "")[:3000]
    timestamp = item.get("publishedAt") or item.get("createdAt")
    try:
        published_at = datetime.fromtimestamp(timestamp / 1000, timezone.utc).isoformat() if type(timestamp) is int else None
    except (ValueError, OverflowError, OSError):
        published_at = None
    return dict(provider="linkedin", published_at=published_at, post_id=pid, owner=owner, url="https://www.linkedin.com/feed/update/"+pid+"/", title=text.split("\n")[0][:120], description=text, views=None)

def package(record):
    provider = record["provider"]
    title = record["title"]
    words = re.findall(r"[A-Za-z][A-Za-z0-9-]{2,}", title.lower())
    stop = {"the","and","for","with","from","that","this","your","you","how","are"}
    terms = list(dict.fromkeys(w for w in words if w not in stop))[:8]
    tasks = ["website_summary_review", "opt_in_newsletter_review", "analytics_review"]
    if provider == "youtube":
        tasks += ["thumbnail_review", "retention_review", "linkedin_companion_draft"]
    else:
        tasks += ["hook_review", "youtube_companion_outline"]
    return {"content_optimization": optimize(record), "keyword_candidates": terms, "keyword_demand": None, "packaging_checks": {"title_present": bool(title.strip()), "description_present": bool(record["description"].strip())}, "tasks": [{"action": t, "status": "review_required"} for t in tasks], "organic_growth": {"provider_reported_views": record["views"], "attribution": "unknown"}, "paid_promotion": False}

def persist(conn, record):
    if not record or not configured_owner(record["provider"]) or configured_owner(record["provider"]) != record["owner"]:
        return False
    conn.execute("""CREATE TABLE IF NOT EXISTS tapas_organic_growth (
        provider TEXT NOT NULL, post_id TEXT NOT NULL, owner TEXT NOT NULL,
        url TEXT NOT NULL, plan_json TEXT NOT NULL, observed_at TEXT NOT NULL,
        PRIMARY KEY(provider,post_id,owner))""")
    now = datetime.now(timezone.utc).isoformat()
    plan = package(record)
    conn.execute("""INSERT INTO tapas_organic_growth VALUES(?,?,?,?,?,?)
        ON CONFLICT(provider,post_id,owner) DO UPDATE SET
        plan_json=excluded.plan_json, observed_at=excluded.observed_at""",
        (record["provider"],record["post_id"],record["owner"],record["url"],json.dumps(plan),now))
    conn.execute("""CREATE TABLE IF NOT EXISTS tapas_organic_observations (
        provider TEXT NOT NULL, post_id TEXT NOT NULL, owner TEXT NOT NULL,
        observed_at TEXT NOT NULL, views INTEGER NOT NULL,
        PRIMARY KEY(provider,post_id,owner,observed_at))""")
    if record["provider"] == "youtube" and record["views"] is not None:
        conn.execute("INSERT OR IGNORE INTO tapas_organic_observations VALUES(?,?,?,?,?)",
                     (record["provider"],record["post_id"],record["owner"],now,record["views"]))
        conn.execute("""DELETE FROM tapas_organic_observations WHERE provider=? AND post_id=? AND owner=?
            AND observed_at NOT IN (SELECT observed_at FROM tapas_organic_observations
                WHERE provider=? AND post_id=? AND owner=? ORDER BY observed_at DESC LIMIT 100)""",
            (record["provider"],record["post_id"],record["owner"])*2)
    return True

def status(conn):
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='tapas_organic_growth'").fetchone():
        return []
    result = []
    for provider in ("youtube","linkedin"):
        owner = configured_owner(provider)
        if not owner:
            continue
        for row in conn.execute("SELECT provider,post_id,url,plan_json,observed_at FROM tapas_organic_growth WHERE provider=? AND owner=? ORDER BY observed_at DESC LIMIT 100",(provider,owner)):
            plan = json.loads(row[3])
            history = []
            if provider == "youtube" and conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='tapas_organic_observations'").fetchone():
                history = list(conn.execute("SELECT observed_at,views FROM tapas_organic_observations WHERE provider=? AND post_id=? AND owner=? ORDER BY observed_at",(provider,row[1],owner)))
            plan["organic_growth"]["observed_change"] = measured_change(history) if plan["organic_growth"]["provider_reported_views"] is not None else None
            result.append(dict(provider=row[0],post_id=row[1],url=row[2],plan=plan,observed_at=row[4]))
    return result
