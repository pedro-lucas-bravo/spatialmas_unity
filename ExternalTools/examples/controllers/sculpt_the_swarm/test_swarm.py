import itertools
import math
import unittest

from swarm import COUNT, MAX_SPEED, Hand, Settings, Swarm


CENTER = (215.0, 1340.0, -370.0)  # deliberately away from the world origin


def hand(x, y=0, z=0, pinching=True):
    return Hand((CENTER[0] + x, CENTER[1] + y, CENTER[2] + z), pinching)


def advance(swarm, left=None, right=None, frames=60, dt=1/60, settings=Settings()):
    for _ in range(frames):
        swarm.step(dt, left, right, settings)


def centroid(swarm):
    return tuple(sum(axis) / COUNT for axis in zip(*swarm.positions))


def radius(swarm):
    center = centroid(swarm)
    return sum(math.dist(p, center) for p in swarm.positions) / COUNT


def extent(swarm, axis):
    projections = [sum(x*y for x, y in zip(p, axis)) for p in swarm.positions]
    return max(projections) - min(projections)


class SwarmTests(unittest.TestCase):
    def test_resting_cloud_moves_without_drifting_and_is_repeatable(self):
        a, b = Swarm(CENTER), Swarm(CENTER)
        initial = a.positions.copy()
        advance(a)
        advance(b)
        self.assertEqual(len(set(a.positions)), 40)
        self.assertEqual(a.positions, b.positions)
        self.assertLess(math.dist(centroid(a), CENTER), 5)
        self.assertGreater(max(map(math.dist, initial, a.positions)), 20)
        self.assertTrue(all(math.dist(p, CENTER) < 200 for p in a.positions))

    def test_open_hand_pushes_nearby_agents_away_and_spares_distant_agents(self):
        resting, touched = Swarm(CENTER), Swarm(CENTER)
        palm = hand(100, pinching=False)
        advance(resting, frames=10)
        advance(touched, right=palm, frames=10)
        changes = [math.dist(a, palm.position) - math.dist(b, palm.position)
                   for a, b in zip(touched.positions, resting.positions)]
        self.assertGreater(sum(d > 10 for d in changes), 3)
        self.assertGreater(sum(abs(d) < 1 for d in changes), 5)

    def test_pinch_gathers_drags_and_releases_without_teleporting(self):
        swarm = Swarm(CENTER)
        pinch = hand(-230, 150, 90)
        advance(swarm, left=pinch)
        self.assertLess(math.dist(centroid(swarm), pinch.position), 5)
        self.assertLess(radius(swarm), 85)
        minimum_gap = min(math.dist(a, b) for a, b in itertools.combinations(swarm.positions, 2))
        self.assertGreater(minimum_gap, 24)
        moved = hand(190, 80, 100)
        advance(swarm, left=moved, frames=3)
        self.assertGreater(math.dist(centroid(swarm), moved.position), 250)
        advance(swarm, left=moved)
        self.assertLess(math.dist(centroid(swarm), moved.position), 5)
        advance(swarm)  # no fresh hand sample
        self.assertLess(math.dist(centroid(swarm), CENTER), 5)
        self.assertGreater(radius(swarm), 110)

    def test_root_extends_open_hand_push_and_leaves_a_pinch_unchanged(self):
        tip = hand(290, pinching=False)
        open_hand = Hand(tip.position, False, CENTER)
        self.assertEqual(open_hand.closest_point(hand(95, 80).position), hand(95).position)
        self.assertEqual(open_hand.closest_point(hand(-60).position), CENTER)
        self.assertEqual(open_hand.closest_point(hand(310).position), tip.position)
        self.assertEqual(Hand(tip.position, True, CENTER).closest_point(CENTER), tip.position)
        baseline, extended = Swarm(CENTER), Swarm(CENTER)
        advance(baseline, left=tip, frames=14)
        advance(extended, left=open_hand, frames=14)
        self.assertGreater(radius(extended) - radius(baseline), 10)

    def test_stretch_in_3d_then_compress_and_drop_one_pinch(self):
        swarm = Swarm(CENTER)
        axis = (0, 0.6, 0.8)
        advance(swarm, hand(0, -180, -240), hand(0, 180, 240))
        self.assertGreater(extent(swarm, axis), 440)
        self.assertLess(extent(swarm, (1, 0, 0)), 170)
        advance(swarm, hand(0), hand(0))
        self.assertLess(extent(swarm, axis), 180)
        remaining = hand(150)
        advance(swarm, right=remaining)
        self.assertLess(math.dist(centroid(swarm), remaining.position), 5)

    def test_crossed_hands_and_delayed_frames_stay_bounded(self):
        swarm = Swarm(CENTER)
        settings = Settings(1.5, 1.5, 1.5, 0.5, 1.5)
        for x in (300, 180, 20, 0, -20, -180, -300) * 10:
            before = swarm.positions.copy()
            swarm.step(3.0, hand(x), hand(-x), settings)
            for a, b in zip(before, swarm.positions):
                self.assertLessEqual(math.dist(a, b), MAX_SPEED * 0.05 * settings.speed + 1e-6)
                self.assertLess(math.dist(b, CENTER), 450)
        before = swarm.positions.copy()
        for dt in (0, -1, math.nan, math.inf):
            swarm.step(dt, hand(200), None, settings)
        self.assertEqual(before, swarm.positions)

    def test_similar_response_at_different_update_rates(self):
        a, b = Swarm(CENTER), Swarm(CENTER)
        advance(a, hand(100), frames=5, dt=1/25)
        advance(b, hand(100), frames=24, dt=1/120)
        self.assertLess(math.dist(centroid(a), centroid(b)), 5)
        self.assertLess(abs(radius(a) - radius(b)), 5)

    def test_each_setting_changes_the_expected_part_of_motion(self):
        def response(control, frames, gesture, measure):
            results = []
            for value in (0.5, 1.5):
                swarm = Swarm(CENTER)
                advance(swarm, gesture, frames=frames, settings=Settings(**{control: value}))
                results.append(measure(swarm))
            return results[1] - results[0]

        def travel(swarm):
            return math.dist(centroid(swarm), CENTER)

        self.assertGreater(response("attraction", 8, hand(200), travel), 15)
        self.assertGreater(response("speed", 8, hand(200), travel), 40)
        self.assertLess(response("inertia", 4, hand(100), travel), -5)
        self.assertLess(response("cohesion", 60, None, radius), -10)
        self.assertGreater(response("separation", 60, hand(0), radius), 20)
        for invalid in (math.nan, math.inf, 0.49, 1.51):
            with self.assertRaises(ValueError):
                Settings(speed=invalid)


if __name__ == "__main__":
    unittest.main()
