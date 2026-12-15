import sqlite3
import unittest
from contextlib import contextmanager
from datetime import datetime, timezone
from services.organic_dispatch import execute, plan, status, Blocked, MARKER


class DispatchTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.addCleanup(self.conn.close)
        self.now = datetime(2026,12,15,10,tzinfo=timezone.utc)
        self.env = {"TAPAS_AUTO_AMPLIFY_ENABLED":"true","TAPAS_AUTO_AMPLIFY_DRY_RUN":"false","TAPAS_AUTO_AMPLIFY_SINCE":"2026-12-15T00:00:00Z","TAPAS_AUTO_AMPLIFY_TARGETS":"linkedin threads facebook x","TAPAS_YOUTUBE_CHANNEL_ID":"owned","TAPAS_LINKEDIN_MEMBER_ID":"member","TAPAS_THREADS_ACCOUNT_ID":"thread","TAPAS_FACEBOOK_PAGE_ID":"123"}
        self.record = dict(provider="youtube",owner="owned",post_id="abcdefghijk",url="https://www.youtube.com/watch?v=abcdefghijk",title="ERP readiness",description="Test",published_at="2026-12-15T09:00:00Z")
        self.calls=[]

    @contextmanager
    def db(self):
        with self.conn:
            yield self.conn

    async def send(self, job):
        self.calls.append(job)
        return {"post_id":"123"}

    async def run_dispatch(self, sender=None):
        await execute(self.record,self.db,sender or self.send,self.env,self.now)

    async def test_execute_and_dedupe(self):
        await self.run_dispatch(); await self.run_dispatch()
        self.assertEqual(len(self.calls),3)
        self.assertEqual({x["target"] for x in self.calls},{"linkedin","threads","facebook"})
        self.assertTrue(all(x["status"]=="acknowledged" for x in status(self.conn)))

    async def test_dry_run(self):
        self.env.pop("TAPAS_AUTO_AMPLIFY_DRY_RUN")
        await self.run_dispatch(); self.assertFalse(self.calls)
        self.assertTrue(all(x["status"]=="simulated" for x in status(self.conn)))
        self.env["TAPAS_AUTO_AMPLIFY_DRY_RUN"]="false"
        await self.run_dispatch(); self.assertEqual(len(self.calls),3)

    async def test_unknown_no_retry(self):
        async def bad(job):
            self.calls.append(job); raise TimeoutError()
        await self.run_dispatch(bad); await self.run_dispatch()
        self.assertEqual(len(self.calls),3)
        self.assertTrue(all(x["status"]=="reconciliation_required" for x in status(self.conn)))

    async def test_blocked_can_recheck(self):
        async def blocked(job): raise Blocked("scope_missing")
        await self.run_dispatch(blocked)
        self.assertTrue(all(x["status"]=="blocked" for x in status(self.conn)))
        await self.run_dispatch(); self.assertEqual(len(self.calls),3)

    async def test_daily_cap(self):
        await self.run_dispatch()
        self.record.update(post_id="lmnopqrstuv",url="https://www.youtube.com/watch?v=lmnopqrstuv")
        await self.run_dispatch(); self.assertEqual(len(self.calls),3)

    def test_source_gates(self):
        for change in (dict(owner="other"),dict(published_at="2026-12-14T09:00:00Z"),dict(published_at=None),dict(description=MARKER+"url"),dict(url="https://other.example/")):
            self.assertEqual(plan(dict(self.record,**change),self.env,self.now),[])
        self.assertEqual(plan(self.record,{},self.now),[])

    def test_linkedin_routes(self):
        record=dict(self.record,provider="linkedin",owner="member",post_id="urn:li:share:123",url="https://www.linkedin.com/feed/update/urn:li:share:123/")
        self.assertEqual([x["target"] for x in plan(record,self.env,self.now)],["threads","facebook"])

    async def test_target_change_no_replay(self):
        self.env["TAPAS_AUTO_AMPLIFY_TARGETS"]="linkedin"
        async def blocked(job): raise Blocked("scope_missing")
        await self.run_dispatch(blocked)
        self.env["TAPAS_LINKEDIN_MEMBER_ID"]="different"
        await self.run_dispatch(); self.assertFalse(self.calls)
