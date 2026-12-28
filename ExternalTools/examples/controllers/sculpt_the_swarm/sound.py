"""Short spatial cues from movement, with no backing track or file playback."""

from dataclasses import dataclass
import math

from swarm import Hand, Vec3
from tracking import FRESH


@dataclass(frozen=True)
class Cue:
    agent: int
    note: int
    velocity: int
    decay: float


def nearest(hand, positions):
    """Return the 1-based ID and distance to the nearest point of contact."""
    distances = [math.dist(pos, hand.closest_point(pos)) for pos in positions]
    index = min(range(len(distances)), key=distances.__getitem__)
    return index + 1, distances[index]


@dataclass
class _Contact:
    point: Vec3
    pinched: bool
    seen: float
    sounded: float = -math.inf


class GestureSounds:
    """Translate a new gesture or a meaningful displacement into a brief pluck."""

    def __init__(self):
        self.contacts: dict[int, _Contact] = {}
        self.span = None

    def update(self, now, hands: tuple[Hand | None, Hand | None], positions) -> list[Cue]:
        # Do not infer a release from a missing packet. Preserve the last edge
        # briefly to prevent a second attack when the other side arrives late.
        self.contacts = {side: c for side, c in self.contacts.items() if now - c.seen < FRESH}
        both = all(h and h.pinching for h in hands)
        if both:
            span = math.dist(hands[0].position, hands[1].position)
            if self.span is None or len(self.contacts) < 2:
                self.span = span
        elif any(h and not h.pinching for h in hands) or len(self.contacts) < 2:
            self.span = None

        cues = []
        for side, hand in enumerate(hands):
            if hand is None:
                continue
            point = hand.position
            last = self.contacts.setdefault(side, _Contact(point, False, now))
            last.seen = now
            edge = hand.pinching != last.pinched
            last.pinched = hand.pinching
            if now - last.sounded < 0.12:
                if edge:
                    last.point = point
                continue
            travel = math.dist(point, last.point)
            if edge:
                # Higher, brighter attack on a pinch. Drop an octave on release.
                note = (62 if side == 0 else 69) - (0 if hand.pinching else 12)
                velocity, decay = (88, 0.22) if hand.pinching else (58, 0.16)
            elif both and abs(span - self.span) >= 85:
                # Width controls pitch in either direction. Play the moving end.
                other = self.contacts.get(1 - side)
                if other and travel < math.dist(hands[1 - side].position, other.point):
                    continue
                note = 57 + min(22, round(span / 36))
                velocity, decay = 72, 0.18
                self.span = span
            elif not both and travel >= (110 if hand.pinching else 65):
                note = (61 if hand.pinching else 73) + 4 * side
                velocity, decay = (62, 0.16) if hand.pinching else (42, 0.09)
            else:
                continue
            last.point = point
            agent, distance = nearest(hand, positions)
            if not hand.pinching and not edge and distance > 135:
                continue  # An open hand must actually brush the cloud.
            last.sounded = now
            if not any(c.agent == agent for c in cues):
                cues.append(Cue(agent, note, velocity, decay))
        return cues
