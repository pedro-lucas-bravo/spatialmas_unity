"""Read the v1 joint stream in Unity world millimetres. No secondary hand scale."""

import math
from dataclasses import dataclass

from swarm import Hand, Vec3

LEFT = "/xr/hands/joints/left"
RIGHT = "/xr/hands/joints/right"
POSE = "/xr/hands/pose"
FRESH = 0.150
THUMB, INDEX = 5, 10
TIP_MASK = (1 << THUMB) | (1 << INDEX)


def _coordinates(values):
    return all(isinstance(v, (int, float)) and math.isfinite(v) and abs(v) < 990_000 for v in values)


@dataclass(frozen=True)
class Frame:
    center: Vec3
    forward: Vec3


def placement(pose) -> Frame | None:
    """Project Unity's head-forward axis onto the floor, avoiding near-vertical poses."""
    if len(pose) != 7 or not _coordinates(pose):
        return None
    x, y, z, qx, qy, qz, qw = pose
    if abs(qx*qx + qy*qy + qz*qz + qw*qw - 1) > 0.05:
        return None
    fx, fz = 2 * (qx*qz + qw*qy), 1 - 2 * (qx*qx + qy*qy)
    length = math.hypot(fx, fz)
    if length < 0.15:
        return None
    fx, fz = fx / length, fz / length
    return Frame((x + 480*fx, y - 190, z + 480*fz), (fx, 0, fz))


def _tips(args) -> tuple[Vec3, Vec3] | None:
    mask = args[9]
    if (args[4] not in (0, 1) or args[5] != 1 or args[6] != 1
            or not isinstance(mask, int) or not 0 <= mask < (1 << 26)
            or mask & TIP_MASK != TIP_MASK):
        return None
    thumb = args[16 + 8*THUMB:19 + 8*THUMB]
    index = args[16 + 8*INDEX:19 + 8*INDEX]
    if not _coordinates(thumb + index):
        return None
    if math.dist(thumb, index) > 300:
        return None
    return tuple(thumb), tuple(index)


@dataclass(frozen=True)
class _Pose:
    received: float
    root: Vec3
    pinch: bool


@dataclass
class _Observation:
    sample: int
    elapsed: int
    session: str
    tracking: int
    calibration: int
    received: float
    tips: tuple[Vec3, Vec3] | None
    pinching: bool
    segment: int

    def nearby(self, pose: _Pose) -> bool:
        # Root poses have no validity bit or sample ID, and can contain desktop
        # fallback coordinates. Always require two fresh, valid tips first.
        return (self.tips is not None and abs(pose.received - self.received) < 0.1
                and math.dist(pose.root, self.tips[1]) <= 300)

    def update_pinch(self, pose: _Pose | None):
        if self.tips is None:
            self.pinching = False
            return
        distance = math.dist(*self.tips)
        # The app's pinch flag can resolve the band between the two thresholds.
        reported = pose is not None and pose.pinch and self.nearby(pose)
        self.pinching = distance <= 28 or (distance < 45 and (self.pinching or reported))

    def gesture(self, pose: _Pose | None, now: float) -> Hand | None:
        if self.tips is None:
            return None
        thumb, index = self.tips
        root = pose.root if pose and now - pose.received < FRESH and self.nearby(pose) else None
        point = tuple((a+b) / 2 for a, b in zip(thumb, index)) if self.pinching else index
        return Hand(point, self.pinching, root, self.segment)


class Tracking:
    def __init__(self):
        self._head = None
        self._head_time = -math.inf
        self._sides: dict[str, _Observation] = {}
        self._poses: dict[str, _Pose] = {}

    def observe(self, address, args, now):
        if address == "/xr/user/pose":
            self._head = placement(args)
            self._head_time = now
            return
        if address == POSE:
            if len(args) != 5 or args[0] not in (0, 1):
                return
            side = LEFT if args[0] == 0 else RIGHT
            if args[4] in (0, 1) and _coordinates(args[1:4]):
                self._poses[side] = _Pose(now, tuple(args[1:4]), bool(args[4]))
                if side in self._sides:
                    self._sides[side].update_pinch(self._poses[side])
            else:
                self._poses.pop(side, None)
            return
        if address not in (LEFT, RIGHT) or len(args) != 224 or args[0] != 1:
            return
        if not all(type(args[i]) is int and args[i] >= 0 for i in (1, 2, 7, 8)):
            return
        sample, elapsed, tracking, calibration, session = args[1], args[2], args[7], args[8], args[15]
        last = self._sides.get(address)
        # Sequence increases across recording boundaries even as the session clock resets.
        if last and sample <= last.sample:
            return
        tips = _tips(args)
        continuous = (last and last.tips and tips and now - last.received < FRESH
                      and last.tracking == tracking and last.calibration == calibration)
        segment = last.segment if continuous else sample
        held = bool(last and now - last.received < FRESH and last.tracking == tracking
                    and last.pinching)
        if not tips or (last and last.tracking != tracking):
            self._poses.pop(address, None)
        obs = _Observation(sample, elapsed, session, tracking, calibration, now, tips, held, segment)
        obs.update_pinch(self._poses.get(address))
        self._sides[address] = obs

    def frame(self, now):
        return self._head if now - self._head_time < FRESH else None

    def streaming(self, now):
        return any(now - obs.received < FRESH for obs in self._sides.values())

    def hands(self, now) -> tuple[Hand | None, Hand | None]:
        """Never combine an old fingertip with a different observation or clock."""
        if not self._sides:
            return None, None
        newest = max(self._sides.values(), key=lambda obs: obs.sample)

        def live(address):
            obs = self._sides.get(address)
            if (not obs or now - obs.received >= FRESH or obs.sample != newest.sample
                    or obs.session != newest.session or obs.elapsed != newest.elapsed
                    or obs.tracking != newest.tracking or obs.calibration != newest.calibration):
                return None
            return obs.gesture(self._poses.get(address), now)

        return live(LEFT), live(RIGHT)
