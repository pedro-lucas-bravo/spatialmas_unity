"""Companion bridge v3 client with v2/v1 fallback. One IPv4 loopback socket."""

import socket

from pythonosc import osc_bundle_builder, osc_message, osc_message_builder
from pythonosc.parsing.osc_types import ParseError

HOST = "127.0.0.1"
SYNTH = "/agents/audio/synth/"
MAX_VOICES = 4
RELEASE_SECONDS = 0.025


def message(address, *args):
    builder = osc_message_builder.OscMessageBuilder(address=address)
    for arg in args:
        builder.add_arg(arg)
    return builder.build()


def _pluck(agent, note, velocity, decay, volume, waveform, cutoff, visuals):
    # Every sphere already has a spatial synth. Never unmute a paused scene.
    # Keep envelope and trigger together: a lost note-off cannot sustain a tone.
    bundle = osc_bundle_builder.OscBundleBuilder(osc_bundle_builder.IMMEDIATELY)
    controls = ((1, waveform), (16, 0.20 * volume), (82, 0.008), (83, decay),
                (85, 0.0), (17, RELEASE_SECONDS), (93, cutoff), (18, 0.707), (19, 0.0))
    for cc, value in controls:
        bundle.add_content(message(SYNTH + "param_val", agent, cc, value))
    for visual in visuals:
        bundle.add_content(visual)
    bundle.add_content(message(SYNTH + "note", agent, 0, note, velocity))
    return bundle.build().dgram


class PauseControl:
    """Accept absolute states from one bridge run. Acknowledge only after applying them."""

    def __init__(self):
        self.run = None
        self.revision = 0
        self.requested = False
        self.local = False
        self._serial = 0
        self._owed = False
        self._repeat = float("inf")

    def ready(self, args):
        if (not args or any(type(v) is not int for v in args) or args[0] not in (1, 2, 3)
                or len(args) != (8 if args[0] == 3 else 5)
                or any(v not in (0, 1) for v in args[1:5])):
            raise RuntimeError("Unsupported Companion bridge reply. Check the bridge version.")
        if args[0] == 3:
            run, revision, paused = args[5:]
            if run < 1 or revision < 1 or paused not in (0, 1) or self.run not in (None, run):
                raise RuntimeError("Unsupported or changed Companion pause session.")
            self.run = run
            self.receive(args[5:])

    def receive(self, args):
        if self.run is None or len(args) != 3 or any(type(v) is not int for v in args):
            return
        run, revision, paused = args
        if run != self.run or revision < self.revision or paused not in (0, 1):
            return
        if revision == self.revision and paused != self.requested:
            return
        self.revision = revision
        self.requested = bool(paused)
        self._owed = True  # A duplicate request can repair a lost reply.

    def acknowledgement(self, now, local=False):
        if self.run is None or (not self._owed and self.local == local and now < self._repeat):
            return None
        self._owed = False
        self.local = local
        self._serial += 1
        self._repeat = now + 2.0  # Repair a lost local hold or release.
        return message("/bridge/paused", self.run, self.revision, int(self.requested),
                       self._serial, int(local)).dgram


class MotionClock:
    """Exclude holds from simulation time while network deadlines use wall elapsed time."""

    def __init__(self):
        self.since = None
        self.excluded = 0.0

    def update(self, now, paused):
        if paused:
            if self.since is None:
                self.since = now
            return self.since - self.excluded
        if self.since is not None:
            self.excluded += now - self.since
            self.since = None
        return now - self.excluded


class ScenarioReporter:
    """Report only settings, never participant observations. Companion keeps these locally."""

    def __init__(self):
        self._revision = 0
        self._last = None
        self._sent = -float("inf")

    def packet(self, now, name, condition, parameters):
        # Coalesce slider drags. Repeat the latest revision to repair UDP loss.
        if now - self._sent < 0.10:
            return None
        fields = (name, condition, *(str(v) for item in parameters.items() for v in item))
        if fields != self._last:
            self._last = fields
            self._revision += 1
        elif now - self._sent < 2.0:
            return None
        self._sent = now
        return message("/bridge/scenario", self._revision, *fields).dgram


