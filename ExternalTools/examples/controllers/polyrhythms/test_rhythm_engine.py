import unittest

from rhythm_engine import LAYERS, TRIAL_SECONDS, RhythmEngine


class ClockTests(unittest.TestCase):
    def test_all_layers_share_downbeats_and_have_their_own_subdivisions(self):
        origin = 42325.23
        engine = RhythmEngine(origin)
        engine.set_tempo(120, origin)
        beats = []
        for ms in range(501):
            beats.extend(engine.tick(origin + ms / 1000))
        for layer in LAYERS:
            voice = [beat for beat in beats if beat.layer == layer]
            self.assertEqual([beat.index for beat in voice], list(range(layer)) + [0])
            for index, beat in enumerate(voice):
                self.assertAlmostEqual(beat.time, origin + index * 0.5 / layer)

    def test_live_tempo_change_preserves_phase_and_a_stall_drops_the_backlog(self):
        engine = RhythmEngine(1)
        engine.tick(1.25)
        engine.set_tempo(40, 1.25)
        self.assertAlmostEqual(engine.phase(1.25), 0.25)
        self.assertEqual(engine.tick(1.25), [])
        beats = engine.tick(4501.25)
        self.assertEqual(len(beats), 5)
        for beat in beats:
            self.assertLess(4501.25 - beat.time, 1.5 / beat.layer)
        self.assertEqual(engine.tick(4501.25), [])


class TrialTests(unittest.TestCase):
    def test_a_hold_preserves_phase_and_previous_taps_without_catch_up(self):
        engine = RhythmEngine(0)
        engine.start(1)
        engine.tick(1.0)
        engine.tap(1.0)
        phase = engine.phase(1.1)
        engine.delay(60.0)
        self.assertAlmostEqual(engine.phase(61.1), phase)
        self.assertEqual(engine.tick(61.1), [])
        self.assertAlmostEqual(engine.remaining(61.1), 19.9)
        self.assertTrue(engine.tap(61.5))
        engine.tick(81.0)
        self.assertEqual((engine.scores[0].hits, engine.scores[0].taps), (2, 2))

    def test_late_microphone_confirmation_uses_capture_time_and_stops_music_at_20s(self):
        engine = RhythmEngine(0, settle_seconds=0.12)
        engine.set_tempo(160, 0)
        engine.start(10)
        # At this tempo the last level-2 target is 19.875 s into the trial.
        self.assertEqual(engine.tick(30.01), [])
        self.assertTrue(engine.tap(29.90))
        self.assertFalse(engine.tap(30.01))
        self.assertEqual(engine.scores, [])
        self.assertEqual(engine.tick(30.13), [])
        self.assertEqual((engine.scores[0].hits, engine.scores[0].taps), (1, 1))

    def test_perfect_performance_on_all_five_levels_with_fractional_cycles(self):
        origin = 1521.12
        engine = RhythmEngine(origin)
        engine.set_tempo(80, origin)
        engine.start(origin)
        for layer, targets in zip(LAYERS, (54, 80, 107, 134, 160)):
            self.assertEqual(engine.level, layer)
            self.assertEqual(engine.state, "trial")
            self.assertEqual(engine.remaining(origin), 20)
            self.assertFalse(engine.tap(origin - 0.001))
            for index in range(targets):
                self.assertTrue(engine.tap(origin + index * 0.75 / layer))
            self.assertFalse(engine.tap(origin + TRIAL_SECONDS))
            self.assertEqual(engine.tick(origin + TRIAL_SECONDS), [])
            score = engine.scores[-1]
            self.assertEqual((score.percent, score.hits, score.misses, score.extras),
                             (100, targets, 0, 0))
            self.assertAlmostEqual(score.mean_abs_ms, 0)
            self.assertAlmostEqual(score.mean_offset_ms, 0)
            engine.tick(origin + TRIAL_SECONDS + 1)
            self.assertEqual(len(engine.scores), layer - 1)
            if layer < 6:
                self.assertEqual(engine.state, "feedback")
                origin += 24.0
                engine.advance(origin)
        self.assertEqual(engine.state, "complete")

    def test_one_match_per_target_and_hesitant_and_extra_taps_reduce_score(self):
        engine = RhythmEngine(0)
        engine.start(10)
        for tap in (0.04, 0.01, 0.46, 0.75):
            engine.tap(10 + tap)
        engine.tick(30)
        score = engine.scores[0]
        self.assertEqual((score.hits, score.misses, score.extras, score.taps), (2, 38, 2, 4))
        self.assertAlmostEqual(score.mean_offset_ms, -15)
        self.assertAlmostEqual(score.mean_abs_ms, 25)
        self.assertAlmostEqual(score.percent, 200 * 2 / 44)

    def test_fastest_level_has_separate_windows_and_default_no_tap_score(self):
        engine = RhythmEngine(0)
        engine.set_tempo(160, 0)
        engine.start(0)
        for layer in LAYERS[:-1]:
            engine.tick(layer * 20)
            self.assertEqual(engine.scores[-1].percent, 0)
            self.assertIsNone(engine.scores[-1].mean_abs_ms)
            engine.advance(layer * 20)
        self.assertEqual(engine.window_ms, 28.125)
        engine.tap(100 + 0.03125)  # Half-way between adjacent targets
        engine.tick(120)
        self.assertEqual(engine.scores[-1].targets, 320)
        self.assertEqual(engine.scores[-1].hits, 0)
        self.assertEqual(engine.scores[-1].extras, 1)


if __name__ == "__main__":
    unittest.main()
