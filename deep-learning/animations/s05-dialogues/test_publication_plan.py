import unittest
from publication_plan import build_plan


class PublicationPlanTests(unittest.TestCase):
    def test_seven_plans_are_unpublished_and_source_bound(self):
        plan = build_plan()
        self.assertEqual(plan['status'], 'planning_only')
        self.assertEqual(len(plan['films']), 7)
        for film in plan['films']:
            self.assertEqual(film['publication_status'], 'not_published')
            self.assertEqual(film['quality_status'], 'not_assessed')
            self.assertEqual(film['session'], 's05')
            self.assertEqual(film['reader']['next_page'], film['pages'][-1] + 1)
            self.assertEqual(film['reader']['return'], 'origin_slide')
            self.assertEqual(len(film['source']['pdf_sha256']), 64)
            self.assertTrue(film['expected_media']['captions'].endswith('.fa.vtt'))

    def test_overlap_and_gaps_are_explicit(self):
        films = {f['id']: f for f in build_plan()['films']}
        self.assertIn(12, films['s05-translation-dialogue']['pages'])
        self.assertIn(12, films['s05-local-features-dialogue']['pages'])
        self.assertNotIn(58, {p for f in films.values() for p in f['pages']})
        self.assertNotIn(64, {p for f in films.values() for p in f['pages']})


if __name__ == '__main__':
    unittest.main()
