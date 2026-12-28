"""Read the v1 joint stream in Unity world millimetres. No secondary hand scale."""

from dataclasses import dataclass
import math

from swarm import Hand, Vec3


LEFT = "/xr/hands/joints/left"
RIGHT = "/xr/hands/joints/right"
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


def _gesture(args, held: bool) -> Hand | None:
    mask = args[9]
    if (args[4] not in (0, 1) or args[5] != 1 or args[6] != 1
            or not isinstance(mask, int) or not 0 <= mask < (1 << 26)
            or mask & TIP_MASK != TIP_MASK):
        return None
    thumb = args[16 + 8*THUMB:19 + 8*THUMB]
    index = args[16 + 8*INDEX:19 + 8*INDEX]
    if not _coordinates(thumb + index):
        return None
    distance = math.dist(thumb, index)
    if distance > 300:
        return None
    # Match Unity's XRHandPinchHysteresis. Open hands push at the index tip.
    pinching = distance < 45 if held else distance <= 28
    point = tuple((a + b) / 2 for a, b in zip(thumb, index)) if pinching else tuple(index)
    return Hand(point, pinching)


@dataclass
class _Observation:
    sample: int
    elapsed: int
    session: str
    tracking: int
    calibration: int
    received: float
    hand: Hand | None


class Tracking:
    def __init__(self):
        self._head = None
        self._head_time = -math.inf
        self._sides: dict[str, _Observation] = {}

    def observe(self, address, args, now):
        if address == "/xr/user/pose":
            self._head = placement(args)
            self._head_time = now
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
        held = bool(last and now - last.received < FRESH and last.tracking == tracking
                    and last.hand and last.hand.pinching)
        self._sides[address] = _Observation(sample, elapsed, session, tracking, calibration,
                                            now, _gesture(args, held))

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
            return obs.hand

        return live(LEFT), live(RIGHT)
