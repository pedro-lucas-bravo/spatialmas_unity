"""Feedback conditions and per-agent light envelopes. No changes to swarm dynamics."""

import math
from dataclasses import dataclass
from enum import Enum

from sound import CONTACT, Cue, tone


class Condition(str, Enum):
    MOTION = "motion"
    VISUAL = "visual"
    SOUND = "sound"
    AUDIOVISUAL = "audiovisual"

    @property
    def label(self):
        return {
            self.MOTION: "Motion only",
            self.VISUAL: "Motion + visual",
            self.SOUND: "Motion + sound",
            self.AUDIOVISUAL: "Motion + audiovisual",
        }[self]

    @property
    def visual(self):
        return self in (self.VISUAL, self.AUDIOVISUAL)

    @property
    def audio(self):
        return self in (self.SOUND, self.AUDIOVISUAL)


@dataclass(frozen=True)
class Light:
    core: str
    radius: float  # Visual radius in mm. The physical sphere diameter stays 20 mm.
    alpha: float


def light(agent, energy=0.0, glow=0.0):
    """Only a sounding source changes core brightness. Nearby agents get softer halos."""
    color = tone(agent).color
    if energy > 0:
        rgb = bytes.fromhex(color)
        color = "".join(f"{round(c + (255-c) * 0.64 * energy):02X}" for c in rgb)
    strength = max(glow, energy)
    return Light(color, round(16.0 + 26.0 * strength, 1), round(0.12 + 0.40 * strength, 3))


def _wave(kind, hands, positions, source):
    """Snapshot the wave direction at onset so moving fingers cannot reverse a pulse."""
    if kind in ("stretch", "compress") and all(hands):
        left, right = (hand.position for hand in hands)
        axis = tuple(r-l for l, r in zip(left, right))
        length = math.hypot(*axis)
        if length < 1:
            return ()
        # Order the agents along the pinch axis, even when the cloud lags behind the hands.
        along = [sum((v-l)*d for v, l, d in zip(point, left, axis)) / length for point in positions]
        start = min(along)
        width = max(1.0, max(along) - start)
        progress = [(p-start) / width for p in along]
        if kind == "compress":
            progress = [1.0 - abs(2*p - 1.0) for p in progress]
        elif progress[source-1] > 0.5:
            progress = [1.0 - p for p in progress]
        return tuple(progress)

    if kind in ("pinch", "release"):
        origin = positions[source-1]
        distances = [math.dist(p, origin) for p in positions]
        extent = max(1.0, max(distances))
        return tuple(1 - d/extent if kind == "pinch" else d/extent for d in distances)
    return ()


@dataclass
class _Pulse:
    cue: Cue
    start: float
    wave: tuple[float, ...]


class Feedback:
    """Keep visual and audio trials on the same event and polyphony budget."""

    def __init__(self, max_voices, release):
        self.max_voices = max_voices
        self.release = release
        self._pulses: dict[int, _Pulse] = {}

    def clear(self):
        self._pulses.clear()

    def schedule(self, cues, now, hands, positions):
        """Return accepted cues and any quieter voices that must end before onset."""
        # Mirror the synth's note-off deadline, including its 25 ms release.
        self._pulses = {i: p for i, p in self._pulses.items()
                        if now < p.start + p.cue.decay + self.release}
        accepted, interrupted = [], []
        for cue in sorted(cues, key=lambda c: -c.priority):
            if cue.agent not in self._pulses and len(self._pulses) >= self.max_voices:
                # A quick brush across a dense cloud must not mask a deliberate pinch.
                oldest = min(self._pulses.values(), key=lambda p: (p.cue.priority, p.start))
                if oldest.cue.priority >= cue.priority:
                    continue
                interrupted.append(oldest.cue.agent)
                del self._pulses[oldest.cue.agent]
            self._pulses[cue.agent] = _Pulse(cue, now, _wave(cue.kind, hands, positions, cue.agent))
            accepted.append(cue)
        return accepted, interrupted

    def frame(self, now, hands, positions):
        """Return only agents differing from their resting state."""
        glows = {}
        energy = {}
        for hand in hands:
            if hand is None:
                continue
            for i, point in enumerate(positions, 1):
                distance = math.dist(point, hand.closest_point(point))
                if distance < 145:
                    proximity = min(1.0, (145-distance) / (145-CONTACT))
                    glow = (0.32 if hand.pinching else 0.22) * proximity**2
                    glows[i] = max(glows.get(i, 0), glow)

        for agent, pulse in self._pulses.items():
            age = (now - pulse.start) / pulse.cue.decay
            if not 0 <= age < 1:
                continue
            strength = min(1.0, pulse.cue.velocity / 100)
            energy[agent] = strength * (1 - age)
            for i, delay in enumerate(pulse.wave, 1):
                if i == agent:
                    continue
                phase = (age - 0.64 * delay) / 0.36
                if 0 < phase < 1:
                    glow = 0.70 * strength * math.sin(math.pi * phase)
                    glows[i] = max(glows.get(i, 0), glow)

        return {i: light(i, energy.get(i, 0), glows.get(i, 0)) for i in glows.keys() | energy.keys()}
