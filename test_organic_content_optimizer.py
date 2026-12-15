import unittest
from services.organic_content_optimizer import optimize, measured_change


class OptimizerTests(unittest.TestCase):
    def video(self):
        return {'provider':'youtube', 'post_id':'abcdefghijk', 'title':'ERP transformation readiness',
                'description':'A practical guide to readiness.\nMore details.',
                'url':'https://www.youtube.com/watch?v=abcdefghijk'}

    def test_package(self):
        result = optimize(self.video())
        self.assertIn('erp', result['keyword_candidates'])
        self.assertIsNone(result['keyword_demand'])
        self.assertEqual(result['drafts']['companion']['platform'], 'linkedin')
        self.assertEqual(result['drafts']['newsletter']['audience'], 'opt_in_only')
        self.assertTrue(all(x['status']=='review_required' for x in result['drafts'].values()))
        self.assertFalse(result['paid_promotion_enabled'])
        self.assertIsNone(result['measurement']['predicted_reach'])

    def test_linkedin_package(self):
        record = dict(self.video(), provider='linkedin', post_id='urn:li:share:123',
                      url='https://www.linkedin.com/feed/update/urn:li:share:123/')
        result = optimize(record)
        self.assertEqual(result['drafts']['companion']['platform'], 'youtube')
        self.assertIsNone(result['thumbnail_brief'])
        self.assertIn('utm_source=linkedin', result['website_tracking_links']['linkedin'])

    def test_wrong_source(self):
        with self.assertRaises(ValueError):
            optimize(dict(self.video(), url='https://example.com/'))

    def test_missing_content(self):
        result = optimize(dict(self.video(), title='', description=''))
        self.assertEqual(result['heuristic']['passed'], 0)

    def test_measured_changes(self):
        self.assertIsNone(measured_change([('2026-12-14', 100)]))
        r = measured_change([('2026-12-15', 130), ('2026-12-14', 100)])
        self.assertEqual(r['view_count_change'], 30)
        self.assertEqual(r['attribution'], 'unknown')
        self.assertEqual(measured_change([('a', 100), ('b', 98)])['view_count_change'], -2)
        self.assertIsNone(measured_change([('a', 100), ('b', -1)]))
