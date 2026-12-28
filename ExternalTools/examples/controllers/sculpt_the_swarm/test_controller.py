import unittest
from unittest.mock import Mock, patch

from pythonosc.osc_packet import OscPacket

from bridge import Bridge, HOST, IDS
from companion_bridge import message as _message
from controller import Controller, main
from test_tracking import sample
from sound import Cue
from tracking import LEFT, POSE, RIGHT


PEER = (HOST, 7077)
HEAD = (0.0, 1550.0, 0.0, 0.0, 0.0, 0.0, 1.0)
READY = (1, 1, 0, 1, 0)


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.sock = Mock()
        self.sock.getsockname.return_value = (HOST, 40701)
        with patch("companion_bridge.socket.socket", return_value=self.sock):
            self.bridge = Bridge(PEER[1])
        self.addCleanup(self.bridge.close)
        self.controller = Controller(self.bridge)
        self.tick(0)

    def tick(self, now, *packets):
        self.sock.recvfrom.side_effect = [(packet.dgram, PEER) for packet in packets] + [BlockingIOError()] * 2
        self.controller.tick(now)

    def sent(self):
        packets = []
        for call in self.sock.sendto.call_args_list:
            data, dest = call.args
            self.assertEqual(dest, PEER)
            self.assertLessEqual(len(data), 1400)
            packets.extend(item.message for item in OscPacket(data).messages)
        self.sock.sendto.reset_mock()
        return packets

    def start(self):
        self.tick(0.02, _message("/bridge/ready", *READY),
                  _message("/xr/user/pose", *HEAD), _message(LEFT, *sample(1)))
        self.assertTrue(self.controller.swarm)

    def test_scoped_handshake_grants_and_pose_gate(self):
        self.sock.bind.assert_called_once_with((HOST, 0))
        self.tick(0.01, _message("/xr/user/pose", *HEAD), _message(RIGHT, *sample(1)))
        self.tick(0.02, _message("/bridge/ready", *READY))
        self.tick(0.04, _message("/xr/user/pose", *HEAD))
        self.assertIsNone(self.controller.swarm)
        self.assertEqual([(m.address, m.params) for m in self.sent()], [("/bridge/connect", [1])])
        self.tick(0.06, _message(RIGHT, *sample(2)))
        self.assertEqual(self.controller.frame.center, (0, 1360, 480))
        scene = self.sent()
        ids = []
        for msg in scene:
            if msg.address == "/world/agents/add/id":
                self.assertEqual(msg.params[:5], [0, 0, 20.0, HOST, 40701])
                ids.extend(msg.params[5:])
            else:
                self.assertIn(msg.address, ("/world/agents/position/id", "/agents/color/id",
                                            "/world/agents/radius/id"))
        self.assertEqual(ids, list(IDS))
        self.tick(0.08)
        move, = self.sent()
        self.assertEqual(move.address, "/world/agents/position/id")
        self.assertEqual(move.params[::4], ids)
        self.tick(0.19)
        self.tick(0.27)
        self.assertEqual([i for m in self.sent() if m.address == "/world/agents/add/id"
                          for i in m.params[5:]], ids)
        self.tick(0.38)
        self.tick(0.49)
        self.assertNotIn("/world/agents/add/id", [m.address for m in self.sent()])

    def test_no_direct_registration_or_fallback_on_wrong_port(self):
        self.sock.recvfrom.side_effect = [(_message("/bridge/ready", *READY).dgram, (HOST, 6011)),
                                          (b"invalid", PEER), BlockingIOError()]
        self.bridge.poll(0.6)
        self.assertFalse(self.bridge.linked)
        self.sock.recvfrom.side_effect = [BlockingIOError()]
        with self.assertRaises(TimeoutError):
            self.bridge.poll(6.1)
        self.bridge.close()
        self.assertEqual([m.address for m in self.sent()], ["/bridge/connect"] * 2)
        for port in (-1, 1023, 65536):
            with self.assertRaises(ValueError):
                Bridge(port)

    def test_missing_grants_exit_before_creating_anything(self):
        for grants in ((1, 0, 1, 1, 0), (1, 1, 1, 0, 1)):
            with self.assertRaisesRegex(RuntimeError, "Head pose and Detailed hand joints"):
                self.tick(0.03, _message("/bridge/ready", *grants))
        self.bridge.close()
        self.bridge.close()
        self.assertEqual([m.address for m in self.sent()], ["/bridge/connect", "/bridge/stop"])

    def test_invalid_protocol_and_explicit_rejection(self):
        for reply in ((2, 1, 1, 1, 1), (1, 1, 1), (1, 1, 0, 2, 0)):
            with self.assertRaisesRegex(RuntimeError, "Unsupported"):
                self.tick(0.02, _message("/bridge/ready", *reply))
        self.assertFalse(self.bridge.linked)
        self.start()
        with self.assertRaisesRegex(RuntimeError, "rejected"):
            self.tick(0.04, _message("/error", "/bridge", "Unknown command"))

    def test_pause_stops_motion_but_not_heartbeat_and_no_silent_reconnect(self):
        self.start()
        self.controller.paused = True
        self.tick(0.25)  # one-time setup redundancy
        self.sent()
        initial = self.controller.swarm.positions.copy()
        self.tick(1.1)
        self.assertEqual([m.address for m in self.sent()], ["/bridge/ping"])
        self.assertFalse(self.controller.recenter(1.1))
        self.assertEqual(initial, self.controller.swarm.positions)
        self.tick(1.12, _message("/bridge/pong"))
        self.controller.paused = False
        self.tick(1.15)
        self.assertNotEqual(initial, self.controller.swarm.positions)
        self.assertEqual(self.controller.hands, (None, None))
        self.tick(4.0)
        with self.assertRaises(TimeoutError):
            self.tick(4.7)
        self.assertNotIn("/bridge/connect", [m.address for m in self.sent()])

    def test_anchor_is_fixed_until_explicit_fresh_recenter(self):
        self.start()
        self.tick(0.07, _message("/xr/user/pose", 220.0, *HEAD[1:]))
        self.assertEqual(self.controller.swarm.center, (0, 1360, 480))
        self.assertTrue(self.controller.recenter(0.08))
        self.assertEqual(self.controller.swarm.center, (220, 1360, 480))
        self.assertFalse(self.controller.recenter(0.3))

    def test_laptop_stall_discards_queued_input_and_releases_pinch(self):
        self.start()
        self.sock.recvfrom.side_effect = [(_message(LEFT, *sample(2)).dgram, PEER),
                                          BlockingIOError(), BlockingIOError()]
        self.controller.tick(1.0)
        self.assertEqual(self.controller.hands, (None, None))
        self.assertIn("stale", self.controller.status)

    def test_keyboard_interrupt_closes_even_on_headless_path(self):
        with patch("controller.Bridge", return_value=self.bridge), \
                patch("controller.run_headless", side_effect=KeyboardInterrupt):
            self.start()
            self.assertEqual(main(["--headless"]), 0)
        self.sock.close.assert_called_once()
        self.assertEqual(self.sent()[-1].address, "/bridge/stop")

    def test_optional_grants_are_independent_and_default_to_no_sound(self):
        self.start()
        self.tick(0.04, _message(POSE, 0, 80, 1250, 405, 1), _message(LEFT, *sample(2)))
        self.assertIsNone(self.controller.hands[0].root)
        self.controller.test_sound(0.06)
        self.bridge.play(Cue(1, 60, 70, 0.2), 1.0, 0.06)
        self.bridge.close()
        self.assertFalse(any(m.address.startswith("/agents/audio/") for m in self.sent()))

    def test_full_access_fuses_pose_and_joints_and_cuts_audio_on_pause(self):
        self.tick(0.01, _message("/bridge/ready", 1, 1, 1, 1, 1),
                  _message("/xr/user/pose", *HEAD), _message(POSE, 0, 70, 1210, 405, 1),
                  _message(LEFT, *sample(1, 35)))
        self.assertEqual(self.controller.hands[0].root, (70, 1210, 405))
        self.assertTrue(self.controller.hands[0].pinching)
        packets = self.sent()
        commands = [m for m in packets if m.address.startswith("/agents/audio/")]
        self.assertEqual(commands[-1].address, "/agents/audio/synth/note")
        agent, _, note, velocity = commands[-1].params
        self.assertIn(agent, IDS)
        self.assertGreater(velocity, 0)
        params = {m.params[1]: m.params[2] for m in commands[:-1]}
        self.assertEqual(params[85], 0)
        self.assertAlmostEqual(params[16], 0.09)
        self.assertFalse(any(m.address.endswith(("/mute", "/add/id")) for m in commands))
        self.controller.paused = True
        self.tick(0.04)
        self.assertEqual([m.params for m in self.sent()], [[agent, 0, note, 0], [agent, 16, 0.0]])
        self.controller.paused = False
        self.tick(0.07)
        self.assertFalse(any(m.address.startswith("/agents/audio/") for m in self.sent()))
        self.controller.test_sound(0.08)
        self.controller.muted = True
        self.tick(0.10)
        cues = [m.params[-1] for m in self.sent() if m.address.endswith("/note")]
        self.assertEqual(cues, [80, 0])

    def test_audio_only_extra_grant_caps_voices_and_releases_on_timeout_and_close(self):
        self.tick(0.02, _message("/bridge/ready", 1, 1, 0, 1, 1),
                  _message("/xr/user/pose", *HEAD), _message(LEFT, *sample(1, 80)))
        self.assertFalse(self.bridge.basic_hands)
        self.sent()
        for agent in range(1, 10):
            self.bridge.play(Cue(agent, 60, 70, 0.12), 0.3, 0.03)
        self.assertEqual(len([m for m in self.sent() if m.address.endswith("/note")]), 4)
        self.tick(0.13)
        self.tick(0.19)
        self.assertEqual([m.params[3] for m in self.sent() if m.address.endswith("/note")], [0]*4)
        self.controller.test_sound(0.2)
        self.bridge.close()
        ending = self.sent()
        self.assertEqual(ending[-1].address, "/bridge/stop")
        self.assertEqual([m.params[3] for m in ending if m.address.endswith("/note")], [80, 0])
