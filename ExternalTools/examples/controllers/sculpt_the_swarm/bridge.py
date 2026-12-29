"""Sculpt the Swarm scene and pose messages on the local Companion bridge."""

import sys
from pathlib import Path

from feedback import light
from pythonosc import osc_bundle_builder
from sound import tone
from swarm import COUNT
from tracking import POSE, Tracking

# Keep the examples runnable as plain files without installing a package.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from companion_bridge import HOST, BridgeClient, message

IDS = range(1, COUNT + 1)
REST = {i: light(i) for i in IDS}


def _positions(ids, points):
    return message("/world/agents/position/id",
                    *(value for i in ids for value in (i, *points[i - 1])))


def _visuals(ids, lights):
    """The core can brighten, while the halo keeps the agent's identifying colour."""
    cores = []
    halos = []
    for i in ids:
        value = lights.get(i, REST[i])
        cores.extend((i, value.core))
        halos.extend((i, value.radius, value.alpha, tone(i).color))
    return message("/agents/color/id", *cores), message("/world/agents/radius/id", *halos)


def initial_scene(port, points, lights):
    """Keep each batch self-contained and below the UDP payload limit."""
    for start in range(0, COUNT, 8):
        ids = IDS[start:start + 8]
        bundle = osc_bundle_builder.OscBundleBuilder(osc_bundle_builder.IMMEDIATELY)
        # Sphere, teleport, full diameter in mm. Spheres have grabbing off by default.
        bundle.add_content(message("/world/agents/add/id", 0, 0, 20.0, HOST, port, *ids))
        bundle.add_content(_positions(ids, points))
        for visual in _visuals(ids, lights):
            bundle.add_content(visual)
        yield bundle.build().dgram


class Bridge(BridgeClient):
    required = ("Head pose", "Detailed hand joints")

    def __init__(self, port):
        super().__init__(port)
        self.tracking = Tracking()
        self._shown = {}
        self._retry = set()

    def observe(self, address, args, now):
        if address != POSE or self.basic_hands:
            self.tracking.observe(address, args, now)

    def create(self, points):
        if not self.linked:
            raise RuntimeError("Wait for Companion before creating the swarm.")
        for data in initial_scene(self.sock.getsockname()[1], points, self._shown):
            self._send(data)

    def move(self, points):
        if not self.linked:
            raise RuntimeError("The bridge is closed.")
        self._send(_positions(IDS, points).dgram)

    def play(self, cue, volume, now, onset=None):
        """Keep the initial flash and the corresponding note in one immediate bundle."""
        agent = cue.agent
        visuals = _visuals([agent], {agent: onset}) if onset else ()
        sent = self.play_note(agent, cue.note, cue.velocity, cue.decay, volume, now,
                              waveform=cue.waveform, cutoff=tone(agent).cutoff, visuals=visuals)
        if sent and onset:
            self._shown[agent] = onset
        return sent

    def clear_lights(self):
        # Finish the reset before switching trials or pausing. Never send a
        # delayed visual change into a new motion-only or sound-only trial.
        if self._shown or self._retry:
            self.show({})
            if self._retry:
                self.show({})

    def show(self, lights):
        """Batch only changed agents and repeat a return to rest once in case of loss."""
        retired = self._shown.keys() - lights.keys()
        changed = {i for i, value in lights.items() if self._shown.get(i) != value}
        ids = sorted(changed | retired | (self._retry - lights.keys()))
        for start in range(0, len(ids), 24):
            bundle = osc_bundle_builder.OscBundleBuilder(osc_bundle_builder.IMMEDIATELY)
            for visual in _visuals(ids[start:start+24], lights):
                bundle.add_content(visual)
            self._send(bundle.build().dgram)
        self._shown = lights.copy()
        self._retry = retired
