import unittest
from itertools import pairwise

from sound import CONTACT, EXIT, GestureSounds, nearest, tone
from swarm import Hand, Settings, Swarm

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
        self.assertEqual((wide.kind, narrow.kind), ("stretch", "compress"))
        for cue in (wide, narrow):
            self.assertEqual(cue.note % 12, tone(cue.agent).note % 12)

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

    def test_every_colour_has_a_repeatable_pitch_in_either_hand(self):
        self.assertEqual([tone(i).note for i in range(1, 6)], [60, 62, 64, 67, 69])
        self.assertEqual(len({tone(i).color for i in range(1, 41)}), 5)
        for agent in range(1, 41):
            self.assertEqual(tone(agent), tone(agent + 5))
        for side in (0, 1):
            for agent in range(1, 6):
                positions = [(250 * i, 0, 0) for i in range(5)]
                hand = [None, None]
                hand[side] = pinch(positions[agent-1][0])
                cue, = GestureSounds().update(0, hand, positions)
                self.assertEqual((cue.agent, cue.note, cue.kind), (agent, tone(agent).note, "pinch"))

    def test_enter_once_then_leave_the_wider_boundary_before_reentry(self):
        self.tick(0, open_hand(-CONTACT-30))
        cue, = self.tick(0.04, open_hand(-CONTACT+1))
        self.assertEqual((cue.agent, cue.kind), (2, "brush"))
        for i, x in enumerate([0, 30, CONTACT, EXIT-1, 10, 0], start=2):
            self.assertEqual(self.tick(i*0.04, open_hand(x)), [])
        self.assertEqual(self.tick(0.32, open_hand(EXIT+2)), [])
        repeated, = self.tick(0.36, open_hand(CONTACT-1))
        self.assertEqual((cue.agent, cue.note), (repeated.agent, repeated.note))

    def test_fast_sweep_through_a_sphere_and_slow_entry_have_different_strengths(self):
        self.tick(0, open_hand(-100))
        slow, = self.tick(0.08, open_hand(-88))
        self.tick(0.16, open_hand(-130))
        fast, = self.tick(0.24, open_hand(130))
        self.assertEqual((fast.agent, fast.note), (slow.agent, slow.note))
        self.assertGreater(fast.velocity, slow.velocity)
        self.assertEqual(self.tick(0.28, open_hand(-130)), [])  # Per-agent cooldown.

    def test_held_hand_is_quiet_as_objects_move_and_the_root_can_make_contact(self):
        hand = Hand((300, 0, 0), False, (200, 0, 0))
        for i in range(30):
            self.assertEqual(self.audio.update(i / 25, (hand, None), [(i*10, 0, 0)]), [])
        other = Hand((300, 0, 0), False, (80, 0, 0))
        cue, = self.audio.update(1.20, (other, None), [(0, 0, 0)])
        self.assertEqual(cue.kind, "brush")

    def test_root_arrival_and_tracking_interruptions_cannot_create_a_sweep(self):
        self.tick(0, open_hand(120))
        self.assertFalse(self.tick(0.04, Hand((120, 0, 0), False, (-120, 0, 0))))
        self.assertFalse(self.tick(0.08, Hand((-120, 0, 0), False, segment=4)))
        self.tick(0.12, Hand((0, 0, 0), True, segment=4))
        self.assertFalse(self.tick(0.16, Hand((-120, 0, 0), False, segment=6)))

    def test_two_hands_choose_only_one_onset_for_the_same_sphere(self):
        self.tick(0, open_hand(-110), open_hand(110))
        cue, = self.tick(0.04, open_hand(-80), open_hand(80))
        self.assertEqual(cue.agent, 2)
        self.assertEqual(self.tick(0.08, open_hand(-70), open_hand(70)), [])

    def test_pinch_takes_precedence_over_the_other_hands_brush(self):
        self.tick(0, open_hand(-110), open_hand(110))
        cue, = self.tick(0.04, open_hand(-80), pinch(80))
        self.assertEqual((cue.agent, cue.kind), (2, "pinch"))

    def test_late_hand_root_can_move_independently_of_the_finger(self):
        def tick(t, root):
            hand = Hand((220, 0, 0), False, root)
            return self.audio.update(t, (hand, None), [(0, 0, 0)])
        self.assertFalse(tick(0, None))
        self.assertFalse(tick(0.04, (120, 0, 0)))
        cue, = tick(0.08, (80, 0, 0))
        self.assertEqual(cue.kind, "brush")

    def test_span_steps_keep_pitch_class_even_when_crossing_an_octave(self):
        points = [(i*25.0, 0, 0) for i in range(40)]
        self.audio.update(0, (pinch(0), pinch(50)), points)
        notes = []
        for i, span in enumerate(range(150, 1051, 100), 1):
            cue, = self.audio.update(i*0.12, (pinch(0), pinch(span)), points)
            self.assertEqual(cue.kind, "stretch")
            self.assertEqual(cue.note % 12, tone(cue.agent).note % 12)
            notes.append(cue.note)
        self.assertTrue(all(a < b for a, b in pairwise(notes)))

    def test_slow_and_fast_sweeps_are_reachable_against_actual_repulsion(self):
        def velocities(speed):
            cloud = Swarm((0, 0, 0))
            gestures = GestureSounds()
            result = []
            for step in range(int(600 / speed * 60)):
                now = step / 60
                x = -300 + speed * (step*25 // 60) / 25
                hand = open_hand(x)
                cues = gestures.update(now, (hand, None), cloud.positions)
                result.extend(c.velocity for c in cues)
                cloud.step(1/60, hand, None, Settings())
            return result

        slow, fast = velocities(100), velocities(1000)
        self.assertTrue(slow)
        self.assertGreater(len(fast), len(slow))
        self.assertGreater(min(fast), max(slow))
