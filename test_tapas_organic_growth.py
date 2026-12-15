import os
import sqlite3
import unittest
from unittest.mock import patch
from services.tapas_organic_growth import youtube_record, linkedin_record, persist, status

class OrganicGrowthTests(unittest.TestCase):
    def setUp(self):
        self.conn=sqlite3.connect(":memory:")
        self.env=patch.dict(os.environ,{"TAPAS_ORGANIC_GROWTH_ENABLED":"true","TAPAS_YOUTUBE_CHANNEL_ID":"owned","TAPAS_LINKEDIN_MEMBER_ID":"member"})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.addCleanup(self.conn.close)
    def video(self, privacy="public"):
        return {"id":"abcdefghijk","snippet":{"channelId":"owned","title":"ERP transformation readiness","description":"Practical advice"},"status":{"privacyStatus":privacy,"uploadStatus":"processed"},"statistics":{"viewCount":"42"}}
    def test_public_only(self):
        self.assertIsNone(youtube_record(self.video("private"),"owned"))
        self.assertIsNone(youtube_record(self.video("unlisted"),"owned"))
        self.assertIsNone(youtube_record(self.video(),"other"))
    def test_idempotent_and_measured(self):
        r=youtube_record(self.video(),"owned")
        self.assertTrue(persist(self.conn,r))
        self.assertTrue(persist(self.conn,r))
        rows=status(self.conn)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["plan"]["organic_growth"]["provider_reported_views"],42)
        self.assertFalse(rows[0]["plan"]["paid_promotion"])
        self.assertTrue(all(t["status"]=="review_required" for t in rows[0]["plan"]["tasks"]))
    def test_member_scope_and_visibility(self):
        item={"id":"urn:li:share:123","author":"urn:li:person:member","visibility":"PUBLIC","lifecycleState":"PUBLISHED","commentary":"AI adoption"}
        self.assertIsNone(linkedin_record(item,"other"))
        r=linkedin_record(item,"member")
        self.assertTrue(persist(self.conn,r))
        self.assertIsNone(status(self.conn)[0]["plan"]["organic_growth"]["provider_reported_views"])
        item["visibility"]="CONNECTIONS"
        self.assertIsNone(linkedin_record(item,"member"))
    def test_disabled(self):
        with patch.dict(os.environ,{"TAPAS_ORGANIC_GROWTH_ENABLED":"false"}):
            self.assertFalse(persist(self.conn,youtube_record(self.video(),"owned")))
            self.assertEqual(status(self.conn),[])

    def test_optimizer_and_observations(self):
        v=self.video()
        persist(self.conn,youtube_record(v,"owned"))
        self.assertIsNone(status(self.conn)[0]["plan"]["organic_growth"]["observed_change"])
        v["statistics"]["viewCount"]="52"
        persist(self.conn,youtube_record(v,"owned"))
        plan=status(self.conn)[0]["plan"]
        self.assertEqual(plan["organic_growth"]["observed_change"]["view_count_change"],10)
        self.assertEqual(plan["organic_growth"]["observed_change"]["attribution"],"unknown")
        self.assertIn("ERP transformation",plan["content_optimization"]["drafts"]["companion"]["text"])
        self.assertEqual(plan["content_optimization"]["drafts"]["companion"]["status"],"review_required")
