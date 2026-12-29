"""The visual instrument uses the same event limits and trajectories in every trial."""

import unittest

from feedback import Condition, Feedback, light
from sound import Cue, tone
from swarm import Hand

POINTS = [(i * 50, 0, 0) for i in range(9)]
HANDS = (Hand(POINTS[0], True), Hand(POINTS[-1], True))
EMPTY = (None, None)


class FeedbackTests(unittest.TestCase):
    def setUp(self):
        self.feedback = Feedback(4, 0.025)

    def test_four_independent_combinations(self):
        self.assertEqual({c.value: (c.visual, c.audio) for c in Condition}, {
            "motion": (False, False), "visual": (True, False),
            "sound": (False, True), "audiovisual": (True, True),
        })

    def test_approach_and_hold_change_just_the_halo(self):
        def at(distance, pinching=False):
            hand = Hand((0, distance, 0), pinching)
            return self.feedback.frame(0, (hand, None), POINTS).get(1, light(1))

        rest = light(1)
        self.assertEqual(at(145), rest)
        near, closer, held = at(125), at(95), at(80, True)
        self.assertEqual([s.core for s in (near, closer, held)], [tone(1).color] * 3)
        for earlier, later in zip((rest, near, closer), (near, closer, held)):
            self.assertLess(earlier.radius, later.radius)
            self.assertLess(earlier.alpha, later.alpha)
        self.assertFalse(self.feedback.frame(0.1, EMPTY, POINTS))

    def test_source_brightens_in_proportion_to_velocity_and_fades_with_the_note(self):
        for agent in (1, 2, 3, 4, 5):
            cue = Cue(agent, tone(agent).note, 80, 0.20)
            self.feedback.schedule([cue], 0, EMPTY, POINTS)
            start = self.feedback.frame(0, EMPTY, POINTS)
            middle = self.feedback.frame(0.10, EMPTY, POINTS)
            self.assertEqual(start, {agent: light(agent, 0.8)})
            self.assertEqual(middle, {agent: light(agent, 0.4)})
            rest = light(agent)
            self.assertGreater(start[agent].radius, middle[agent].radius)
            self.assertGreater(middle[agent].alpha, rest.alpha)
            self.assertNotEqual(start[agent].core, rest.core)
            self.assertTrue(all(x >= y for x, y in zip(bytes.fromhex(start[agent].core),
                                                      bytes.fromhex(rest.core))))
            self.assertFalse(self.feedback.frame(0.20, EMPTY, POINTS))
            self.feedback.clear()

    def test_halo_waves_gather_spread_travel_and_converge(self):
        def wave(kind, agent=1):
            self.feedback.clear()
            cue = Cue(agent, tone(agent).note, 80, 0.20, kind)
            self.feedback.schedule([cue], 0, HANDS, POINTS)
            # Once launched a wave keeps its direction, even with the hands gone.
            for age in (0.18, 0.82):
                frame = self.feedback.frame(age * cue.decay, EMPTY, POINTS)
                del frame[agent]
                self.assertTrue(all(value.core == tone(i).color for i, value in frame.items()))
                yield set(frame)
            self.assertFalse(self.feedback.frame(cue.decay, EMPTY, POINTS))

        for kind in ("release", "stretch"):
            early, late = wave(kind)
            self.assertIn(2, early)
            self.assertNotIn(9, early)
            self.assertIn(9, late)
            self.assertNotIn(2, late)
        for kind, agent in (("pinch", 1), ("stretch", 9)):
            early, late = wave(kind, agent)
            self.assertIn(8, early)
            self.assertIn(2, late)
        early, late = wave("compress", 2)
        self.assertTrue({1, 9}.issubset(early))
        self.assertNotIn(5, early)
        self.assertIn(5, late)
        self.assertNotIn(1, late)

    def test_voice_limit_includes_release_and_clears_between_trials(self):
        def trigger(i, now):
            cue = Cue(i, tone(i).note, 70, 0.20)
            return self.feedback.schedule([cue], now, EMPTY, POINTS)[0]
        for i in range(1, 5):
            self.assertTrue(trigger(i, 0))
        self.assertTrue(trigger(1, 0.05))
        self.assertFalse(trigger(5, 0.21))
        self.assertTrue(trigger(5, 0.23))
        self.feedback.clear()
        self.assertFalse(self.feedback.frame(0.24, EMPTY, POINTS))
        self.assertTrue(trigger(6, 0.24))

    def test_pinch_preempts_oldest_brush_and_has_priority_over_new_brushes(self):
        brushes = [Cue(i, tone(i).note, 70, 0.14) for i in range(1, 6)]
        pinch = Cue(6, tone(6).note, 88, 0.26, "pinch")
        self.feedback.schedule(brushes[:2], 0, EMPTY, POINTS)
        self.feedback.schedule(brushes[2:4], 0.05, EMPTY, POINTS)
        accepted, interrupted = self.feedback.schedule([brushes[4], pinch], 0.1, HANDS, POINTS)
        self.assertEqual(accepted, [pinch])
        self.assertEqual(interrupted, [1])
        frame = self.feedback.frame(0.1, EMPTY, POINTS)
        self.assertEqual(set(frame), {2, 3, 4, 6})
