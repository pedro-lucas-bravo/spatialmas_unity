import math
import unittest

from tracking import LEFT, POSE, RIGHT, Tracking, placement


def sample(n, gap=20.0, x=100.0):
    # A v1 hand with two valid tips. Coordinates already include runtime scale.
    args = [1, n, n*40_000, n, 1, 1, 1, 4, 1, 1056, 0, 0, 3, 1.18, 1.18, ""]
    args.extend([0.0] * 208)
    for tip, dx in ((5, -gap/2), (10, gap/2)):
        start = 16 + 8 * tip
        args[start:start+3] = [x + dx, 1300.0, 480.0]
        args[start+6] = 1.0
    return args


class TrackingTests(unittest.TestCase):
    def test_yaw_only_world_placement_and_head_expiry(self):
        data = Tracking()
        q = math.sqrt(0.5)
        data.observe("/xr/user/pose", (30, 1430, -20, 0, q, 0, q), 0)
        x, y, z = data.frame(0).center
        self.assertAlmostEqual(x, 510)
        self.assertEqual(y, 1240)
        self.assertAlmostEqual(z, -20)
        self.assertIsNone(data.frame(0.16))
        for pose in [(), (0,)*7, (0, 0, 0, q, 0, 0, q), (math.nan, 0, 0, 0, 0, 0, 1)]:
            self.assertIsNone(placement(pose))

    def test_hysteresis_uses_tip_midpoint_without_a_second_scale(self):
        data = Tracking()
        for n, (gap, expected) in enumerate([(35, False), (28, True), (36, True), (45, False)]):
            data.observe(LEFT, sample(n, gap), n*0.04)
            hand, other = data.hands(n*0.04)
            self.assertIsNone(other)
            self.assertEqual(hand.pinching, expected)
            self.assertEqual(hand.position, (100 if expected else 100 + gap/2, 1300, 480))

    def test_loss_and_invalid_data_release_without_preserving_a_latch(self):
        for index, invalid in [(4, 2), (4, 3), (5, 0), (6, 0), (9, 32), (9, 1024),
                               (9, -1), (56, math.inf), (96, math.nan)]:
            with self.subTest(index=index):
                data = Tracking()
                data.observe(RIGHT, sample(1), 0)
                args = sample(2)
                args[index] = invalid
                data.observe(RIGHT, args, 0.04)
                self.assertEqual(data.hands(0.04), (None, None))
                data.observe(RIGHT, sample(3, 34), 0.08)
                self.assertFalse(data.hands(0.08)[1].pinching)

    def test_duplicates_reordering_and_gaps_do_not_extend_a_pinch(self):
        data = Tracking()
        data.observe(RIGHT, sample(11), 0)
        data.observe(RIGHT, sample(11, 80), 0.09)
        data.observe(RIGHT, sample(10, 80), 0.13)
        self.assertTrue(data.hands(0.14)[1].pinching)
        self.assertFalse(data.streaming(0.16))
        self.assertEqual(data.hands(0.16), (None, None))
        data.observe(RIGHT, sample(20, 35), 0.18)
        self.assertFalse(data.hands(0.18)[1].pinching)

    def test_combine_only_matching_observations_across_recording_boundary(self):
        data = Tracking()
        data.observe(LEFT, sample(15), 0)
        data.observe(RIGHT, sample(15), 0)
        self.assertTrue(all(data.hands(0)))
        recorded = sample(18)
        recorded[2], recorded[7], recorded[15] = 5000, 5, "a"*32
        data.observe(RIGHT, recorded, 0.04)
        self.assertIsNone(data.hands(0.04)[0])
        self.assertIsNotNone(data.hands(0.04)[1])
        data.observe(LEFT, recorded, 0.045)
        self.assertTrue(all(data.hands(0.045)))
        for index in (2, 7, 8, 15):
            n = 20 + index
            data.observe(LEFT, sample(n), n/25)
            different = sample(n)
            different[index] = 123 if index != 15 else "b"*32
            data.observe(RIGHT, different, n/25)
            self.assertFalse(all(data.hands(n/25)))

    def test_ignore_unsupported_versions_and_basic_pose_messages(self):
        data = Tracking()
        args = sample(2)
        args[0] = 2
        data.observe(LEFT, args, 0)
        data.observe(RIGHT, sample(3)[:-1], 0)
        data.observe("/xr/hands/pose", [0, 30, 45, 58, 1], 0)
        self.assertFalse(data.streaming(0))

    def test_contact_continuity_survives_recording_but_resets_on_revisions_and_gaps(self):
        data = Tracking()
        data.observe(LEFT, sample(11), 0)
        original = data.hands(0)[0].segment
        recording = sample(12)
        recording[2], recording[15] = 0, "a"*32
        data.observe(LEFT, recording, 0.04)
        self.assertEqual(data.hands(0.04)[0].segment, original)
        for n, field in enumerate((7, 8), 13):
            recording[1], recording[field] = n, recording[field]+1
            data.observe(LEFT, recording, (n-11)*0.04)
            self.assertEqual(data.hands((n-11)*0.04)[0].segment, n)
        recording[1] = 15
        data.observe(LEFT, recording, 0.30)
        self.assertEqual(data.hands(0.30)[0].segment, 15)

    def test_basic_hand_pose_only_refines_recent_valid_same_side_tips(self):
        for poses_first in (True, False):
            data = Tracking()
            if poses_first:
                data.observe(POSE, (0, 80, 1240, 400, 1), 0)
            data.observe(LEFT, sample(1, 35), 0.01)
            data.observe(RIGHT, sample(1, 35), 0.01)
            if not poses_first:
                data.observe(POSE, (0, 80, 1240, 400, 1), 0.02)
            left, right = data.hands(0.03)
            self.assertEqual(left.root, (80, 1240, 400))
            self.assertEqual(left.position, (100, 1300, 480))
            self.assertTrue(left.pinching)
            self.assertIsNone(right.root)
            self.assertFalse(right.pinching)
            data.observe(LEFT, sample(2, 60), 0.04)
            self.assertFalse(data.hands(0.04)[0].pinching)
            invalid = sample(3)
            invalid[9] = 0
            data.observe(LEFT, invalid, 0.08)
            data.observe(POSE, (0, 80, 1240, 400, 1), 0.09)
            self.assertEqual(data.hands(0.09), (None, None))

    def test_distant_stale_or_malformed_roots_cannot_trigger_a_pinch(self):
        for pose in [(0, 999, 1200, 480, 1), (0, 100, 1300, 480, 2),
                     (0, math.nan, 1300, 480, 1), (1, 100, 1300, 480, 1), (0,)]:
            data = Tracking()
            data.observe(POSE, pose, 0.1)
            data.observe(LEFT, sample(1, 35), 0.1)
            self.assertFalse(data.hands(0.1)[0].pinching)
            self.assertIsNone(data.hands(0.1)[0].root)
        data = Tracking()
        data.observe(POSE, (0, 90, 1300, 480, 1), 0)
        data.observe(LEFT, sample(1, 35), 0.12)
        self.assertFalse(data.hands(0.12)[0].pinching)
        self.assertIsNone(data.hands(0.12)[0].root)
        data.observe(LEFT, sample(2), 0.16)
        self.assertTrue(data.hands(0.16)[0].pinching)
        self.assertIsNone(data.hands(0.16)[0].root)
