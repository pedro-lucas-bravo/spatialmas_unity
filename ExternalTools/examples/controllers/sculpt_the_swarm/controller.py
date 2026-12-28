"""Sculpt the Swarm is a hand-driven external controller for SpatialMAS Companion."""

import argparse
import math
import sys
import time

from bridge import Bridge
from sound import Cue, GestureSounds
from swarm import Settings, Swarm
from tracking import FRESH


class Controller:
    def __init__(self, bridge):
        self.bridge = bridge
        self.settings = Settings()
        self.frame = None
        self.swarm = None
        self.hands = (None, None)
        self.paused = False
        self.volume = 0.45
        self.muted = False
        self._sounds = GestureSounds()
        self._last_test = -math.inf
        self.started = None
        self._last_move = None
        self._last_poll = None
        self._refresh_at = None
        self.status = "Connecting to Companion..."

    @property
    def audible(self):
        return bool(self.bridge.audio and self.swarm and not self.paused
                    and not self.muted and self.volume > 0)

    def test_sound(self, now):
        if self.audible and now - self._last_test >= 0.3:
            points = self.swarm.positions
            index = min(range(len(points)), key=lambda i: math.dist(points[i], self.frame.center))
            self.bridge.play(Cue(index + 1, 64, 80, 0.22), self.volume, now)
            self._last_test = now

    def recenter(self, now):
        frame = self.bridge.tracking.frame(now)
        if frame is None or self.swarm is None or self.paused:
            return False
        self.frame = frame
        self.swarm = Swarm(frame.center)
        self.bridge.release()
        self.bridge.create(self.swarm.positions)
        self._last_move = now
        return True

    def tick(self, now):
        link = self.bridge
        # Discard queued, undated UDP poses after a UI stall or laptop sleep.
        if self._last_poll is not None and now - self._last_poll >= FRESH:
            link.discard_backlog()
        self._last_poll = now
        link.poll(now)
        if not link.linked:
            return
        tracking = link.tracking
        self.hands = tracking.hands(now)
        if self.swarm is None:
            frame = tracking.frame(now)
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
            self.started = self._last_move = now
            self._refresh_at = now + 0.2

        if self._refresh_at is not None and now >= self._refresh_at:
            # One later pass with identical IDs repairs a lost setup datagram on Wi-Fi.
            link.create(self.swarm.positions)
            self._refresh_at = None

        if link.audio:
            link.release(now if self.audible else math.inf)
            # Follow gesture edges even while muted, so resuming a held pinch
            # doesn't trigger a fresh attack or replay missed movement.
            cues = self._sounds.update(now, self.hands, self.swarm.positions)
            if self.audible:
                for cue in cues:
                    link.play(cue, self.volume, now)

        if self.paused:
            self.status = "Motion paused. Companion still controls recording."
            self._last_move = now
            return

        if not tracking.streaming(now):
            self.status = "Joint stream stale. Releasing the swarm."
        elif not any(self.hands):
            self.status = "Fingertips lost. Show your hands to the headset."
        else:
            self.status = "Live · Pinch to gather. Use both hands to stretch."
        dt = now - self._last_move
        if dt >= 1 / 60:
            self.swarm.step(dt, *self.hands, self.settings)
            link.move(self.swarm.positions)
            self._last_move = now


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
            print(f"{hands}, {sound}.", flush=True)
            announced = True
        if controller.status != previous:
            print(controller.status.replace(" · ", " - "), flush=True)
            previous = controller.status
        if controller.started is None and now - waiting_since > 30:
            raise TimeoutError("No usable starting pose and hand within 30 seconds.")
        if duration and controller.started is not None and now - controller.started >= duration:
            return
        time.sleep(max(0.001, 1 / 60 - (time.monotonic() - now)))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=7010, help="Local OSC bridge port (default 7010)")
    parser.add_argument("--headless", action="store_true", help="Run without the researcher window")
    parser.add_argument("--duration", type=float, help="With --headless, stop after N seconds of motion")
    args = parser.parse_args(argv)
    if args.duration is not None and (not args.headless or not math.isfinite(args.duration) or args.duration <= 0):
        parser.error("--duration requires --headless and a positive finite number of seconds")
    try:
        bridge = Bridge(args.port)
        try:
            controller = Controller(bridge)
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
