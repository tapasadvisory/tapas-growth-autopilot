import json
import unittest
from services.publishing_diagnostics import diagnostics, validate_payload
from services.publish_engine import provider_readiness, YOUTUBE_UPLOAD_SCOPE

class DiagnosticsTests(unittest.TestCase):
    def test_scope(self):
        self.assertEqual(provider_readiness({})["youtube"]["reason"], "not_connected")
        c = {"youtube": {"status": "connected", "scopes": "readonly"}}
        self.assertIn(YOUTUBE_UPLOAD_SCOPE, provider_readiness(c)["youtube"]["missing_scopes"])
        c["youtube"]["scopes"] = YOUTUBE_UPLOAD_SCOPE
        self.assertEqual(provider_readiness(c)["youtube"]["status"], "ready")

    def test_mixed_queue(self):
        def row(i, provider, dry, pid):
            return dict(id=i, platform=provider, action_type="publish_post", status="executed", payload_json=json.dumps({"execution": {"provider": provider, "dry_run": dry, "post_id": pid, "executed_at": "2026-12-15"}}))
        d = diagnostics({}, [row(1,"linkedin",True,"dry-run-1"),row(2,"youtube",False,"abc"),row(3,"linkedin",False,None)], {})
        self.assertEqual(d["youtube"]["queue_counts"]["confirmed_acknowledgements"], 1)
        self.assertIsNone(d["linkedin"]["last_successful_publication"])
        self.assertEqual(d["linkedin"]["queue_counts"]["simulated_executed"], 1)
        self.assertEqual(d["linkedin"]["queue_counts"]["unverified_executed"], 1)
        self.assertEqual(d["youtube"]["audience_growth"]["status"], "not_verified")

    def test_page_refusal(self):
        with self.assertRaises(ValueError):
            validate_payload("linkedin", {"destination":"page"})
