"""Sculpt the Swarm scene and pose messages on the local Companion bridge."""

from pathlib import Path
import sys

from pythonosc import osc_bundle_builder

from swarm import COUNT
from tracking import POSE, Tracking

# Keep the examples runnable as plain files without installing a package.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from companion_bridge import BridgeClient, HOST, message


IDS = range(1, COUNT + 1)
# Mint, sky and warm coral. The same individual keeps its colour as it moves.
PALETTE = ("83F6CF", "B9F089", "68D7FF", "9CEFF6", "FF9066")


def _positions(ids, points):
    return message("/world/agents/position/id",
                    *(value for i in ids for value in (i, *points[i - 1])))


def initial_scene(port, points):
    """Keep each batch self-contained and below the UDP payload limit."""
    for start in range(0, COUNT, 8):
        ids = IDS[start:start + 8]
        bundle = osc_bundle_builder.OscBundleBuilder(osc_bundle_builder.IMMEDIATELY)
        # Sphere, teleport, full diameter in mm. Spheres have grabbing off by default.
        bundle.add_content(message("/world/agents/add/id", 0, 0, 20.0, HOST, port, *ids))
        bundle.add_content(_positions(ids, points))
        bundle.add_content(message("/agents/color/id",
                                    *(v for i in ids for v in (i, PALETTE[(i - 1) % len(PALETTE)]))))
        bundle.add_content(message("/world/agents/radius/id",
                                    *(v for i in ids for v in (i, 16.0, 0.12, PALETTE[(i - 1) % len(PALETTE)]))))
        yield bundle.build().dgram


class Bridge(BridgeClient):
    required = ("Head pose", "Detailed hand joints")

    def __init__(self, port):
        super().__init__(port)
        self.tracking = Tracking()

    def observe(self, address, args, now):
        if address != POSE or self.basic_hands:
            self.tracking.observe(address, args, now)

    def create(self, points):
        if not self.linked:
            raise RuntimeError("Wait for Companion before creating the swarm.")
        for data in initial_scene(self.sock.getsockname()[1], points):
            self._send(data)

    def move(self, points):
        if not self.linked:
            raise RuntimeError("The bridge is closed.")
        self._send(_positions(IDS, points).dgram)

    def play(self, cue, volume, now):
        self.play_note(cue.agent, cue.note, cue.velocity, cue.decay, volume, now)
