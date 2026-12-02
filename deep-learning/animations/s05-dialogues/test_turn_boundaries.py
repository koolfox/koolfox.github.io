import unittest
from propose_turn_boundaries import candidates


class SilenceTests(unittest.TestCase):
    def test_longest_pauses_returned_in_time_order(self):
        log = '''silence_start: 2
silence_end: 2.5
silence_start: 5
silence_end: 5.3
silence_start: 8
silence_end: 8.8'''
        self.assertEqual(candidates(log, 2), [2.25, 8.4])

    def test_missing_pauses_refuse_to_guess(self):
        with self.assertRaisesRegex(ValueError, 'Only 0 pauses'):
            candidates('', 2)


if __name__ == '__main__':
    unittest.main()
