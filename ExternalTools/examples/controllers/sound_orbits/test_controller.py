import contextlib
import io
import math
import sys
import unittest
from unittest.mock import Mock, patch

from pythonosc.osc_packet import OscPacket

from controller import DURATION, GUIDES, Orbit, SPHERES, SoundOrbits, main, pulse
from companion_bridge import HOST, SYNTH, message

PEER = (HOST, 7010)
READY = message("/bridge/ready", 1, 1, 0, 0, 1)
HEAD = (0.0, 1550.0, 0.0, 0.0, 0.0, 0.0, 1.0)
POSE = message("/xr/user/pose", *HEAD)
VERTICAL = (*HEAD[:3], math.sqrt(0.5), 0.0, 0.0, math.sqrt(0.5))


class OrbitTests(unittest.TestCase):
    def test_pose_projection_and_full_turn(self):
        ring = Orbit.from_pose(HEAD)
        self.assertEqual(ring.center, (0, 1350, 700))
        self.assertEqual(ring.point(0, 0), (240, 1350, 700))
        self.assertLess(math.dist(ring.point(0, 0), ring.point(6, 0)), 1e-8)
        side = Orbit.from_pose((*HEAD[:3], 0, math.sqrt(0.5), 0, math.sqrt(0.5)))
        self.assertLess(math.dist(side.point(0, 0), (700, 1350, -240)), 1e-8)

    def test_unusable_initial_poses(self):
        for pose in [(), (math.nan, *HEAD[1:]), (False, *HEAD[1:]), (*HEAD[:-1], 0.1), VERTICAL]:
            self.assertIsNone(Orbit.from_pose(pose))

    def test_short_pulses_cycle_three_spheres(self):
        self.assertEqual([pulse(i / 2)[1] for i in range(24)], [1, 2, 3] * 8)
        self.assertEqual(pulse(0.1), (0, 1, 0.5))
        for t in (-0.01, 0.2, 0.49, 11.95, DURATION):
            self.assertIsNone(pulse(t))

    def test_offline_preview_cannot_open_a_socket(self):
        tk = Mock()
        with patch.dict(sys.modules, {"tkinter": tk}), \
                patch("companion_bridge.socket.socket") as socket:
            self.assertEqual(main(["--preview"]), 0)
            socket.assert_not_called()
            self.assertGreaterEqual(tk.Canvas.return_value.create_oval.call_count, 27)

    def test_interrupt_releases_the_bridge(self):
        link = Mock()
        link.tick.side_effect = KeyboardInterrupt
        with patch("controller.SoundOrbits", return_value=link), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main([]), 0)
        link.close.assert_called_once()


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.socket = Mock()
        self.socket.getsockname.return_value = (HOST, 48002)
        with patch("companion_bridge.socket.socket", return_value=self.socket):
            self.link = SoundOrbits(PEER[1])
        self.addCleanup(self.link.close)
        self.tick(0)
        self.assertEqual([m.address for m in self.sent()], ["/bridge/connect"])

    def tick(self, now, *events):
        self.socket.recvfrom.side_effect = [(item.dgram, PEER) for item in events] + [BlockingIOError()] * 2
        return self.link.tick(now)

    def sent(self):
        result = []
        for call in self.socket.sendto.call_args_list:
            data, destination = call.args
            self.assertEqual(destination, PEER)
            self.assertLessEqual(len(data), 1400)
            result.extend(item.message for item in OscPacket(data).messages)
        self.socket.sendto.reset_mock()
        return result

    def test_requires_head_and_audio_before_creating_objects(self):
        for grants in [(1, 1, 1, 1, 0), (1, 0, 1, 1, 1)]:
            with self.assertRaisesRegex(RuntimeError, "Head pose and Spatial audio"):
                self.tick(0.01, message("/bridge/ready", *grants), POSE)
        self.link.close()
        self.assertEqual([m.address for m in self.sent()], ["/bridge/stop"])

    def test_waits_for_a_fresh_usable_pose_then_times_out(self):
        self.tick(0.01, POSE, READY, message("/xr/user/pose", *VERTICAL))
        self.assertIsNone(self.link.orbit)
        with self.assertRaisesRegex(TimeoutError, "No usable head pose"):
            self.tick(3.2)
        self.assertEqual([m.address for m in self.sent()], ["/bridge/ping"])

    def test_groups_and_notes_stay_local_and_only_create_once(self):
        self.tick(0.05, READY, POSE)
        created = self.sent()
        groups = [m.params for m in created if m.address.endswith("/add/id")]
        self.assertEqual(groups, [[0, 0, 70, HOST, 48002, *SPHERES], [0, 0, 5, HOST, 48002, *GUIDES]])
        self.assertEqual([m.params for m in created if m.address == SYNTH + "note"], [[1, 0, 62, 72]])
        controls = {m.params[1]: m.params[2] for m in created if m.address == SYNTH + "param_val"}
        self.assertAlmostEqual(controls[16], 0.18)
        self.assertEqual(controls[85], 0)
        self.tick(0.15, message("/xr/user/pose", 500, *HEAD[1:]))
        self.assertEqual(self.link.orbit.center, (0, 1350, 700))
        packet = self.sent()
        self.assertEqual([m.address for m in packet], ["/world/agents/position/id", "/world/agents/radius/id"])
        self.assertAlmostEqual(packet[1].params[1], 77)
        self.tick(0.30)
        self.assertEqual([m.params for m in self.sent()[1:]], [[1, 0, 62, 0], [1, 16, 0.0], [1, 0, 0, "ffdf00"]])
        self.tick(0.56)
        self.assertEqual([m.params for m in self.sent() if m.address == SYNTH + "note"], [[2, 0, 65, 72]])
        self.link.close()
        self.link.close()
        self.assertEqual([m.address for m in self.sent()], [SYNTH + "note", SYNTH + "param_val", "/bridge/stop"])

    def test_remote_pause_stops_the_pulse_and_preserves_all_24_onsets(self):
        self.tick(0.0, message("/bridge/ready", 3, 1, 0, 0, 1, 700, 9, 0), POSE)
        self.tick(0.1, message("/bridge/pause", 700, 10, 1))
        packets = self.sent()
        self.assertEqual(packets[-1].params, [700, 10, 1, 2, 0])
        self.assertEqual(packets[-2].address, "/world/agents/radius/id")
        self.assertEqual(packets[-2].params[1:3], [0, 0])
        for step in range(2, 161):
            self.assertTrue(self.tick(step / 10, message("/bridge/pong"), POSE))
        self.assertTrue(all(m.address.startswith("/bridge/") for m in self.sent()))
        self.tick(16.1, message("/bridge/pause", 700, 11, 0))
        for step in range(162, 280):
            self.assertTrue(self.tick(step / 10, message("/bridge/pong"), POSE))
        self.assertFalse(self.tick(28.01))
        notes = [m.params[-1] for m in packets + self.sent() if m.address == SYNTH + "note"]
        self.assertEqual(notes, [72, 0] * 24)

    def test_stop_at_twelve_seconds_even_after_turning_head(self):
        self.tick(0.0, READY, POSE)
        for step in range(1, 120):
            self.assertTrue(self.tick(step / 10, message("/bridge/pong"), message("/xr/user/pose", *VERTICAL)))
        self.assertFalse(self.tick(12.0))
        notes = [m.params[-1] for m in self.sent() if m.address == SYNTH + "note"]
        self.assertEqual(notes, [72, 0] * 24)

    def test_loss_of_pose_and_bridge_stop_the_show(self):
        self.tick(0.01, READY, POSE)
        with self.assertRaisesRegex(TimeoutError, "pose lost"):
            self.tick(3.1)
        with self.assertRaisesRegex(TimeoutError, "stopped answering"):
            self.tick(3.6)
        self.link.close()
        self.assertEqual(self.sent()[-1].address, "/bridge/stop")


if __name__ == "__main__":
    unittest.main()
