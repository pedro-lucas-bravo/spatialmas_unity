"""Common cycle clock and tap scoring. All times are monotonic seconds."""

import math
from dataclasses import dataclass
from typing import Optional


LAYERS = (2, 3, 4, 5, 6)
TRIAL_SECONDS = 20.0


@dataclass(frozen=True)
class Beat:
    layer: int
    index: int  # Vertex in the cycle, starting with zero on the common downbeat
    time: float


@dataclass(frozen=True)
class Score:
    level: int
    targets: int
    taps: int
    hits: int
    misses: int
    extras: int
    percent: float
    window_ms: float
    mean_abs_ms: Optional[float]
    mean_offset_ms: Optional[float]  # Positive means late


class RhythmEngine:
    def __init__(self, now, *, settle_seconds=0.0):
        self.bpm = 60.0
        # The microphone can confirm a short transient after its sampled onset.
        self.settle_seconds = settle_seconds
        self.scores = []
        self.preview(now)

    def preview(self, now):
        """Return to free play, preserving the selected tempo."""
        self.state = "preview"
        self.level = 2
        self._reset_clock(now)

    def _reset_clock(self, now):
        self._origin = now
        self._last_step = {layer: -1 for layer in LAYERS}
        self._taps = []

    def set_tempo(self, bpm, now):
        if self.state != "preview":
            raise ValueError("Change the tempo in preview before starting a trial.")
        if not 40 <= bpm <= 160:
            raise ValueError("Tempo must be between 40 and 160 cycles per minute.")
        # Move the origin so all voices keep their current fractional cycle.
        self._origin = now - (now - self._origin) * self.bpm / bpm
        self.bpm = float(bpm)

    def start(self, now):
        self.scores.clear()
        self.level = 2
        self.state = "trial"
        self._reset_clock(now)

    def advance(self, now):
        if self.state != "feedback":
            raise ValueError("Advance after receiving feedback for levels 2 to 5.")
        self.level += 1
        self.state = "trial"
        self._reset_clock(now)

    def delay(self, seconds):
        """Move the clock past a hold. Already recorded taps are relative to this origin."""
        self._origin += seconds

    def remaining(self, now):
        if self.state != "trial":
            return 0.0
        return max(0.0, min(TRIAL_SECONDS, self._origin + TRIAL_SECONDS - now))

    def phase(self, now):
        elapsed = max(0.0, now - self._origin)
        if self.state != "preview":
            elapsed = min(TRIAL_SECONDS, elapsed)
        return (elapsed * self.bpm / 60.0) % 1.0

    def tick(self, now):
        """Return the newest due beat per layer; a stalled UI never replays a backlog."""
        if self.state == "trial" and now >= self._origin + TRIAL_SECONDS:
            if now < self._origin + TRIAL_SECONDS + self.settle_seconds:
                return []
            self.scores.append(self._score())
            self.state = "complete" if self.level == LAYERS[-1] else "feedback"
        if self.state not in ("preview", "trial") or now < self._origin:
            return []

        cycles = (now - self._origin) * self.bpm / 60.0
        beats = []
        for layer in LAYERS:
            step = math.floor(cycles * layer + 1e-9)
            if step > self._last_step[layer]:
                self._last_step[layer] = step
                due = self._origin + (step / layer) * 60.0 / self.bpm
                beats.append(Beat(layer, step % layer, due))
        return sorted(beats, key=lambda beat: (beat.time, beat.layer))

    @property
    def window_ms(self):
        # Keep adjacent hit windows disjoint, including at 160 BPM on the hexagon.
        return min(100.0, 0.45 * 60000.0 / (self.bpm * self.level))

    def tap(self, now):
        if self.state != "trial" or not self._origin <= now < self._origin + TRIAL_SECONDS:
            return False
        self._taps.append(now - self._origin)
        return True

    def _score(self):
        target_count = math.ceil(TRIAL_SECONDS * self.bpm * self.level / 60.0)
        interval = 60.0 / (self.bpm * self.level)
        offsets = {}
        for elapsed in self._taps:
            index = math.floor(elapsed / interval + 0.5)
            offset_ms = 1000.0 * (elapsed - index * interval)
            if index >= target_count or abs(offset_ms) > self.window_ms + 1e-6:
                continue
            if index not in offsets or abs(offset_ms) < abs(offsets[index]):
                offsets[index] = offset_ms

        # One match per beat. Both omissions and surplus taps reduce the percentage.
        hits = len(offsets)
        taps = len(self._taps)
        return Score(
            level=self.level, targets=target_count, taps=taps, hits=hits,
            misses=target_count - hits, extras=taps - hits,
            percent=200.0 * hits / (target_count + taps), window_ms=self.window_ms,
            mean_abs_ms=sum(abs(value) for value in offsets.values()) / hits if hits else None,
            mean_offset_ms=sum(offsets.values()) / hits if hits else None,
        )
