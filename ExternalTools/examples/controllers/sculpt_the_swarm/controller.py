"""Sculpt the Swarm is a hand-driven external controller for SpatialMAS Companion."""

import argparse
import math
import sys
import time

from bridge import Bridge
from companion_bridge import MAX_VOICES, RELEASE_SECONDS, MotionClock
from feedback import Condition, Feedback, light
from sound import Cue, GestureSounds, tone
from swarm import Settings, Swarm
from tracking import FRESH


class Controller:
    def __init__(self, bridge, condition=None):
        self.bridge = bridge
        self.settings = Settings()
        self.frame = None
        self.swarm = None
        self.hands = (None, None)
        self.local_paused = False
        self._motion_clock = MotionClock()
        self.motion_now = 0.0
        self.volume = 0.45
        self.muted = False
        self._selected = condition
        self._gestures = GestureSounds()
        self._feedback = Feedback(MAX_VOICES, RELEASE_SECONDS)
        self.lights = {}
        self._last_test = -math.inf
        self.started = None
        self._last_move = None
        self._last_poll = None
        self._refresh_at = None
        self.status = "Connecting to Companion..."

    @property
    def paused(self):
        return self.local_paused or self.bridge.pause.requested

    @property
    def condition(self):
        if self._selected is not None:
            return self._selected
        return Condition.AUDIOVISUAL if self.bridge.audio else Condition.VISUAL

    def select_condition(self, condition):
        if not self.bridge.linked or (condition.audio and not self.bridge.audio):
            return False
        if self.condition != condition:
            self._clear_feedback()
        self._selected = condition
        return True

    def _clear_feedback(self):
        self.bridge.release()
        self._feedback.clear()
        self.lights = {}
        self.bridge.clear_lights()

    @property
    def audible(self):
        return bool(self.condition.audio and self.bridge.audio and self.swarm and not self.paused
                    and not self.muted and self.volume > 0)

    def _respond(self, cues, now):
        positions = self.swarm.positions
        visual, audible = self.condition.visual, self.audible
        accepted, interrupted = self._feedback.schedule(
            cues if visual or audible else (), now, self.hands, positions)
        self.bridge.release(now if audible else math.inf, interrupt=interrupted)
        if audible:
            for cue in accepted:
                onset = light(cue.agent, cue.velocity / 100) if visual else None
                self.bridge.play(cue, self.volume, now, onset)
        self.lights = self._feedback.frame(now, self.hands, positions) if visual else {}
        self.bridge.show(self.lights)

    def test_sound(self, now):
        if self.audible and now - self._last_test >= 0.3:
            points = self.swarm.positions
            index = min(range(len(points)), key=lambda i: math.dist(points[i], self.frame.center))
            agent = index + 1
            self._respond([Cue(agent, tone(agent).note, 80, 0.22, "test")], now)
            self._last_test = now

    def recenter(self, now):
        frame = self.bridge.tracking.frame(now)
        if frame is None or self.swarm is None or self.paused:
            return False
        self.frame = frame
        self.swarm = Swarm(frame.center)
        self._clear_feedback()
        # Repositioning the cloud is not a new brush or a participant gesture.
        self._gestures = GestureSounds()
        self._gestures.update(now, self.bridge.tracking.hands(now), self.swarm.positions)
        self.bridge.create(self.swarm.positions)
        self._last_move = self._motion_clock.update(now, False)
        return True

    def tick(self, now):
        link = self.bridge
        # Discard queued, undated UDP poses after a UI stall or laptop sleep.
        if self._last_poll is not None and now - self._last_poll >= FRESH:
            link.discard_backlog()
        self._last_poll = now
        link.poll(now)
        resuming = self._motion_clock.since is not None and not self.paused
        self.motion_now = self._motion_clock.update(now, self.paused)
        if not link.linked:
            return
        if self.condition.audio and not link.audio:
            raise RuntimeError("Reopen the bridge with Spatial audio selected for this feedback condition.")
        tracking = link.tracking
        self.hands = tracking.hands(now)
        frame = tracking.frame(now) if self.swarm is None else None
        ready = self.swarm is not None or (frame is not None and any(self.hands))
        link.describe(now, "Sculpt the Swarm", self.condition.label, {
            **{key.title(): f"{value:.2f}×" for key, value in vars(self.settings).items()},
            "Volume": f"{self.volume:.0%}",
            "Muted": "Yes" if self.muted else "No",
            "Motion": "Paused" if self.paused else "Running" if ready else "Waiting for hands",
            "Hand contact": "Roots and tips" if link.basic_hands else "Fingertips",
        })
        if self.paused:
            # Observe held gestures without issuing cues or moving the simulation.
            if self.swarm is not None:
                self._gestures.update(now, self.hands, self.swarm.positions)
            self._clear_feedback()
            self.status = ("Paused by SpatialMAS. Resume from Companion or the headset."
                           if link.pause.requested else "Motion paused here. Use Resume motion.")
            self._last_move = self.motion_now
            link.confirm_pause(now, self.local_paused)
            return
        link.confirm_pause(now)
        if self.swarm is None:
            if frame is None:
                self.status = "Look ahead. Check Head pose and pose streaming in SpatialMAS."
                return
            if not any(self.hands):
                self.status = ("Show a thumb and index finger to the headset." if tracking.streaming(now)
                               else "In Companion, enable Stream hand joints in Session.")
                return
            self.frame = frame
            self.swarm = Swarm(frame.center)
            link.create(self.swarm.positions)
            self.started = self.motion_now
            self._last_move = self.motion_now
            self._refresh_at = now + 0.2

        if self._refresh_at is not None and now >= self._refresh_at:
            # One later pass with identical IDs repairs a lost setup datagram on Wi-Fi.
            link.create(self.swarm.positions)
            self._refresh_at = None

        cues = self._gestures.update(now, self.hands, self.swarm.positions)
        self._respond(() if resuming else cues, now)
        if not tracking.streaming(now):
            self.status = "Joint stream stale. Releasing the swarm."
        elif not any(self.hands):
            self.status = "Fingertips lost. Show your hands to the headset."
        else:
            self.status = "Live · Pinch to gather. Use both hands to stretch."
        dt = self.motion_now - self._last_move
        if dt >= 1 / 60:
            self.swarm.step(dt, *self.hands, self.settings)
            link.move(self.swarm.positions)
            self._last_move = self.motion_now


