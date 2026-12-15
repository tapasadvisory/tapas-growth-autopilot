import unittest
from services.growth_lab import analyze, calendar

class LabTests(unittest.TestCase):
    def sample(self, n=6):
        return [dict(platform='youtube',source='youtube_data_api',account_id='owned' if i==0 else 'peer',post_id=str(i),format='long_video',title='ERP readiness',traffic='all',published_on='2026-12-10',observed_on='2026-12-15',views=1000 if i==0 else 100) for i in range(n)]
    def run_lab(self, rows):
        return analyze(rows,'2026-12-15',{'youtube':'owned'})
    def test_outlier(self):
        r=self.run_lab(self.sample())
        self.assertEqual(r['records'][0]['outlier_ratio'],10)
        self.assertTrue(r['records'][0]['owned'])
        self.assertIsNone(r['topic_frequency'][0]['search_volume'])
    def test_small_cohort(self):
        self.assertIsNone(self.run_lab(self.sample(5))['records'][0]['outlier_ratio'])
    def test_format_isolation(self):
        rows=self.sample(); rows[1]['format']='short'
        self.assertIsNone(self.run_lab(rows)['records'][0]['outlier_ratio'])
    def test_missing_and_zero(self):
        rows=self.sample(); rows[0]['views']=None
        self.assertIsNone(self.run_lab(rows)['records'][0]['outlier_ratio'])
        rows=self.sample(); rows[0]['views']=0
        self.assertEqual(self.run_lab(rows)['records'][0]['outlier_ratio'],0)
    def test_duplicate(self):
        rows=self.sample(); rows.append(rows[0])
        with self.assertRaises(ValueError): self.run_lab(rows)
    def test_invalid(self):
        for key,val in [('views',-1),('views',True),('source','guess'),('observed_on','2026-12-14'),('traffic','fake')]:
            rows=self.sample(); rows[0][key]=val
            with self.assertRaises(ValueError): self.run_lab(rows)
    def test_linkedin(self):
        row=dict(platform='linkedin',source='linkedin_native_export',account_id='me',post_id='1',format='text',title='Change readiness',traffic='organic',published_on='2026-12-14',observed_on='2026-12-15',impressions=100,clicks=5,reactions=3,comments=2,shares=1)
        r=self.run_lab([row])['records'][0]
        self.assertEqual(r['click_rate'],0.05)
        self.assertEqual(r['interaction_rate'],0.06)
        row['shares']=None
        self.assertIsNone(self.run_lab([row])['records'][0]['interaction_rate'])
    def test_calendar(self):
        self.assertEqual(calendar('2026-12-15')[-1]['date'],'2026-12-29')
        self.assertTrue(all(x['status']=='review_required' for x in calendar('2026-12-15')))
