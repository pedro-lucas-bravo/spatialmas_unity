"""Per-agent plucks driven by contact and deliberate changes of gesture."""

import math
from dataclasses import dataclass, field

from swarm import Hand
from tracking import FRESH


@dataclass(frozen=True)
class Tone:
    color: str
    note: int
    waveform: float
    cutoff: float


# Stable C major pentatonic voices. Sine and triangle use the native synth's CC 1.
TONES = (
    Tone("83F6CF", 60, 0.0, 950.0),
    Tone("B9F089", 62, 0.0, 1700.0),
    Tone("68D7FF", 64, 0.0, 3500.0),
    Tone("9CEFF6", 67, 3.0, 4200.0),
    Tone("FF9066", 69, 3.0, 6800.0),
)
CONTACT = 90.0    # Centre distance in world mm, including the optional hand segment.
EXIT = 110.0      # Re-arm outside a wider band to reject jitter.
SPAN_STEP = 85.0
CARRY_STEP = 110.0


def tone(agent: int) -> Tone:
    return TONES[(agent - 1) % len(TONES)]


@dataclass(frozen=True)
class Cue:
    agent: int
    note: int
    velocity: int
    decay: float
    kind: str = "brush"

    @property
    def waveform(self):
        # A triangle adds harmonics to the gathering attack.
        return 3.0 if self.kind == "pinch" else tone(self.agent).waveform

    @property
    def priority(self):
        if self.kind in ("pinch", "release", "test"):
            return 2
        return 0 if self.kind == "brush" else 1


def nearest(hand, positions, ids=None):
    """Return the 1-based ID and distance to the nearest eligible sphere."""
    if ids is None:
        ids = range(1, len(positions) + 1)
    distance, agent = min((math.dist(positions[i-1], hand.closest_point(positions[i-1])), i) for i in ids)
    return agent, distance


@dataclass
class _Contact:
    hand: Hand
    moved: float
    seen: float
    inside: set[int] = field(default_factory=set)
    sounded: float = -math.inf


def _inside(hand, positions, previous):
    return {i for i, point in enumerate(positions, 1)
            if math.dist(point, hand.closest_point(point)) <= (EXIT if i in previous else CONTACT)}


def _brush(last, hand, positions, now):
    """Detect entries along a sweep, including a sphere crossed between hand samples."""
    previous = last.hand
    travel = math.dist(previous.position, hand.position)
    root_changed = (previous.root is None) != (hand.root is None)
    if previous.root is not None and hand.root is not None:
        travel = max(travel, math.dist(previous.root, hand.root))
    if travel < 3.0:
        if root_changed:
            # Seed the new segment so later root motion works even with a still index.
            last.hand, last.moved = hand, now
            last.inside = _inside(hand, positions, last.inside)
        return []  # A stationary hand is quiet, even when agents drift past it.

    speed = travel / max(0.01, min(0.08, now - last.moved))
    velocity = round(36 + 55 * min(1.0, speed / 1300))
    entries = []
    for agent, point in enumerate(positions, 1):
        if agent in last.inside:
            continue
        start = previous.closest_point(point)
        end = hand.closest_point(point)
        # A hand root appearing or expiring must not sweep the whole segment.
        if root_changed:
            start, end = previous.position, hand.position
        delta = tuple(b - a for a, b in zip(start, end))
        length2 = sum(v*v for v in delta)
        if length2 < 1:
            continue
        t = sum((p-a)*d for p, a, d in zip(point, start, delta)) / length2
        if t <= 0:
            continue
        closest = tuple(a + min(1.0, max(0.0, t))*d for a, d in zip(start, delta))
        distance = math.dist(closest, point)
        if distance <= CONTACT:
            entries.append((t, distance, agent))

    last.inside = _inside(hand, positions, last.inside)
    last.hand, last.moved = hand, now
    # Dense clusters should never sound forty notes at once or queue stale hits.
    hits = [i for _, _, i in sorted(entries)[:2]]
    return [Cue(i, tone(i).note, velocity, 0.14) for i in hits]


def _span_cue(span, growing, hand, positions):
    # Move in scale steps while keeping the sounding sphere's pitch class.
    degree = min(14, int(span / SPAN_STEP))
    octave, slot = divmod(degree, len(TONES))
    candidates = range(slot + 1, len(positions) + 1, len(TONES))
    agent, _ = nearest(hand, positions, candidates or None)
    note = tone(agent).note + 12 * (octave - 1)
    return Cue(agent, note, 74, 0.20, "stretch" if growing else "compress")


class GestureSounds:
    """The same gesture events drive every condition, even with sound disabled."""

    def __init__(self):
        self.contacts: dict[int, _Contact] = {}
        self.span = None
        self._last_span_note = -math.inf
        self._last_brush: dict[int, float] = {}

    def update(self, now, hands: tuple[Hand | None, Hand | None], positions) -> list[Cue]:
        # Keep edges across a late left/right packet, never infer release from tracking loss.
        self.contacts = {i: c for i, c in self.contacts.items() if now - c.seen < FRESH}
        both = all(h and h.pinching for h in hands)
        cues = {}
        travel = []

        def offer(cue):
            current = cues.get(cue.agent)
            if current is None or current.priority < cue.priority:
                cues[cue.agent] = cue

        for side, hand in enumerate(hands):
            if hand is None:
                continue
            last = self.contacts.get(side)
            if last and last.hand.segment != hand.segment:
                last = None  # Never sweep or release across lost tracking.
                self.span = None
            distance = math.dist(last.hand.position, hand.position) if last else 0.0
            travel.append(distance)
            if last is None or last.hand.pinching != hand.pinching:
                # Seed already occupied regions so opening a pinch cannot also play a brush.
                edge = last is not None or hand.pinching
                last = self.contacts[side] = _Contact(hand, now, now, _inside(hand, positions, set()))
                if edge:
                    agent, _ = nearest(hand, positions)
                    if hand.pinching:
                        cue = Cue(agent, tone(agent).note, 88, 0.26, "pinch")
                    else:
                        cue = Cue(agent, tone(agent).note - 12, 54, 0.22, "release")
                    offer(cue)
                    last.sounded = now
                continue

            last.seen = now
            if not hand.pinching:
                for cue in _brush(last, hand, positions, now):
                    if now - self._last_brush.get(cue.agent, -math.inf) >= 0.12:
                        offer(cue)
                        self._last_brush[cue.agent] = last.sounded = now
            elif self.span is None and not both and distance >= CARRY_STEP and now - last.sounded >= 0.12:
                agent, _ = nearest(hand, positions)
                offer(Cue(agent, tone(agent).note, 52, 0.16, "carry"))
                last.hand, last.moved, last.sounded = hand, now, now

        if both:
            span = math.dist(hands[0].position, hands[1].position)
            if self.span is None or cues:
                self.span = span
            elif abs(span - self.span) >= SPAN_STEP and now - self._last_span_note >= 0.10:
                side = int(travel[1] > travel[0])
                cue = _span_cue(span, span > self.span, hands[side], positions)
                cues[cue.agent] = cue
                self.span, self._last_span_note = span, now
                for i, hand in enumerate(hands):
                    self.contacts[i].hand = hand
        elif self.span is not None and (len(self.contacts) < 2 or any(h and not h.pinching for h in hands)):
            self.span = None
            for i, hand in enumerate(hands):
                if hand and hand.pinching:
                    self.contacts[i].hand = hand

        return list(cues.values())