def run_headless(controller, duration):
    waiting_since = time.monotonic()
    previous = None
    announced = False
    while True:
        now = time.monotonic()
        controller.tick(now)
        if controller.bridge.linked and not announced:
            hands = "Hand roots and tips" if controller.bridge.basic_hands else "Fingertips only"
            sound = "spatial audio enabled" if controller.bridge.audio else "spatial audio not granted"
            print(f"{hands}, {sound}. Feedback: {controller.condition.label}", flush=True)
            announced = True
        if controller.status != previous:
            print(controller.status.replace(" · ", " - "), flush=True)
            previous = controller.status
        if controller.started is None and controller.motion_now - waiting_since > 30:
            raise TimeoutError("No usable starting pose and hand within 30 seconds.")
        if duration and controller.started is not None and controller.motion_now - controller.started >= duration:
            return
        time.sleep(max(0.001, 1 / 60 - (time.monotonic() - now)))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=7010, help="Local OSC bridge port (default 7010)")
    parser.add_argument("--feedback", choices=[c.value for c in Condition],
                        help="Trial condition. Default: audiovisual with Spatial audio access, otherwise visual")
    parser.add_argument("--headless", action="store_true", help="Run without the researcher window")
    parser.add_argument("--duration", type=float, help="With --headless, stop after N seconds of motion")
    args = parser.parse_args(argv)
    if args.duration is not None and (not args.headless or not math.isfinite(args.duration) or args.duration <= 0):
        parser.error("--duration requires --headless and a positive finite number of seconds")
    try:
        bridge = Bridge(args.port)
        try:
            controller = Controller(bridge, Condition(args.feedback) if args.feedback else None)
            if args.headless:
                run_headless(controller, args.duration)
            else:
                from panel import run_panel
                run_panel(controller)
        finally:
            bridge.close()
    except KeyboardInterrupt:
        pass
    except (OSError, RuntimeError, ValueError, ImportError) as error:
        print(f"Sculpt the Swarm: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
