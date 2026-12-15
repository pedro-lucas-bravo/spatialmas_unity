"""Detect one closing gesture per separation of two SpatialMAS hand roots."""

import math


class HandClaps:
    CLOSE_MM = 120
    OPEN_MM = 190
    MIN_CLOSING_MM_S = 180
    MAX_PAIR_GAP = 0.15
    MAX_FRAME_SPAN = 0.055

    def __init__(self):
        self.frame_time = None
        self.fallback = ()
        self.hands = {}
        self._lose_pair()

    def _lose_pair(self):
        self.last_pair = None
        self.distance = None
        self.armed = False

    def ready(self, now):
        return self.last_pair is not None and 0 <= now - self.last_pair <= self.MAX_PAIR_GAP

    def head(self, args, now):
        """Unity emits a head pose, then both hands, for each telemetry frame."""
        self.hands.clear()
        self.frame_time = None
        if len(args) != 7 or not all(isinstance(v, (float, int)) and math.isfinite(v) for v in args):
            self._lose_pair()
            return
        x, y, z, qx, qy, qz, qw = args
        if abs(qx*qx + qy*qy + qz*qz + qw*qw - 1) > 0.05:
            self._lose_pair()
            return
        # XRUserEmbodimentBridge substitutes these camera-local positions
        # independently when a hand is untracked. The OSC packet has no flag.
        # Rotate each offset by the full head quaternion, including pitch.
        def fallback_for(dx):
            dy, dz = -150, 450
            tx = 2 * (qy * dz - qz * dy)
            ty = 2 * (qz * dx - qx * dz)
            tz = 2 * (qx * dy - qy * dx)
            return (x + dx + qw*tx + qy*tz - qz*ty,
                    y + dy + qw*ty + qz*tx - qx*tz,
                    z + dz + qw*tz + qx*ty - qy*tx)

        self.fallback = (fallback_for(-200), fallback_for(200))
        self.frame_time = now

    def hand(self, args, now):
        """Return True once on approach. Evaluate at most one pair per head sample."""
        if self.frame_time is None:
            return False
        if not 0 <= now - self.frame_time <= self.MAX_FRAME_SPAN:
            self._lose_pair()
            self.frame_time = None
            return False
        if len(args) != 5 or args[0] not in (0, 1):
            return False
        which = int(args[0])
        position = args[1:4]
        if (not all(isinstance(v, (float, int)) and math.isfinite(v) for v in position)
                or math.dist(position, self.fallback[which]) <= 10):
            self.frame_time = None
            self._lose_pair()
            return False
        self.hands[which] = position
        if len(self.hands) < 2:
            return False
        self.frame_time = None
        distance = math.dist(self.hands[0], self.hands[1])
        clap = False
        if not self.ready(now):
            self.armed = False
        if distance >= self.OPEN_MM:
            self.armed = True
        elif distance <= self.CLOSE_MM and self.armed:
            elapsed = now - self.last_pair
            clap = elapsed > 0 and self.distance - distance >= self.MIN_CLOSING_MM_S * elapsed
            self.armed = False
        self.last_pair, self.distance = now, distance
        return clap
