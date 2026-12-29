"""Exercise the optional Companion mode without a display, headset or speakers."""

import io
import unittest
from contextlib import redirect_stderr
from unittest.mock import MagicMock, patch

from pythonosc.osc_packet import OscPacket

from mr_scene import SpatialMAS, _message


LOCAL = "127.0.0.1"
BRIDGE = (LOCAL, 7010)
SOCKET = (LOCAL, 43210)
HEAD = _message("/xr/user/pose", 0., 1500., 0., 0., 0., 0., 1.).dgram
READY = _message("/bridge/ready", 1, 1, 1, 0, 1).dgram


class CompanionTests(unittest.TestCase):
    def setUp(self):
        self.sock = MagicMock()
        self.sock.getsockname.return_value = SOCKET
        self.sock.__enter__.return_value = self.sock
        self.enter_patch("mr_scene.socket.socket", return_value=self.sock)
        self.clock = self.enter_patch("mr_scene.time.monotonic", return_value=10.)

    def enter_patch(self, name, **options):
        mocked = patch(name, **options)
        self.addCleanup(mocked.stop)
        return mocked.start()

    def sent(self):
        return [(msg.message.address, msg.message.params, call.args[1])
                for call in self.sock.sendto.call_args_list
                for msg in OscPacket(call.args[0]).messages]

    def test_direct_mode_keeps_existing_unity_handshake_and_reply_port_rules(self):
        scene = SpatialMAS(LOCAL)
        other = (LOCAL, 44000)
        self.sock.recvfrom.side_effect = [
            (_message("/test/alive/", *SOCKET, "OK").dgram, other),
            (HEAD, other),
        ]
        scene.connect()
        scene.close()
        self.assertEqual(self.sent(), [("/connect", list(SOCKET), (LOCAL, 6011))])

    def test_idle_score_review_renews_the_link_and_close_releases_it_once(self):
        scene = SpatialMAS(LOCAL, companion=True)
        self.sock.recvfrom.side_effect = [
            (_message("/bridge/ready", 1, 0, 0, 0, 0).dgram, (LOCAL, 7011)),
            (READY, BRIDGE), (HEAD, BRIDGE),
        ]
        scene.connect()
        for now in [14., 15., 16., 20., 25., 29.]:
            self.clock.return_value = now
            self.sock.recvfrom.side_effect = [(HEAD, BRIDGE), BlockingIOError()]
            scene.tick(now)
        scene.close()
        scene.close()
        self.assertEqual(self.sent(), [("/bridge/connect", [3], BRIDGE)]
                         + [("/bridge/ping", [], BRIDGE)] * 3
                         + [("/bridge/stop", [], BRIDGE)])

    def test_settings_are_only_reported_after_v2_registration(self):
        for version in (1, 2):
            self.sock.reset_mock()
            scene = SpatialMAS(LOCAL, companion=True)
            ready = _message("/bridge/ready", version, 1, 1, 0, 1)
            self.sock.recvfrom.side_effect = [(ready.dgram, BRIDGE), (HEAD, BRIDGE)]
            scene.connect()
            scene.describe(10.0, 80, "trial", 3, "Hands")
            scene.describe(10.2, 80, "trial", 3, "Hands")
            scene.close()
            reports = [args for address, args, dest in self.sent() if address == "/bridge/scenario"]
            self.assertEqual(len(reports), version - 1)
            if reports:
                self.assertEqual(reports[0][:3], [1, "Polyrhythms", "Trial"])
                self.assertIn("80 BPM", reports[0])

    def test_missing_permission_releases_the_link_before_scene_creation(self):
        for grants in [(0, 1, 0, 1), (1, 0, 1, 1), (1, 1, 0, 0)]:
            with self.subTest(grants=grants):
                self.sock.reset_mock()
                scene = SpatialMAS(LOCAL, companion=True)
                self.sock.recvfrom.side_effect = [
                    (_message("/bridge/ready", 1, *grants).dgram, BRIDGE)
                ]
                with self.assertRaisesRegex(RuntimeError, "Head pose, Hand positions and pinch, and Spatial audio"):
                    scene.connect()
                self.assertEqual([path for path, _, _ in self.sent()],
                                 ["/bridge/connect", "/bridge/stop"])
                self.sock.close.assert_called_once()

    def test_busy_scene_does_not_ping_and_removes_its_objects_before_release(self):
        scene = SpatialMAS(LOCAL, companion=True)
        self.sock.recvfrom.side_effect = [(READY, BRIDGE), (HEAD, BRIDGE)]
        scene.connect()
        scene.setup()
        self.clock.return_value = 14.
        scene.show_phase(.25, 14.)
        self.clock.return_value = 16.
        self.sock.recvfrom.side_effect = [(HEAD, BRIDGE), BlockingIOError()]
        scene.tick(16.)
        scene.close()
        sent = [path for path, _, _ in self.sent()]
        self.assertNotIn("/connect", sent)
        self.assertNotIn("/bridge/ping", sent)
        self.assertEqual(sent.count("/agents/remove/id"), 2)
        self.assertEqual(sent[-1], "/bridge/stop")

    def test_bridge_is_local_only(self):
        for host, port, reply in [("192.168.0.5", 7010, None), (LOCAL, 80, None),
                                  (LOCAL, 7010, "192.168.0.5")]:
            with self.assertRaises(ValueError):
                SpatialMAS(host, port, reply, companion=True)
        self.sock.sendto.assert_not_called()

    def test_v3_pauses_the_count_in_scoring_feedback_and_input_but_keeps_the_link_alive(self):
        try:
            from controller import Controller
        except ImportError as exc:
            if exc.name not in ("tkinter", "_tkinter"):
                raise
            self.skipTest("Tk unavailable")
        scene = SpatialMAS(LOCAL, companion=True)
        ready = _message("/bridge/ready", 3, 1, 1, 0, 1, 321, 1, 0)
        self.sock.recvfrom.side_effect = [(ready.dgram, BRIDGE), (HEAD, BRIDGE)]
        scene.connect()
        self.addCleanup(scene.close)
        scene.setup()
        mic = MagicMock(settle_seconds=0)
        # Run the actual pulse loop with a deterministic clock and no Tk display or microphone.
        with patch("controller.tk"), patch("controller.ttk"), patch("controller.Board"):
            app = Controller(MagicMock(), scene, "Bridge", clock=self.clock, microphone=mic)

        def tick(at, revision=None, paused=False, claps=()):
            self.sock.sendto.reset_mock()
            self.clock.return_value = at
            replies = [(HEAD, BRIDGE)]
            if revision:
                replies.append((_message("/bridge/pause", 321, revision, int(paused)).dgram, BRIDGE))
            self.sock.recvfrom.side_effect = replies + [BlockingIOError()]
            mic.poll.return_value = claps
            app.pulse()
            return self.sent()

        app.action_clicked()
        tick(10.0)
        packets = tick(10.02, 2, True)
        self.assertFalse(scene.playing)
        self.assertEqual(packets[-1], ("/bridge/paused", [321, 2, 1, 2, 0], BRIDGE))
        held = tick(19.0, claps=[18.5])
        self.assertIn("/bridge/ping", [address for address, *_ in held])
        self.assertIn("/bridge/scenario", [address for address, *_ in held])
        self.assertTrue(all(address.startswith("/bridge/") for address, *_ in held))
        self.assertIsNotNone(app.lead_clock)
        tick(20.02, 3)
        self.assertAlmostEqual(app.deadline, 22.0)
        tick(22.0, claps=[22.0])
        self.assertEqual(app.engine.state, "trial")
        tick(22.1, 4, True)
        tick(40.0, claps=[24.5, 39.5])
        tick(42.1, 5, claps=[42.0])
        tick(42.12, claps=[42.09])  # Late microphone callback from the hold.
        tick(42.5, claps=[42.5])
        self.assertEqual(app.claps, 2)
        self.assertAlmostEqual(app.engine.remaining(42.5), 19.5)
        tick(62.0)
        self.assertEqual(app.engine.state, "feedback")
        self.assertEqual((app.engine.scores[0].hits, app.engine.scores[0].taps), (2, 2))
        tick(63.0, 6, True)
        tick(67.0, 7)
        self.assertAlmostEqual(app.deadline, 70.0)
        self.assertIsNone(app.lead_clock)
        tick(70.0)
        self.assertIsNotNone(app.lead_clock)
        self.assertEqual(app.target, 3)

    def test_command_line_keeps_modes_separate(self):
        try:
            from controller import parse_args
        except ImportError as exc:
            if exc.name not in ("tkinter", "_tkinter"):
                raise
            self.skipTest("Tk unavailable")
        self.assertEqual(parse_args([]).port, 6011)
        self.assertEqual(parse_args(["--companion"]).port, 7010)
        self.assertEqual(parse_args(["--companion", "--port", "7012"]).port, 7012)
        for args in [["--host", LOCAL], ["--reply-ip", LOCAL], ["--preview"],
                     ["--visual-only"], ["--port", "99"]]:
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                parse_args(["--companion", *args])


if __name__ == "__main__":
    unittest.main()
