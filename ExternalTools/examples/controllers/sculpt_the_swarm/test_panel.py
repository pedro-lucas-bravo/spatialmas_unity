"""Run Tk controls on a withdrawn window where a display is available."""

import time
import unittest
from unittest.mock import Mock

from bridge import REST
from companion_bridge import PauseControl
from controller import Controller
from feedback import Condition
from swarm import Settings
from test_tracking import sample
from tracking import LEFT, Tracking


class PanelTests(unittest.TestCase):
    def setUp(self):
        try:
            import tkinter as tk
        except ImportError:
            self.skipTest("Tk is optional for headless runs")
        try:
            self.root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(str(error))
        self.root.withdraw()
        self.addCleanup(self.root.destroy)

    def test_live_controls_and_preview(self):
        from panel import Panel

        bridge = Mock(linked=True, pause=PauseControl(), audio=False, destination=("127.0.0.1", 7010), tracking=Tracking())
        c = Controller(bridge)
        ui = Panel(self.root, c)
        self.assertEqual(ui.pause["state"], "disabled")
        now = time.monotonic()
        bridge.tracking.observe("/xr/user/pose", (0, 1500, 0, 0, 0, 0, 1), now)
        bridge.tracking.observe(LEFT, sample(1), now)
        c.tick(now)
        ui.render(now)
        self.assertEqual(ui.center["state"], "normal")
        self.assertEqual(ui.level["text"], "Not granted")
        self.assertEqual(ui.play["state"], "disabled")
        self.assertEqual(ui.selection.get(), "visual")
        self.assertEqual(list(ui.choices), list(Condition))
        for condition, choice in ui.choices.items():
            self.assertEqual(choice.instate(["disabled"]), condition.audio)
        bridge.audio = True
        ui.render(now)
        self.assertEqual(ui.selection.get(), "audiovisual")
        ui.volume.set(20)
        ui.play.invoke()
        self.assertEqual(bridge.play.call_args.args[1], 0.20)
        ui.mute.invoke()
        ui.render(now)
        self.assertTrue(c.muted)
        self.assertEqual(ui.play["state"], "disabled")
        ui.mute.invoke()
        self.assertFalse(c.muted)
        self.assertEqual(len(ui.dots), 40)
        self.assertEqual(ui.canvas.itemcget(ui.rings[0], "state"), "normal")
        self.assertEqual(ui.canvas.itemcget(ui.rings[1], "state"), "hidden")
        for name, slider in ui.sliders.items():
            slider.set(1.25)
            self.assertEqual(getattr(c.settings, name), 1.25)
        ui.reset()
        self.assertEqual(c.settings, Settings())
        ui.pause.invoke()
        ui.render(now)
        self.assertTrue(c.paused)
        self.assertEqual(ui.center["state"], "disabled")
        bridge.pause.requested = True
        ui.render(now)
        self.assertEqual(ui.pause["state"], "disabled")
        ui.pause.invoke()
        bridge.pause.requested = False
        ui.render(now)
        self.assertTrue(c.local_paused)
        ui.pause.invoke()
        self.assertFalse(c.paused)
        c.tick(now + 0.2)
        ui.render(now + 0.2)
        self.assertEqual(ui.canvas.itemcget(ui.rings[0], "state"), "hidden")
        self.assertEqual(ui.center["state"], "disabled")

    def test_condition_picker_gates_sound_and_preview_tracks_the_source(self):
        from panel import Panel

        bridge = Mock(linked=False, pause=PauseControl(), audio=True, destination=("127.0.0.1", 7010), tracking=Tracking())
        c = Controller(bridge)
        ui = Panel(self.root, c)
        self.assertEqual(ui.selection.get(), "")
        self.assertTrue(all(choice.instate(["disabled"]) for choice in ui.choices.values()))
        bridge.linked = True
        now = time.monotonic()
        bridge.tracking.observe("/xr/user/pose", (0, 1500, 0, 0, 0, 0, 1), now)
        bridge.tracking.observe(LEFT, sample(1), now)
        c.tick(now)
        ui.render(now)
        agent = bridge.play.call_args.args[0].agent
        dot = ui.dots[agent - 1]
        self.assertEqual(ui.canvas.itemcget(dot, "fill"), "#" + c.lights[agent].core)
        self.assertNotEqual(c.lights[agent].core, REST[agent].core)
        self.assertEqual(ui.canvas.itemcget(ui.halos[agent - 1], "state"), "normal")
        for condition, choice in ui.choices.items():
            choice.invoke()
            self.assertEqual(ui.selection.get(), condition.value)
            self.assertEqual(c.condition, condition)
            self.assertEqual(ui.canvas.itemcget(dot, "fill"), "#" + REST[agent].core)
            self.assertEqual(ui.play["state"], "normal" if condition.audio else "disabled")
            self.assertEqual(ui.volume.instate(["disabled"]), not condition.audio)
            self.assertEqual(ui.level["text"], "45%" if condition.audio else "Off")