class BridgeClient:
    """Subclass for one controller. Only the bridge may register with SpatialMAS."""

    # All protocol versions share the same four grants.
    grants = ("Head pose", "Hand positions and pinch", "Detailed hand joints", "Spatial audio")
    required = ()

    def __init__(self, port):
        if not 1024 <= port <= 65535:
            raise ValueError("Choose the local Companion bridge port (1024-65535).")
        self.destination = (HOST, port)
        self.linked = False
        self.basic_hands = False
        self.audio = False
        self._voices = {}
        self._reporter = None
        self.pause = PauseControl()
        self._version = 3
        self._started = None
        self._next_send = 0.0
        self._last_ack = 0.0
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            self.sock.bind((HOST, 0))
            self.sock.setblocking(False)
        except OSError:
            self.sock.close()
            raise

    def _send(self, data):
        self.sock.sendto(data, self.destination)

    def discard_backlog(self):
        # Poses are undated. Pause requests have a run and revision, so a
        # controller stall must not discard them along with stale hand input.
        for _ in range(512):
            try:
                data, peer = self.sock.recvfrom(2048)
            except (BlockingIOError, ConnectionResetError):
                break
            if self.linked and peer == self.destination and data.startswith(b"/bridge/pause\0"):
                try:
                    self.pause.receive(osc_message.OscMessage(data).params)
                except (osc_message.ParseError, ParseError):
                    continue

    def _reply(self, msg, now):
        address, args = msg.address, msg.params
        if address == "/bridge/ready":
            self.pause.ready(args)
            self.linked = True
            self._last_ack = now
            granted = {name for name, flag in zip(self.grants, args[1:5]) if flag}
            if not granted.issuperset(self.required):
                names = " and ".join(self.required)
                raise RuntimeError(f"Reopen the bridge with {names} selected.")
            self.basic_hands, self.audio = bool(args[2]), bool(args[4])
            if args[0] >= 2 and self._reporter is None:
                self._reporter = ScenarioReporter()
        elif address == "/error" and args and args[0] == "/bridge":
            raise RuntimeError("Companion rejected a request. Check the bridge's Rejected count and reason.")
        elif self.linked:
            if address == "/bridge/pong" and not args:
                self._last_ack = now
            elif address == "/bridge/pause":
                self.pause.receive(args)
            else:
                self.observe(address, args, now)

    def poll(self, now):
        if self._started is None:
            self._started = now
        # Drain every frame, bounding work if local traffic overwhelms the socket.
        for _ in range(128):
            try:
                data, peer = self.sock.recvfrom(2048)
            except BlockingIOError:
                break
            except ConnectionResetError:
                if not self.linked:  # Windows may report an unopened UDP port.
                    break
                raise ConnectionError("Companion closed the bridge.") from None
            if peer != self.destination:
                continue
            try:
                msg = osc_message.OscMessage(data)
            except (osc_message.ParseError, ParseError):
                continue
            self._reply(msg, now)
        if self.linked and now - self._last_ack > 3.5:
            raise TimeoutError("Companion stopped answering. Check the headset and reopen the bridge.")
        if not self.linked and now - self._started > 6:
            raise TimeoutError(f"Open the Companion OSC bridge on port {self.destination[1]} and try again.")
        if now >= self._next_send:
            # Never register with SpatialMAS, even if the user accidentally chooses its port.
            pulse = message("/bridge/ping") if self.linked else message("/bridge/connect", self._version)
            self._version = max(1, self._version - 1)
            self._send(pulse.dgram)
            self._next_send = now + (1.0 if self.linked else 0.5)

    def confirm_pause(self, now, local=False):
        data = self.pause.acknowledgement(now, local)
        if data is not None:
            self._send(data)

    def describe(self, now, name, condition, parameters):
        if self.linked and self._reporter is not None:
            data = self._reporter.packet(now, name, condition, parameters)
            if data is not None:
                self._send(data)

    def observe(self, address, args, now):
        """Read controller-specific feedback only after the grant check."""
        raise NotImplementedError

    def release(self, now=float("inf"), *, interrupt=()):
        """End due or interrupted voices, or all voices on pause, mute or shutdown."""
        for agent, (note, deadline) in list(self._voices.items()):
            if now >= deadline or agent in interrupt:
                bundle = osc_bundle_builder.OscBundleBuilder(osc_bundle_builder.IMMEDIATELY)
                bundle.add_content(message(SYNTH + "note", agent, 0, note, 0))
                bundle.add_content(message(SYNTH + "param_val", agent, 16, 0.0))
                self._send(bundle.build().dgram)
                del self._voices[agent]

    def play_note(self, agent, note, velocity, decay, volume, now, *,
                  waveform=0.0, cutoff=4500.0, visuals=()):
        """Play a short, self-decaying cue through an existing sphere's synth."""
        if not self.linked or not self.audio or not 0 < volume <= 1:
            return False
        if agent not in self._voices and len(self._voices) >= MAX_VOICES:
            return False
        self._send(_pluck(agent, note, velocity, decay, volume, waveform, cutoff, visuals))
        self._voices[agent] = (note, now + decay + RELEASE_SECONDS)
        return True

    def close(self):
        try:
            if self.linked:
                try:
                    self.release()
                finally:
                    # Companion owns the per-run ID mapping and scoped cleanup.
                    self._send(message("/bridge/stop").dgram)
        except OSError:
            pass  # The operator may already have stopped the bridge.
        finally:
            self.linked = False
            self.sock.close()
