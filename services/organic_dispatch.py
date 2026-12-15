"""Opt-in, owner-bound cross-channel distribution; no engagement or paid actions."""
import json
import os
import re
from datetime import datetime, timezone, timedelta

ROUTES = {"youtube": ("linkedin", "threads", "facebook"), "linkedin": ("threads", "facebook")}
OWNER_KEYS = {"linkedin": "TAPAS_LINKEDIN_MEMBER_ID", "threads": "TAPAS_THREADS_ACCOUNT_ID", "facebook": "TAPAS_FACEBOOK_PAGE_ID"}
MARKER = "Tapas Advisory | Original resource: "


class Blocked(Exception):
    pass


def enabled(env):
    return env.get("TAPAS_AUTO_AMPLIFY_ENABLED", "").strip().lower() == "true"


def dry_run(env):
    return env.get("TAPAS_AUTO_AMPLIFY_DRY_RUN", "true").strip().lower() != "false"


def instant(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("timezone required")
    return parsed.astimezone(timezone.utc)


def plan(record, env, now):
    if not enabled(env) or not record or record.get("provider") not in ROUTES:
        return []
    provider = record["provider"]
    key = "TAPAS_YOUTUBE_CHANNEL_ID" if provider == "youtube" else OWNER_KEYS[provider]
    if not env.get(key) or record.get("owner") != env[key].strip():
        return []
    try:
        since = instant(env.get("TAPAS_AUTO_AMPLIFY_SINCE", ""))
        published = instant(record.get("published_at", ""))
    except (ValueError, TypeError, AttributeError):
        return []
    if not max(since, now-timedelta(hours=48)) <= published <= now or since > now:
        return []
    pid = record.get("post_id", "")
    pattern = r"[A-Za-z0-9_-]{11}" if provider == "youtube" else r"urn:li:(share|ugcPost):[0-9]+"
    if not isinstance(pid, str) or not re.fullmatch(pattern, pid):
        return []
    url = "https://www.youtube.com/watch?v="+pid if provider == "youtube" else "https://www.linkedin.com/feed/update/"+pid+"/"
    if record.get("url") != url or MARKER in record.get("description", "") or MARKER in record.get("title", ""):
        return []
    title = " ".join(record.get("title", "").split())[:160]
    if not title:
        return []
    targets = set(env.get("TAPAS_AUTO_AMPLIFY_TARGETS", "").lower().replace(",", " ").split())
    text = title+"\n\n"+MARKER+url
    return [dict(source=provider, source_id=pid, source_owner=record["owner"], target=p,
                 target_owner=env[OWNER_KEYS[p]].strip(), text=text)
            for p in ROUTES[provider] if p in targets and env.get(OWNER_KEYS[p], "").strip()]


def schema(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS organic_dispatch (
      source TEXT NOT NULL, source_id TEXT NOT NULL, target TEXT NOT NULL,
      source_owner TEXT NOT NULL, target_owner TEXT NOT NULL, status TEXT NOT NULL,
      attempted_at TEXT NOT NULL, post_id TEXT, detail TEXT,
      PRIMARY KEY(source,source_id,target))""")


def claim(conn, job, now, simulate):
    schema(conn)
    conn.execute("BEGIN IMMEDIATE")
    # A terminal, in-flight or unknown outcome is never replayed automatically.
    prior = conn.execute("SELECT status FROM organic_dispatch WHERE source=? AND source_id=? AND target=?",
                         (job["source"],job["source_id"],job["target"])).fetchone()
    if prior and prior[0] not in {"blocked", "simulated"}:
        return False
    if prior and prior[0] == "simulated" and simulate:
        return False
    day = now.date().isoformat()
    count = conn.execute("SELECT count(*) FROM organic_dispatch WHERE attempted_at>=? AND status IN ('sending','acknowledged','reconciliation_required')",(day,)).fetchone()[0]
    if count >= 3:
        return False
    conn.execute("""INSERT INTO organic_dispatch VALUES(?,?,?,?,?,?,?,?,?)
      ON CONFLICT(source,source_id,target) DO UPDATE SET status=excluded.status,attempted_at=excluded.attempted_at,detail=NULL
      WHERE source_owner=excluded.source_owner AND target_owner=excluded.target_owner""",
      (job["source"],job["source_id"],job["target"],job["source_owner"],job["target_owner"],"simulated" if simulate else "sending",now.isoformat(),None,None))
    return conn.execute("SELECT changes()").fetchone()[0] == 1


def finish(conn, job, state, post_id=None, detail=None):
    conn.execute("UPDATE organic_dispatch SET status=?,post_id=?,detail=? WHERE source=? AND source_id=? AND target=? AND status='sending'",(state,post_id,detail,job["source"],job["source_id"],job["target"]))


async def execute(record, db, sender, env=None, now=None):
    env = os.environ if env is None else env
    now = now or datetime.now(timezone.utc)
    for job in plan(record,env,now):
        simulate = dry_run(env)
        with db() as conn:
            acquired = claim(conn,job,now,simulate)
        if not acquired or simulate:
            continue
        # Re-evaluate policy after claim; never write if the opt-in changed.
        if dry_run(env) or job not in plan(record,env,datetime.now(timezone.utc) if env is os.environ else now):
            with db() as conn:
                finish(conn,job,"blocked",detail="policy_changed")
            continue
        try:
            result = await sender(job)
            pid = result.get("post_id")
            if not isinstance(pid,str) or not re.fullmatch(r"[A-Za-z0-9:_-]{1,300}",pid):
                raise ValueError("missing acknowledgement")
        except Blocked as exc:
            with db() as conn:
                finish(conn,job,"blocked",detail=str(exc)[:100])
        except Exception as exc:
            with db() as conn:
                finish(conn,job,"reconciliation_required",detail=type(exc).__name__)
        else:
            with db() as conn:
                finish(conn,job,"acknowledged",post_id=pid)


def status(conn):
    schema(conn)
    fields = ("source","source_id","target","status","attempted_at","post_id","detail")
    return [dict(zip(fields,row)) for row in conn.execute("SELECT source,source_id,target,status,attempted_at,post_id,detail FROM organic_dispatch ORDER BY attempted_at DESC LIMIT 100")]
