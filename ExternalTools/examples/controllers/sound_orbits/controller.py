"""Sound Orbits: a 12-second spatial audio example for the Companion OSC bridge."""

import argparse
from dataclasses import dataclass
import math
from pathlib import Path
import sys
import time

from pythonosc import osc_bundle_builder

# Keep the examples runnable as plain files without installing a package.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from companion_bridge import HOST, BridgeClient, MotionClock, message


VOICES = (("ffdf00", 62), ("508cff", 65), ("ff4848", 69))
SPHERES = (1, 2, 3)
GUIDES = tuple(range(4, 28))
DURATION = 12.0
TURN = 6.0
BEAT = 0.5
PULSE = 0.2
FRAME = 0.05


@dataclass(frozen=True)
class Orbit:
    """A stationary, horizontal circle in physical world millimetres."""

    center: tuple[float, float, float]
    forward: tuple[float, float]

    @staticmethod
    def valid_pose(values):
        return (len(values) == 7
                and all(type(v) in (int, float) and math.isfinite(v) and abs(v) < 990_000 for v in values)
                and abs(math.hypot(*values[3:]) - 1) <= 0.025)

    @classmethod
    def from_pose(cls, values):
        if not cls.valid_pose(values):
            return None
        x, y, z, qx, qy, qz, qw = values
        fx, fz = 2 * (qx*qz + qw*qy), 1 - 2 * (qx*qx + qy*qy)
        length = math.hypot(fx, fz)
        if length < 0.01:
            return None
        fx, fz = fx / length, fz / length
        return cls((x + 700*fx, y - 200, z + 700*fz), (fx, fz))

    def point(self, seconds, fraction):
        x, y, z = self.center
        fx, fz = self.forward
        angle = math.tau * (seconds / TURN + fraction)
        right, ahead = 240 * math.cos(angle), 240 * math.sin(angle)
        return x + fz*right + fx*ahead, float(y), z - fx*right + fz*ahead

    def positions(self, ids, seconds):
        values = []
        for i, agent in enumerate(ids):
            values.extend((agent, *self.point(seconds, i / len(ids))))
        return message("/world/agents/position/id", *values)


def pulse(seconds):
    """A missed beat stays missed so a slow frame cannot queue a burst of tones."""
    beat = math.floor(seconds / BEAT)
    phase = (seconds % BEAT) / PULSE
    if not 0 <= seconds < DURATION or phase >= 1:
        return None
    return beat, SPHERES[beat % len(SPHERES)], phase


