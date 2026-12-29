"""Deterministic swarm dynamics in Unity world XYZ, millimetres and seconds."""

import math
from dataclasses import dataclass

Vec3 = tuple[float, float, float]
COUNT = 40
MAX_SPEED = 1450.0  # mm per simulation second


@dataclass(frozen=True)
class Hand:
    position: Vec3
    pinching: bool
    root: Vec3 | None = None
    # First sample of uninterrupted tracking. Only the gesture detector uses it.
    segment: int = 0

    def closest_point(self, point: Vec3) -> Vec3:
        """Open hand contact extends from the hand root to the index tip."""
        if self.root is None or self.pinching:
            return self.position
        axis = _delta(self.position, self.root)
        length2 = sum(x*x for x in axis)
        if length2 < 1.0:
            return self.position
        projection = sum(x*y for x, y in zip(axis, _delta(point, self.root))) / length2
        return _offset(self.root, axis, min(1.0, max(0.0, projection)))


@dataclass(frozen=True)
class Settings:
    attraction: float = 1.0
    cohesion: float = 1.0
    separation: float = 1.0
    inertia: float = 1.0
    speed: float = 1.0

    def __post_init__(self):
        for name, value in vars(self).items():
            if not 0.5 <= value <= 1.5:
                raise ValueError(f"{name} must be between 0.5 and 1.5")


def _offset(a: Vec3, b: Vec3, scale: float) -> Vec3:
    """a + scale * b"""
    return a[0] + scale*b[0], a[1] + scale*b[1], a[2] + scale*b[2]


def _delta(a: Vec3, b: Vec3) -> Vec3:
    return a[0] - b[0], a[1] - b[1], a[2] - b[2]


def _scale(v: Vec3, factor: float) -> Vec3:
    return v[0]*factor, v[1]*factor, v[2]*factor


def _limit(v: Vec3, maximum: float) -> Vec3:
    length = math.hypot(*v)
    return v if length <= maximum else _scale(v, maximum / length)


def _seed(i: int) -> Vec3:
    """Spread stable agent IDs around a sphere, varying depth without randomness."""
    y = (2*i + 1) / COUNT - 1
    azimuth = i * math.pi * (3 - math.sqrt(5))
    radius = (0.04 + 0.96 * ((i + 0.5) * math.sqrt(2) % 1)) ** (1/3)
    width = radius * math.sqrt(1 - y*y)
    return width * math.cos(azimuth), radius * y, width * math.sin(azimuth)


_SEEDS = tuple(_seed(i) for i in range(COUNT))


class Swarm:
    def __init__(self, center: Vec3):
        self.center = center
        self._time = 0.0
        self.positions = [_offset(center, seed, 170.0) for seed in _SEEDS]
        self._velocities = [(0.0, 0.0, 0.0)] * COUNT

    def step(self, dt: float, left: Hand | None, right: Hand | None, settings: Settings) -> None:
        """Advance by wall seconds. Pass None for a stale or unavailable hand."""
        if not math.isfinite(dt) or dt <= 0:
            return
        hands = [h for h in (left, right) if h is not None]
        pinches = [h.position for h in hands if h.pinching]
        open_hands = [h for h in hands if not h.pinching]

        # A stalled desktop must not replay a backlog of motion on the next frame.
        elapsed = min(dt, 0.05) * settings.speed
        steps = math.ceil(elapsed * 60)
        for _ in range(steps):
            self._advance(elapsed / steps, pinches, open_hands, settings)

    def _advance(self, dt: float, pinches: list[Vec3], open_hands: list[Hand],
                 settings: Settings) -> None:
        self._time += dt
        # The cloud stays put when the viewer turns. A pinch picks it up.
        center = self.center
        radius = 210.0
        stiffness = 36.0
        if pinches:
            span = _delta(pinches[-1], pinches[0])
            center = _offset(pinches[0], span, 0.5)
            radius = 76.0
            stiffness = 290.0 * settings.attraction
            # Stretch along the hand axis. Vanishing separation or swapped hands
            # yields a continuous deformation, including at exactly zero span.
            stretch = 0.5 / max(1.0, math.hypot(*span))

        # Each agent springs toward a slowly turning target and the group centroid.
        centroid = tuple(sum(axis) / COUNT for axis in zip(*self.positions))
        cohesion = 0.24 * stiffness * settings.cohesion
        angle = 0.27 * self._time
        c, s = math.cos(angle), math.sin(angle)
        forces = []
        for i, (pos, (x, y, z)) in enumerate(zip(self.positions, _SEEDS)):
            # Stagger the rise and fall so the cloud flows even with no hands present.
            rise = 0.08 * math.sin(self._time * 1.2 + i * 2.4)
            direction = (c*x + s*z, y + rise, c*z - s*x)
            target = _offset(center, direction, radius)
            if len(pinches) == 2:
                projection = sum(a*b for a, b in zip(direction, span))
                target = _offset(target, span, projection * stretch)
            force = _scale(_delta(target, pos), stiffness)
            force = _offset(force, _delta(centroid, pos), cohesion)
            for hand in open_hands:
                away = _delta(pos, hand.closest_point(pos))
                distance = math.hypot(*away)
                if distance < 200.0:
                    strength = 9200.0 * (1 - distance / 200.0)**2
                    force = _offset(force, away, strength / max(1.0, distance))
            forces.append(force)

        # Pairwise, equal and opposite repulsion keeps tightly gathered agents
        # distinct without making the whole group drift.
        spacing = 48.0 * settings.separation
        for i, pos in enumerate(self.positions):
            for j in range(i):
                distance = math.dist(pos, self.positions[j])
                if distance < spacing:
                    away = _delta(pos, self.positions[j])
                    push = 850.0 * (spacing - distance) / max(1.0, distance)
                    forces[i] = _offset(forces[i], away, push)
                    forces[j] = _offset(forces[j], away, -push)

        # Integrate velocity with exponential damping and a bounded top speed.
        drag = 1.7 * math.sqrt(stiffness)
        decay = math.exp(-drag * dt / settings.inertia)
        for i, velocity in enumerate(self._velocities):
            damped = _scale(velocity, decay)
            updated = _offset(damped, forces[i], (1 - decay) / drag)
            self._velocities[i] = _limit(updated, MAX_SPEED)
            self.positions[i] = _offset(self.positions[i], self._velocities[i], dt)
