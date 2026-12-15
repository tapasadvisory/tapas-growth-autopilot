"""Read-only publication evidence; never performs provider calls."""
import json
import re
from collections import Counter
from services.publish_engine import YOUTUBE_UPLOAD_SCOPE, _scopes_of

class PublicationOutcomeUnknown(Exception):
    pass

def payload_object(raw):
    try:
        value = json.loads(raw)
        return value if isinstance(value, dict) else {}
    except (ValueError, TypeError):
        return {}

def validate_payload(provider, payload):
    from services.owned_channel_publisher import require_video_path, PublishConfigurationError
    if provider == "linkedin" and payload.get("destination", "member_profile") != "member_profile":
        raise PublishConfigurationError("LinkedIn Page or unknown destination unsupported")
    if provider == "youtube":
        media = payload.get("media")
        if not isinstance(media, dict):
            raise PublishConfigurationError("Media required")
        require_video_path(media.get("video_path", ""))
        title, description = media.get("title"), media.get("description")
        if not isinstance(title, str) or not title.strip() or len(title) > 100:
            raise PublishConfigurationError("Invalid video title")
        if not isinstance(description, str) or len(description) > 5000:
            raise PublishConfigurationError("Invalid video description")
        if media.get("privacy") not in {"private", "unlisted", "public"}:
            raise PublishConfigurationError("Explicit privacy required")

def diagnostics(connections, rows, readiness):
    out = {}
    for provider in ("linkedin", "youtube"):
        c = connections.get(provider) or {}
        scopes = _scopes_of(c)
        required = "w_member_social" if provider == "linkedin" else YOUTUBE_UPLOAD_SCOPE
        counts = Counter()
        successes, failures, retries = [], [], []
        payload_counts = Counter()
        for row in rows:
            if row.get("action_type") != "publish_post" or str(row.get("platform", "")).strip().lower() != provider:
                continue
            status = row["status"]
            counts[status] += 1
            payload = payload_object(row.get("payload_json"))
            execution = payload.get("execution")
            e = execution if isinstance(execution, dict) else {}
            if status in {"pending_approval", "approved"}:
                try:
                    validate_payload(provider, payload)
                    payload_counts["valid"] += 1
                except Exception:
                    payload_counts["invalid"] += 1
            if status == "executed":
                pid = e.get("post_id")
                if e.get("dry_run") is True:
                    counts["simulated_executed"] += 1
                elif e.get("dry_run") is False and e.get("provider") == provider and isinstance(pid, str) and re.fullmatch(r"[A-Za-z0-9:_-]+", pid) and not pid.startswith("dry-run-"):
                    counts["confirmed_acknowledgements"] += 1
                    url = ("https://www.youtube.com/watch?v=" + pid if provider == "youtube" else "https://www.linkedin.com/feed/update/" + pid + "/")
                    successes.append({"post_id": pid, "url": url, "timestamp": e.get("executed_at"), "approval_id": row["id"]})
                else:
                    counts["unverified_executed"] += 1
            if e.get("last_error"):
                # Never return arbitrary historic provider response bodies.
                failures.append({"approval_id": row["id"], "code": "provider_error", "timestamp": e.get("failed_at") or e.get("attempted_at")})
            if status == "approved" and e.get("status") == "retry_scheduled":
                retries.append({"approval_id": row["id"], "attempts": e.get("attempts"), "next_attempt_at": e.get("next_attempt_at")})
        out[provider] = {"authorization": {"connection_status": c.get("status", "not_connected"), "account_id": c.get("account_id"), "granted_scopes": scopes, "missing_scopes": [] if required in scopes else [required], "readiness": readiness.get(provider)}, "destination": "member_profile" if provider == "linkedin" else "owned_channel", "page_publishing_supported": False, "queue_counts": dict(counts), "payload_validation": dict(payload_counts), "last_successful_publication": max(successes, key=lambda x: x["timestamp"] or "", default=None), "last_provider_error": max(failures, key=lambda x: (x["timestamp"] or "", x["approval_id"]), default=None), "retry_state": retries, "audience_growth": {"status": "not_verified"}}
    return out
