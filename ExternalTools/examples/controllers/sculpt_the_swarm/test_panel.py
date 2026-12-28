"""Run Tk controls on a withdrawn window where a display is available."""

import time
import unittest
from unittest.mock import Mock

from controller import Controller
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

        bridge = Mock(linked=True, audio=False, destination=("127.0.0.1", 7010), tracking=Tracking())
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
        bridge.audio = True
        ui.render(now)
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
        ui.pause.invoke()
        self.assertFalse(c.paused)
        c.tick(now + 0.2)
        ui.render(now + 0.2)
        self.assertEqual(ui.canvas.itemcget(ui.rings[0], "state"), "hidden")
        self.assertEqual(ui.center["state"], "disabled")
