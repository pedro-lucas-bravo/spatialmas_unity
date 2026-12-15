import math
import unittest

from hand_claps import HandClaps


HEAD = [0, 1500, 0, 0, 0, 0, 1]


class HandClapTests(unittest.TestCase):
    def setUp(self):
        self.detector = HandClaps()

    def frame(self, now, distance, head=HEAD):
        self.detector.head(head, now)
        self.assertFalse(self.detector.hand([0, -distance/2, 1300, 300, 0], now))
        return self.detector.hand([1, distance/2, 1300, 300, 0], now)

    def test_closing_requires_opening_and_holding_does_not_repeat(self):
        gaps = [50, 110, 260, 160, 90, 95, 98, 145, 100, 210, 115]
        hits = [i for i, gap in enumerate(gaps) if self.frame(i * 0.04, gap)]
        self.assertEqual(hits, [4, 10])
        self.assertTrue(self.detector.ready(0.41))
        self.assertFalse(self.detector.ready(0.65))

    def test_slow_drift_and_a_first_close_after_loss_are_ignored(self):
        for i in range(30):
            self.assertFalse(self.frame(i * 0.04, 205 - 3 * i))
        self.assertFalse(self.frame(1.2, 200))
        self.assertFalse(self.frame(1.6, 80))

    def test_untracked_hand_at_rotated_camera_offset_disarms(self):
        # Look 90 degrees to the right. Left fallback (-200, -150, 450)
        # becomes (450, 1350, 200) in world coordinates.
        head = [0, 1500, 0, 0, math.sqrt(0.5), 0, math.sqrt(0.5)]
        self.assertFalse(self.frame(0, 210, head))
        self.detector.head(head, 0.04)
        self.assertFalse(self.detector.hand([0, 450, 1350, 200, 0], 0.04))
        self.assertFalse(self.detector.ready(0.04))
        self.assertFalse(self.frame(0.08, 90, head))

    def test_incomplete_pairs_are_never_joined_across_frames(self):
        self.assertFalse(self.frame(0, 250))
        self.detector.head(HEAD, 0.04)
        self.detector.hand([0, -25, 1300, 300, 0], 0.04)
        self.detector.head(HEAD, 0.08)
        self.assertFalse(self.detector.hand([1, 25, 1300, 300, 0], 0.08))
        self.assertFalse(self.detector.hand([0, -25, 1300, 300, 0], 0.20))
        self.assertFalse(self.detector.ready(0.20))


if __name__ == "__main__":
    unittest.main()