class SoundOrbits(BridgeClient):
    required = ("Head pose", "Spatial audio")

    def __init__(self, port):
        super().__init__(port)
        self.orbit = None
        self.last_pose = -math.inf
        self.link_time = None
        self.started = None
        self.active = None
        self.last_tick = None
        self.motion = MotionClock()
        self.interrupted_beat = None

    def observe(self, address, args, now):
        if address != "/xr/user/pose":
            return
        # Keep the first usable orientation. Moving or looking around never drags the ring.
        if self.orbit is None:
            self.orbit = Orbit.from_pose(args)
        if Orbit.valid_pose(args):
            self.last_pose = now

    def _create(self, ids, diameter, colours):
        # Send each group as a self-contained, ordered packet below the bridge limit.
        packet = osc_bundle_builder.OscBundleBuilder(osc_bundle_builder.IMMEDIATELY)
        port = self.sock.getsockname()[1]
        packet.add_content(message("/world/agents/add/id", 0, 0, diameter, HOST, port, *ids))
        packet.add_content(self.orbit.positions(ids, 0.0))
        packet.add_content(message("/agents/color/id", *(v for pair in zip(ids, colours) for v in pair)))
        self._send(packet.build().dgram)

    def _halo(self, agent, radius=0.0, alpha=0.0):
        self._send(message("/world/agents/radius/id", agent, radius, alpha, VOICES[agent-1][0]).dgram)

    def _animate(self, seconds, now):
        self._send(self.orbit.positions(SPHERES, seconds).dgram)
        event = pulse(seconds)
        if event and event[0] == self.interrupted_beat:
            return
        if self.active and (event is None or self.active[0] != event[0]):
            self.release()
            self._halo(self.active[1])
            self.active = None
        if event:
            beat, agent, phase = event
            if not self.active:
                self.play_note(agent, VOICES[agent-1][1], 72, PULSE - 0.025, 0.9, now)
                self.active = beat, agent
            self._halo(agent, 47.0 + 60.0 * phase, 0.28 * (1 - 0.65 * phase))

    def tick(self, now):
        if self.last_tick is not None and now - self.last_tick > 0.5:
            self.discard_backlog()
        self.last_tick = now
        self.poll(now)
        if not self.linked:
            return True
        motion_now = self.motion.update(now, self.pause.requested)
        if self.link_time is None:
            self.link_time = motion_now
        self.describe(now, "Sound Orbits", "Spatial audio", {
            "Duration": f"{DURATION:g} s", "Orbit period": f"{TURN:g} s",
            "Beat interval": f"{BEAT:g} s", "Moving spheres": len(SPHERES),
        })
        if self.pause.requested:
            if self.active:
                self.interrupted_beat = self.active[0]
                self.release()
                self._halo(self.active[1])
                self.active = None
            self.confirm_pause(now)
            return True
        self.confirm_pause(now)
        if self.started is None:
            if self.orbit is None:
                if motion_now - self.link_time > 3:
                    raise TimeoutError("No usable head pose. Look level, check pose streaming and try again.")
                return True
            self._create(SPHERES, 70.0, [colour for colour, _ in VOICES])
            self._create(GUIDES, 5.0, ["829486"] * len(GUIDES))
            self.started = motion_now
        if now - self.last_pose > 3:
            raise TimeoutError("Head pose lost. Check the headset and network.")
        seconds = motion_now - self.started
        if seconds >= DURATION:
            return False
        self._animate(seconds, now)
        return True


def run(port):
    link = SoundOrbits(port)
    print(f"Connecting to Companion on {HOST}:{port}. Look straight ahead.", flush=True)
    try:
        while True:
            now = time.monotonic()
            waiting = link.started is None
            if not link.tick(now):
                break
            if waiting and link.started is not None:
                print("Sound Orbits running for 12 seconds. Press Ctrl+C to stop early.", flush=True)
            time.sleep(max(0.001, FRAME - (time.monotonic() - now)))
    finally:
        link.close()
    print("Finished. Companion will remove the orbit objects.")


def preview():
    """Silent offline plan view. Opening it never creates a network socket."""
    import tkinter as tk

    root = tk.Tk()
    root.title("Sound Orbits · Offline preview")
    canvas = tk.Canvas(root, width=540, height=380, bg="#151d16", highlightthickness=0)
    canvas.pack()
    orbit = Orbit((0.0, 0.0, 0.0), (0.0, 1.0))
    start = time.monotonic()

    def draw():
        seconds = time.monotonic() - start
        if seconds >= DURATION:
            root.destroy()
            return
        canvas.delete("all")
        canvas.create_text(270, 35, text="Offline preview · No sound or connection", fill="#bed2b3")
        event = pulse(seconds)
        for ids, moving in ((GUIDES, False), (SPHERES, True)):
            for i, agent in enumerate(ids):
                x, _, z = orbit.point(seconds if moving else 0, i / len(ids))
                x, y = 270 + x * 0.84, 202 - z * 0.5
                colour = "#" + VOICES[i][0] if moving else "#829486"
                r = 15 if moving else 2
                if event and event[1] == agent:
                    h = 20 + 17 * event[2]
                    canvas.create_oval(x-h, y-h, x+h, y+h, outline=colour, width=2)
                canvas.create_oval(x-r, y-r, x+r, y+r, outline="", fill=colour)
        root.after(33, draw)

    draw()
    root.mainloop()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=7010, help="Local OSC bridge port (default 7010)")
    parser.add_argument("--preview", action="store_true", help="Silent offline preview, no network access")
    args = parser.parse_args(argv)
    try:
        if args.preview:
            preview()
        else:
            run(args.port)
    except KeyboardInterrupt:
        print("Sound Orbits stopped.")
    except (OSError, RuntimeError, ValueError, ImportError) as error:
        print(f"Sound Orbits: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
