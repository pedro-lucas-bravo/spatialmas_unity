"""Companion bridge v1 client. All packets use one IPv4 loopback socket."""

import socket

from pythonosc import osc_bundle_builder, osc_message, osc_message_builder
from pythonosc.parsing.osc_types import ParseError

from swarm import COUNT
from tracking import Tracking


HOST = "127.0.0.1"
IDS = range(1, COUNT + 1)
# Mint, sky and warm coral. The same individual keeps its colour as it moves.
PALETTE = ("83F6CF", "B9F089", "68D7FF", "9CEFF6", "FF9066")


def _message(address, *args):
    builder = osc_message_builder.OscMessageBuilder(address=address)
    for arg in args:
        builder.add_arg(arg)
    return builder.build()


def _positions(ids, points):
    return _message("/world/agents/position/id",
                    *(value for i in ids for value in (i, *points[i - 1])))


def initial_scene(port, points):
    """Keep each batch self-contained and below the UDP payload limit."""
    for start in range(0, COUNT, 8):
        ids = IDS[start:start + 8]
        bundle = osc_bundle_builder.OscBundleBuilder(osc_bundle_builder.IMMEDIATELY)
        # Sphere, teleport, full diameter in mm. Spheres have grabbing off by default.
        bundle.add_content(_message("/world/agents/add/id", 0, 0, 20.0, HOST, port, *ids))
        bundle.add_content(_positions(ids, points))
        bundle.add_content(_message("/agents/color/id",
                                    *(v for i in ids for v in (i, PALETTE[(i - 1) % len(PALETTE)]))))
        bundle.add_content(_message("/world/agents/radius/id",
                                    *(v for i in ids for v in (i, 16.0, 0.12, PALETTE[(i - 1) % len(PALETTE)]))))
        yield bundle.build().dgram


class Bridge:
    def __init__(self, port):
        if not 1024 <= port <= 65535:
            raise ValueError("Choose the local Companion bridge port (1024-65535).")
        self.destination = (HOST, port)
        self.tracking = Tracking()
        self.linked = False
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
            # Grants are head, basic hands, detailed joints, audio.
            if not (args[1] and args[3]):
                raise RuntimeError("Reopen the bridge with Head pose and Detailed hand joints selected.")
        elif address == "/error" and args and args[0] == "/bridge":
            raise RuntimeError("Companion rejected a request. Check the bridge's Rejected count and reason.")
        elif self.linked:
            if address == "/bridge/pong" and not args:
                self._last_ack = now
            else:
                self.tracking.observe(address, args, now)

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
            # Never register with Unity, even if the user accidentally chooses its port.
            pulse = _message("/bridge/ping") if self.linked else _message("/bridge/connect", 1)
            self._send(pulse.dgram)
            self._next_send = now + (1.0 if self.linked else 0.5)

    def create(self, points):
        if not self.linked:
            raise RuntimeError("Wait for Companion before creating the swarm.")
        for data in initial_scene(self.sock.getsockname()[1], points):
            self._send(data)

    def move(self, points):
        if not self.linked:
            raise RuntimeError("The bridge is closed.")
        self._send(_positions(IDS, points).dgram)

    def close(self):
        try:
            if self.linked:
                # Companion owns the per-run ID mapping and scoped cleanup.
                self._send(_message("/bridge/stop").dgram)
        except OSError:
            pass  # The operator may already have stopped the bridge.
        finally:
            self.linked = False
            self.sock.close()
