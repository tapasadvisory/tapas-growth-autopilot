import unittest
import httpx
from services.growth_research import video_ids, public_video_records, read_public_videos, experiment

class ResearchTests(unittest.IsolatedAsyncioTestCase):
    def item(self):
        return {'id':'abcdefghijk','snippet':{'channelId':'peer','publishedAt':'2026-12-10T00:00:00Z','title':'ERP readiness'},'status':{'privacyStatus':'public'},'statistics':{'viewCount':'25'},'contentDetails':{'duration':'PT30S'}}
    def test_selection(self):
        self.assertEqual(video_ids(['abcdefghijk']*2),['abcdefghijk'])
        for ids in ([],['bad'],['abcdefghijk']*51):
            with self.assertRaises(ValueError): video_ids(ids)
    def test_visibility_and_missing(self):
        item=self.item(); item['statistics']={}
        r=public_video_records({'items':[item,item]},['abcdefghijk'],'2026-12-15')
        self.assertEqual(len(r),1); self.assertIsNone(r[0]['views']); self.assertIsNone(r[0]['format'])
        item['status']['privacyStatus']='private'
        self.assertEqual(public_video_records({'items':[item]},['abcdefghijk'],'2026-12-15'),[])
    async def test_read(self):
        def handler(request):
            self.assertEqual(request.method,'GET'); self.assertEqual(request.url.host,'www.googleapis.com')
            self.assertEqual(request.headers['Authorization'],'Bearer mock')
            self.assertEqual(request.url.params['id'],'abcdefghijk')
            return httpx.Response(200,json={'items':[self.item()]})
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            result=await read_public_videos(client,'mock',['abcdefghijk'])
        self.assertEqual(result[0]['views'],25)
    def test_experiment(self):
        result=experiment([dict(name='A',impressions=100,clicks=10),dict(name='B',impressions=100,clicks=0)])
        self.assertIsNone(result['winner']); self.assertEqual(result['variants'][0]['ctr'],0.1)
        self.assertLess(result['variants'][0]['wilson_95'][0],0.1)
        self.assertEqual(result['variants'][1]['ctr'],0)
    def test_invalid_counts(self):
        for n,k in ((0,0),(10,11),(True,0),(-1,0)):
            with self.assertRaises(ValueError): experiment([dict(name='A',impressions=n,clicks=k),dict(name='B',impressions=10,clicks=0)])
