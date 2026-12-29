import unittest
from unittest.mock import Mock, patch

from bridge import HOST, IDS, REST, Bridge
from companion_bridge import message as _message
from controller import Controller, main
from feedback import Condition, light
from pythonosc.osc_packet import OscPacket
from sound import Cue, tone
from test_tracking import sample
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

    def datagrams(self):
        packets = []
        for call in self.sock.sendto.call_args_list:
            data, dest = call.args
            self.assertEqual(dest, PEER)
            self.assertLessEqual(len(data), 1400)
            packets.append([item.message for item in OscPacket(data).messages])
        self.sock.sendto.reset_mock()
        return packets

    def sent(self):
        return [m for packet in self.datagrams() for m in packet]

    def assert_restored(self, messages, expected):
        cores, halos = [], []
        for msg in messages:
            if msg.address == "/agents/color/id":
                for i, color in zip(msg.params[::2], msg.params[1::2]):
                    self.assertEqual(color, REST[i].core)
                    cores.append(i)
            elif msg.address == "/world/agents/radius/id":
                for j in range(0, len(msg.params), 4):
                    i, radius, alpha, tint = msg.params[j:j+4]
                    self.assertEqual(tint, REST[i].core)
                    self.assertEqual(radius, 16.0)
                    self.assertAlmostEqual(alpha, 0.12)
                    halos.append(i)
            else:
                self.fail(f"Unexpected reset command {msg.address}")
        self.assertCountEqual(cores, list(expected) * 2)
        self.assertCountEqual(halos, cores)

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
        self.assertEqual([(m.address, m.params) for m in self.sent()], [("/bridge/connect", [3])])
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
        tick = self.sent()
        self.assertCountEqual([m.address for m in tick],
                              ["/world/agents/position/id", "/agents/color/id", "/world/agents/radius/id"])
        move, = [m for m in tick if m.address == "/world/agents/position/id"]
        self.assertEqual(move.params[::4], ids)
        halo, = [m for m in tick if m.address == "/world/agents/radius/id"]
        self.assertGreater(max(halo.params[1::4]), 16.0)
        self.tick(0.19)
        self.tick(0.27)
        self.assertEqual([i for m in self.sent() if m.address == "/world/agents/add/id"
                          for i in m.params[5:]], ids)
        self.tick(0.38)
        self.tick(0.49)
        self.assertNotIn("/world/agents/add/id", [m.address for m in self.sent()])

    def test_v2_settings_report_changes_and_repeats_without_inventing_a_new_revision(self):
        self.tick(0.01, _message("/bridge/ready", 2, 1, 1, 1, 1),
                  _message("/xr/user/pose", *HEAD), _message(LEFT, *sample(1)))
        def reports():
            return [m.params for m in self.sent() if m.address == "/bridge/scenario"]
        first, = reports()
        self.assertEqual(first[:3], [1, "Sculpt the Swarm", "Motion + audiovisual"])
        self.controller.select_condition(Condition.VISUAL)
        self.controller.volume = 0.35
        self.tick(0.04)
        self.assertFalse(reports())
        self.tick(0.12)
        changed, = reports()
        self.assertEqual(changed[:3], [2, "Sculpt the Swarm", "Motion + visual"])
        params = dict(zip(changed[3::2], changed[4::2]))
        self.assertEqual(params["Volume"], "35%")
        self.assertEqual(params["Speed"], "1.00×")
        self.tick(2.2)
        self.assertEqual(reports(), [changed])

    def test_v1_fallback_does_not_send_controller_metadata(self):
        self.tick(0.51)
        self.tick(1.02)
        self.assertEqual([m.params for m in self.sent()], [[3], [2], [1]])
        self.tick(1.05, _message("/bridge/ready", *READY),
                  _message("/xr/user/pose", *HEAD), _message(LEFT, *sample(1)))
        self.assertFalse(any(m.address == "/bridge/scenario" for m in self.sent()))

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
        for reply in ((3, 1, 1, 1, 1), (1, 1, 1), (1, 1, 0, 2, 0)):
            with self.assertRaisesRegex(RuntimeError, "Unsupported"):
                self.tick(0.02, _message("/bridge/ready", *reply))
        self.assertFalse(self.bridge.linked)
        self.start()
        with self.assertRaisesRegex(RuntimeError, "rejected"):
            self.tick(0.04, _message("/error", "/bridge", "Unknown command"))

    def test_remote_pause_clears_cues_before_ack_and_excludes_time_in_all_conditions(self):
        for condition in Condition:
            with self.subTest(condition=condition):
                self.sock.sendto.reset_mock()
                with patch("companion_bridge.socket.socket", return_value=self.sock):
                    self.bridge = Bridge(PEER[1])
                self.controller = Controller(self.bridge, condition)
                self.tick(0.0, _message("/bridge/ready", 3, 1, 1, 1, 1, 8080, 4, 0),
                          _message("/xr/user/pose", *HEAD), _message(LEFT, *sample(1)))
                self.sent()
                pause = _message("/bridge/pause", 8080, 5, 1)
                self.tick(0.05, pause)
                stopped = self.sent()
                self.assertEqual(stopped[-1].address, "/bridge/paused")
                self.assertEqual(stopped[-1].params, [8080, 5, 1, 2, 0])
                self.assertFalse(self.controller.lights)
                self.assertFalse(self.controller.audible)
                original = self.controller.swarm.positions.copy()
                self.tick(0.10, pause, _message("/bridge/pause", 8080, 4, 0),
                          _message("/bridge/pause", 999, 6, 0))
                replies = self.sent()
                self.assertEqual([m.address for m in replies], ["/bridge/scenario", "/bridge/paused"])
                self.assertIn("Paused", replies[0].params)
                self.assertEqual(replies[1].params, [8080, 5, 1, 3, 0])
                for step in range(1, 71):
                    self.tick(0.10 + step / 10, _message("/bridge/pong"), _message(LEFT, *sample(step + 1)))
                self.assertAlmostEqual(self.controller.motion_now, 0.05)
                self.assertEqual(self.controller.swarm.positions, original)
                self.assertTrue(all(m.address.startswith("/bridge/") for m in self.sent()))
                self.tick(7.15, _message("/bridge/pause", 8080, 6, 0), _message(LEFT, *sample(72)))
                self.assertAlmostEqual(self.controller.motion_now, 0.05)
                self.assertFalse(self.controller.paused)
                self.assertEqual(self.controller.swarm.positions, original)
                self.assertFalse(any(m.address.endswith("/note") for m in self.sent()))
                self.bridge.close()

    def test_initial_pause_waits_for_resume_and_preserves_a_local_hold(self):
        self.tick(0.01, _message("/bridge/ready", 3, 1, 1, 1, 1, 77, 10, 1),
                  _message("/xr/user/pose", *HEAD), _message(LEFT, *sample(1)))
        self.assertIsNone(self.controller.swarm)
        self.assertEqual(self.sent()[-1].params, [77, 10, 1, 1, 0])
        self.tick(0.05, _message("/bridge/pause", 77, 11, 0))
        self.assertIsNotNone(self.controller.swarm)
        self.sent()
        self.controller.local_paused = True
        self.tick(0.08)
        self.assertEqual(self.sent()[-1].params, [77, 11, 0, 3, 1])
        self.tick(0.10, _message("/bridge/pause", 77, 12, 1))
        self.tick(0.14, _message("/bridge/pause", 77, 13, 0))
        self.assertTrue(self.controller.paused)
        self.assertEqual(self.sent()[-1].params, [77, 13, 0, 5, 1])
        self.controller.local_paused = False
        self.tick(0.18)
        self.assertFalse(self.controller.paused)
        self.assertIn([77, 13, 0, 6, 0], [m.params for m in self.sent()])

    def test_old_bridges_never_grant_remote_pause(self):
        self.start()
        self.sent()
        self.tick(0.08, _message("/bridge/pause", 77, 10, 1))
        self.assertFalse(self.controller.paused)
        self.assertNotIn("/bridge/paused", [m.address for m in self.sent()])

    def test_pause_stops_motion_but_not_heartbeat_and_no_silent_reconnect(self):
        self.start()
        self.controller.local_paused = True
        self.tick(0.25)  # one-time setup redundancy
        self.sent()
        initial = self.controller.swarm.positions.copy()
        self.tick(1.1)
        self.assertEqual([m.address for m in self.sent()], ["/bridge/ping"])
        self.assertFalse(self.controller.recenter(1.1))
        self.assertEqual(initial, self.controller.swarm.positions)
        self.tick(1.12, _message("/bridge/pong"))
        self.controller.local_paused = False
        self.tick(1.15)
        self.assertEqual(initial, self.controller.swarm.positions)
        self.tick(1.17)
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

    def test_laptop_stall_keeps_versioned_pause_but_discards_pose_backlog(self):
        self.tick(0.01, _message("/bridge/ready", 3, 1, 1, 1, 1, 77, 10, 0),
                  _message("/xr/user/pose", *HEAD), _message(LEFT, *sample(1)))
        self.sent()
        self.sock.recvfrom.side_effect = [
            (_message(LEFT, *sample(2)).dgram, PEER),
            (_message("/bridge/pause", 77, 11, 1).dgram, PEER),
            (_message("/bridge/pause", 77, 12, 0).dgram, (HOST, 9090)),
            BlockingIOError(), BlockingIOError(),
        ]
        self.controller.tick(1.0)
        self.assertEqual(self.controller.hands, (None, None))
        self.assertTrue(self.controller.paused)
        self.assertEqual(self.sent()[-1].params, [77, 11, 1, 2, 0])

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
        self.assertEqual(self.controller.condition, Condition.VISUAL)
        self.assertFalse(self.controller.select_condition(Condition.SOUND))
        self.assertFalse(self.controller.select_condition(Condition.AUDIOVISUAL))
        self.assertEqual(self.controller.condition, Condition.VISUAL)
        self.tick(0.04, _message(POSE, 0, 80, 1250, 405, 1), _message(LEFT, *sample(2)))
        self.assertIsNone(self.controller.hands[0].root)
        self.controller.test_sound(0.06)
        self.bridge.play(Cue(1, 60, 70, 0.2), 1.0, 0.06)
        self.bridge.close()
        self.assertFalse(any(m.address.startswith("/agents/audio/") for m in self.sent()))

    def test_explicit_sound_condition_fails_before_setup_without_permission(self):
        for condition in (Condition.SOUND, Condition.AUDIOVISUAL):
            self.controller = Controller(self.bridge, condition)
            with self.assertRaisesRegex(RuntimeError, "Spatial audio"):
                self.tick(0.02, _message("/bridge/ready", *READY),
                          _message("/xr/user/pose", *HEAD), _message(LEFT, *sample(1)))
            self.assertIsNone(self.controller.swarm)
        self.assertEqual([m.address for m in self.sent()], ["/bridge/connect"])

    def test_four_trials_share_the_same_motion_and_matching_feedback_channels(self):
        tracks, sounds, lights = {}, {}, {}
        self.sent()
        for mode in Condition:
            with self.subTest(mode=mode):
                with patch("companion_bridge.socket.socket", return_value=self.sock):
                    self.bridge = Bridge(PEER[1])
                self.addCleanup(self.bridge.close)
                self.controller = Controller(self.bridge, mode)
                self.tick(0, _message("/bridge/ready", 1, 1, 1, 1, 1),
                          _message("/xr/user/pose", *HEAD), _message(LEFT, *sample(1, 80, -400)))
                self.sent()  # Static colours and halos are present in all four conditions.
                tracks[mode], sounds[mode], lights[mode] = [], [], []
                for n, (gap, x) in enumerate([(20, -110), (20, -100), (20, -60), (80, -60)], 2):
                    self.tick((n-1) * 0.04, _message(LEFT, *sample(n, gap, x)))
                    lights[mode].append(self.controller.lights.copy())
                    for messages in self.datagrams():
                        for msg in messages:
                            if msg.address == "/world/agents/position/id":
                                tracks[mode].append(msg.params)
                            elif msg.address.startswith("/agents/audio/"):
                                self.assertTrue(mode.audio)
                                sounds[mode].append((msg.address, msg.params))
                            else:
                                self.assertTrue(mode.visual)
                                self.assertIn(msg.address, ("/agents/color/id", "/world/agents/radius/id"))
                        if messages[-1].address.endswith("/note"):
                            self.assert_onset(messages, mode.visual)
                self.assertEqual(len(tracks[mode]), 4)
                self.assertEqual(bool(sounds[mode]), mode.audio)
                self.assertEqual(any(lights[mode]), mode.visual)
        for track in tracks.values():
            self.assertEqual(track, tracks[Condition.MOTION])
        self.assertEqual(sounds[Condition.SOUND], sounds[Condition.AUDIOVISUAL])
        self.assertEqual(lights[Condition.VISUAL], lights[Condition.AUDIOVISUAL])

    def assert_onset(self, messages, visual):
        agent, channel, note, velocity = messages[-1].params
        self.assertEqual(channel, 0)
        self.assertGreater(velocity, 0)
        voice = tone(agent)
        self.assertEqual(note % 12, voice.note % 12)
        controls = {m.params[1]: m.params[2] for m in messages if m.address.endswith("/param_val")}
        self.assertEqual(controls[93], voice.cutoff)
        self.assertAlmostEqual(controls[16], 0.09)
        self.assertEqual(controls[1], 3.0 if velocity == 88 else voice.waveform)
        if visual:
            core, halo = messages[-3:-1]
            value = light(agent, velocity / 100)
            self.assertEqual(core.address, "/agents/color/id")
            self.assertEqual(core.params, [agent, value.core])
            self.assertEqual(halo.address, "/world/agents/radius/id")
            self.assertEqual(halo.params[::3], [agent, voice.color])
            self.assertAlmostEqual(halo.params[1], value.radius, places=4)
            self.assertAlmostEqual(halo.params[2], value.alpha)

    def test_switch_resets_before_new_trial_and_does_not_replay_a_held_pinch(self):
        self.tick(0.01, _message("/bridge/ready", 1, 1, 1, 1, 1),
                  _message("/xr/user/pose", *HEAD), _message(LEFT, *sample(1)))
        self.assertEqual(self.controller.condition, Condition.AUDIOVISUAL)
        self.sent()
        active = list(self.controller.lights)
        self.assertTrue(active)
        self.assertTrue(self.controller.select_condition(Condition.MOTION))
        reset = self.sent()
        self.assertEqual(reset[0].params[-1], 0)
        self.assertEqual(reset[1].params[1:], [16, 0.0])
        self.assert_restored(reset[2:], active)
        self.controller.test_sound(0.02)
        self.tick(0.05, _message(LEFT, *sample(2)))
        self.assertEqual([m.address for m in self.sent()], ["/world/agents/position/id"])
        self.assertTrue(self.controller.select_condition(Condition.SOUND))
        self.tick(0.09, _message(LEFT, *sample(3)))
        self.assertEqual([m.address for m in self.sent()], ["/world/agents/position/id"])
        self.tick(0.13, _message(LEFT, *sample(4, 80)))
        self.assertEqual([m.params[-1] for m in self.sent() if m.address.endswith("/note")], [54])

    def test_missing_tips_do_not_create_a_release_when_tracking_returns_open(self):
        self.tick(0.01, _message("/bridge/ready", 1, 1, 1, 1, 1),
                  _message("/xr/user/pose", *HEAD), _message(LEFT, *sample(1)))
        self.sent()
        invalid = sample(2)
        invalid[9] = 0
        self.tick(0.05, _message(LEFT, *invalid), _message(LEFT, *sample(3, 80, -300)))
        self.assertFalse(self.controller.hands[0].pinching)
        self.assertFalse(any(m.address.endswith("/note") for m in self.sent()))

    def test_large_visual_frames_are_bounded_and_unchanged_frames_are_quiet(self):
        self.start()
        self.sent()
        values = {i: light(i, 0.90) for i in IDS}
        self.bridge.show(values)
        batch = self.datagrams()
        self.assertEqual(len(batch), 2)
        self.assertEqual([i for packet in batch for i in packet[0].params[::2]], list(IDS))
        self.bridge.show(values)
        self.assertFalse(self.sent())
        self.bridge.clear_lights()
        self.assert_restored(self.sent(), IDS)

    def test_interrupt_sends_note_off_before_replacing_a_voice(self):
        self.tick(0.01, _message("/bridge/ready", 1, 1, 1, 1, 1),
                  _message("/xr/user/pose", *HEAD), _message(LEFT, *sample(1, 80, -400)))
        self.sent()
        self.controller._respond([Cue(i, tone(i).note, 80, 0.14) for i in range(1, 5)], 0.02)
        self.controller._respond([Cue(5, tone(5).note, 88, 0.26, "pinch")], 0.04)
        events = [(m.params[0], m.params[-1]) for m in self.sent() if m.address.endswith("/note")]
        self.assertEqual(events, [(1, 80), (2, 80), (3, 80), (4, 80), (1, 0), (5, 88)])
        self.assertNotIn(1, self.controller.lights)
        self.assertIn(5, self.controller.lights)

    def test_recenter_releases_a_voice_without_replaying_the_held_hand(self):
        self.tick(0.01, _message("/bridge/ready", 1, 1, 1, 1, 1),
                  _message("/xr/user/pose", *HEAD), _message(LEFT, *sample(1)))
        self.sent()
        self.assertTrue(self.controller.recenter(0.04))
        self.assertFalse(self.controller.lights)
        self.tick(0.08, _message(LEFT, *sample(2)))
        self.assertEqual([m.params[-1] for m in self.sent() if m.address.endswith("/note")], [0])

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
        active = list(self.controller.lights)
        self.controller.local_paused = True
        self.tick(0.04)
        stopped = self.sent()
        self.assertEqual([m.params for m in stopped[:2]], [[agent, 0, note, 0], [agent, 16, 0.0]])
        self.assert_restored(stopped[2:], active)
        self.assertFalse(self.controller.lights)
        self.controller.local_paused = False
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
