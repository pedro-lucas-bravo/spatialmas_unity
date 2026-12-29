"""Companion bridge v1 client. All packets use one IPv4 loopback socket."""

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


class BridgeClient:
    """Subclass for one controller. Only the bridge may register with SpatialMAS."""

    # Field order in /bridge/ready v1, after the protocol version.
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
        for _ in range(512):
            try:
                self.sock.recvfrom(2048)
            except (BlockingIOError, ConnectionResetError):
                break

    def _reply(self, msg, now):
        address, args = msg.address, msg.params
        if address == "/bridge/ready":
            if (len(args) != 5 or args[0] != 1
                    or any(type(v) is not int or v not in (0, 1) for v in args)):
                raise RuntimeError("Unsupported Companion bridge reply. Check the bridge version.")
            self.linked = True
            self._last_ack = now
            granted = {name for name, flag in zip(self.grants, args[1:]) if flag}
            if not granted.issuperset(self.required):
                names = " and ".join(self.required)
                raise RuntimeError(f"Reopen the bridge with {names} selected.")
            self.basic_hands, self.audio = bool(args[2]), bool(args[4])
        elif address == "/error" and args and args[0] == "/bridge":
            raise RuntimeError("Companion rejected a request. Check the bridge's Rejected count and reason.")
        elif self.linked:
            if address == "/bridge/pong" and not args:
                self._last_ack = now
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
            pulse = message("/bridge/ping") if self.linked else message("/bridge/connect", 1)
            self._send(pulse.dgram)
            self._next_send = now + (1.0 if self.linked else 0.5)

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
