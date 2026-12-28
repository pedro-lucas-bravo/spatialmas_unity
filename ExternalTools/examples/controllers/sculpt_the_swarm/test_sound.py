import unittest

from sound import GestureSounds, nearest
from swarm import Hand

POINTS = [(-250, 0, 0), (0, 0, 0), (250, 0, 0)]


def pinch(x):
    return Hand((x, 0, 0), True)


def open_hand(x):
    return Hand((x, 0, 0), False)


class SoundTests(unittest.TestCase):
    def setUp(self):
        self.audio = GestureSounds()

    def tick(self, now, left=None, right=None):
        return self.audio.update(now, (left, right), POINTS)

    def test_contacts_use_nearby_agents_and_rest_is_quiet(self):
        left, right = pinch(-235), pinch(270)
        attack = self.tick(0, left, right)
        self.assertEqual([c.agent for c in attack], [1, 3])
        self.assertNotEqual(attack[0].note, attack[1].note)
        for i in range(1, 40):
            self.assertEqual(self.tick(i / 25, left, right), [])
        released, = self.tick(1.6, left, open_hand(255))
        self.assertEqual(released.agent, 3)
        self.assertLess(released.velocity, attack[1].velocity)

    def test_sweep_needs_contact_and_carry_needs_displacement(self):
        self.assertEqual(self.tick(0, open_hand(-700)), [])
        self.assertEqual(self.tick(0.10, open_hand(-540)), [])
        brush, = self.tick(0.20, open_hand(-300))
        self.assertEqual(brush.agent, 1)
        self.assertEqual(nearest(Hand((460, 0, 0), False, (220, 0, 0)), POINTS), (3, 0))
        self.tick(0.30, open_hand(-300))
        self.tick(0.40, pinch(-300))
        self.assertEqual(self.tick(0.48, pinch(-258)), [])
        movement, = self.tick(0.56, pinch(0))
        self.assertEqual(movement.agent, 2)

    def test_pitch_follows_two_hand_span_in_both_directions(self):
        left = pinch(-250)
        self.tick(0, left, pinch(-20))
        self.assertEqual(self.tick(0.08, left, pinch(-10)), [])
        wide, = self.tick(0.16, left, pinch(250))
        self.tick(0.24, left, pinch(240))
        narrow, = self.tick(0.32, left, pinch(0))
        self.assertGreater(wide.note, narrow.note)
        self.assertEqual((wide.agent, narrow.agent), (3, 2))

    def test_a_late_or_lost_side_does_not_play_a_release(self):
        self.tick(0, pinch(0))
        self.assertEqual(self.tick(0.06), [])
        self.assertEqual(self.tick(0.08, pinch(0)), [])
        self.assertEqual(self.tick(0.12), [])
        self.assertEqual(self.tick(0.36, open_hand(0)), [])

    def test_coincident_points_and_tremor_do_not_flood_the_synth(self):
        self.assertEqual(len(self.tick(0, pinch(0), pinch(0))), 1)
        for i in range(1, 200):
            self.assertEqual(self.tick(i / 60, pinch(i % 5), pinch(-i % 6)), [])
