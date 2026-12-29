"""SpatialMAS display and spatial audio for the polyrhythm controller."""

import math
import secrets
import socket
import sys
import time
from pathlib import Path

from pythonosc import osc_bundle_builder, osc_message_builder, osc_packet
from pythonosc.parsing.osc_types import ParseError

from hand_claps import HandClaps
from shapes import COLORS, NOTES, RADII, cursor_point, shape_points


DIAMETER_MM = 22.0
FLASH_DIAMETER_MM = 36.0
FLASH_SECONDS = 0.044
OUTER_RADIUS_MM = 350.0
CURSOR_HZ = 25
BRIDGE_PING_SECONDS = 5.0


def _message(address, *args):
    builder = osc_message_builder.OscMessageBuilder(address=address)
    for value in args:
        builder.add_arg(value)
    return builder.build()


def _frame(pose):
    """Project head direction onto the floor and fix the board upright in world XYZ."""
    if len(pose) != 7 or not all(isinstance(v, (float, int)) and math.isfinite(v) for v in pose):
        return None
    x, y, z, qx, qy, qz, qw = pose
    if abs(qx*qx + qy*qy + qz*qz + qw*qw - 1.0) > 0.05:
        return None
    fx, fz = 2 * (qx * qz + qw * qy), 1 - 2 * (qx*qx + qy*qy)
    length = math.hypot(fx, fz)
    if length < 0.1:
        return None
    fx, fz = fx / length, fz / length
    return x + 900 * fx, y - 100, z + 900 * fz, fz, -fx


def _color(n, brightness):
    rgb = bytes.fromhex(COLORS[n].lstrip("#"))
    return "".join(f"{round(c * brightness):02x}" for c in rgb)


class SpatialMAS:
    def __init__(self, host, port=None, reply_ip=None, *, companion=False):
        if port is None:
            port = 7010 if companion else 6011
        if companion and (host != "127.0.0.1" or reply_ip is not None or not 1024 <= port <= 65535):
            raise ValueError("Companion requires 127.0.0.1, a local bridge port and automatic replies.")
        self.destination = (socket.gethostbyname(host), port)
        self.companion = companion
        self.bridge_linked = False
        self.reporter = None
        self.pause = None
        self.last_send = None
        self.reply_ip = reply_ip
        self.sock = None
        self.frame = None
        self.last_pose = None
        self.hand_claps = HandClaps()
        self.enabled = {n: True for n in COLORS}
        self.nodes = {}
        self.cursors = {}
        self.cursor_frame = None
        self.edges = []
        self.status_nodes = ()
        self.status_colors = None
        self.playing = {}  # n -> (sounding vertex ID, monotonic end time)

    def _send(self, *messages):
        # All normal beat onsets, including a five-voice downbeat, fit one
        # immediate OSC bundle. Split larger setup/cleanup batches below MTU.
        bundle = osc_bundle_builder.OscBundleBuilder(osc_bundle_builder.IMMEDIATELY)
        size = 16
        for message in messages:
            if size + 4 + message.size > 1400 and size > 16:
                self.sock.sendto(bundle.build().dgram, self.destination)
                bundle = osc_bundle_builder.OscBundleBuilder(osc_bundle_builder.IMMEDIATELY)
                size = 16
            bundle.add_content(message)
            size += 4 + message.size
        if size > 16:
            self.sock.sendto(bundle.build().dgram, self.destination)
            if self.companion:
                self.last_send = time.monotonic()

    def _receive(self):
        data, peer = self.sock.recvfrom(65535)
        if peer[0] != self.destination[0] or (self.companion and peer != self.destination):
            return []
        try:
            return [item.message for item in osc_packet.OscPacket(data).messages]
        except (osc_packet.ParseError, ParseError):
            return []

    def connect(self):
        """Verify the reply address and capture a level-facing pose before placing anything."""
        if self.reply_ip is None:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as route:
                route.connect(self.destination)
                self.reply_ip = route.getsockname()[0]
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            self.sock.bind((self.reply_ip, 0))
            self.reply_port = self.sock.getsockname()[1]
            self.sock.settimeout(0.15)
            acknowledged = False
            deadline = time.monotonic() + 5.0
            next_hello = 0.0
            version = 3
            if self.companion:
                parent = str(Path(__file__).resolve().parents[1])
                if parent not in sys.path:
                    sys.path.insert(0, parent)
                from companion_bridge import PauseControl, ScenarioReporter
                self.pause = PauseControl()
            while time.monotonic() < deadline:
                now = time.monotonic()
                if not acknowledged and now >= next_hello:
                    # An incorrect Companion port must never register this
                    # program as Unity's feedback destination.
                    if self.companion:
                        self._send(_message("/bridge/connect", version))
                        version = max(1, version - 1)
                    else:
                        self._send(_message("/connect", self.reply_ip, self.reply_port))
                    next_hello = now + 0.75
                try:
                    replies = self._receive()
                except socket.timeout:
                    continue
                except ConnectionResetError:
                    if self.companion and not acknowledged:
                        continue
                    raise
                for reply in replies:
                    if self.companion and reply.address == "/bridge/ready":
                        self.pause.ready(reply.params)
                        self.bridge_linked = True
                        if not all(reply.params[i] for i in (1, 2, 4)):
                            raise RuntimeError("In Companion, enable Head pose, Hand positions and pinch, "
                                               "and Spatial audio, then reopen the bridge.")
                        if reply.params[0] >= 2 and self.reporter is None:
                            self.reporter = ScenarioReporter()
                        acknowledged = True
                    elif self.bridge_linked and reply.address == "/bridge/pause":
                        self.pause.receive(reply.params)
                    elif (not self.companion and reply.address == "/test/alive/"
                          and reply.params == [self.reply_ip, self.reply_port, "OK"]):
                        acknowledged = True
                    elif reply.address == "/xr/user/pose":
                        self.frame = _frame(reply.params)
                if acknowledged and self.frame is not None:
                    self.last_pose = time.monotonic()
                    self.sock.setblocking(False)
                    return
            if not acknowledged and self.companion:
                raise TimeoutError("No Companion handshake. Open the OSC bridge and check its local port.")
            if not acknowledged:
                raise TimeoutError("No SpatialMAS handshake. Check the app, host, port and laptop reply address.")
            raise TimeoutError("No usable head pose. Enable pose streaming, look forward, and try again.")
        except Exception:
            self.close()
            raise

    @property
    def paused(self):
        return self.bridge_linked and self.pause.requested

    def confirm_pause(self, now):
        if self.bridge_linked:
            data = self.pause.acknowledgement(now)
            if data is not None:
                self.sock.sendto(data, self.destination)

    def describe(self, now, bpm, phase, level, clap_input):
        if self.bridge_linked and self.reporter is not None:
            data = self.reporter.packet(now, "Polyrhythms", phase.title(), {
                "Tempo": f"{bpm} BPM", "Level": str(level), "Clap input": clap_input,
                "Active layers": ", ".join(str(n) for n, on in self.enabled.items() if on) or "None",
            })
            if data is not None:
                self.sock.sendto(data, self.destination)  # Standalone, never part of a headset bundle.

    def _position(self, n, point, toward_viewer=0.0):
        radius = OUTER_RADIUS_MM * RADII[n]
        return self._board_position(point[0] * radius, point[1] * radius, toward_viewer)

    def _board_position(self, horizontal, vertical, toward_viewer=0.0):
        x, y, z, right_x, right_z = self.frame
        return (x + right_x * horizontal + right_z * toward_viewer,
                y + vertical,
                z + right_z * horizontal - right_x * toward_viewer)

    def _cursor_style(self, n):
        cursor = self.cursors[n]
        brightness = 1.0 if self.enabled[n] else 0.3
        color = _color(n, brightness)
        return [
            _message("/agents/color/id", cursor, color),
            _message("/world/agents/radius/id", cursor, 17.0, 0.22 if self.enabled[n] else 0.07, color),
        ]

    def show_phase(self, phase, now):
        """Move all five visual cursors in one OSC message, capped at 25 Hz."""
        frame = math.floor(now * CURSOR_HZ)
        if frame == self.cursor_frame:
            return
        positions = []
        for n, cursor in self.cursors.items():
            pos = self._position(n, cursor_point(n, phase), toward_viewer=16.0)
            positions.extend((cursor, *pos))
        self._send(_message("/world/agents/position/id", *positions))
        self.cursor_frame = frame

    def _node_colors(self, n, brightness):
        color = _color(n, brightness)
        pairs = [value for vertex in self.nodes[n] for value in (vertex, color)]
        return _message("/agents/color/id", *pairs)

    def _idle_brightness(self, n):
        return 0.65 if self.enabled[n] else 0.30

    def setup(self):
        """Create our five paths in a manually selected, empty External OSC scene."""
        if self.frame is None or self.nodes:
            raise RuntimeError("Connect before setting up the scene, and set it up only once.")
        base = 10_000 + secrets.randbelow(1_000_000)
        for n in COLORS:
            path = [self._position(n, point) for point in shape_points(n)]
            vertices = (path[0], path[-1]) if n == 2 else path
            ids = tuple(base + 100*n + i for i in range(n))
            self.nodes[n] = ids
            for vertex, pos in zip(ids, vertices):
                # Each packet contains a complete node. A zero-sustain envelope
                # also releases the sound if a UDP note-off is lost.
                self._send(
                    _message("/world/agents/add/id", 0, 0, DIAMETER_MM, self.reply_ip, self.reply_port, vertex),
                    _message("/world/agents/position/id", vertex, *pos),
                    _message("/agents/color/id", vertex, _color(n, self._idle_brightness(n))),
                    _message("/agents/audio/synth/add/id", vertex),
                    *(_message("/agents/audio/synth/param_val", vertex, cc, value)
                      for cc, value in ((16, 0.21), (82, 0.002), (83, 0.054), (85, 0.0), (17, 0.016), (19, 0.03))),
                )
            cursor = base + 700 + n
            self.cursors[n] = cursor
            self._send(
                _message("/world/agents/add/id", 0, 0, 15.0, self.reply_ip, self.reply_port, cursor),
                _message("/world/agents/position/id", cursor, *self._position(n, (0, 1), toward_viewer=16.0)),
                _message("/agents/audio/mute", cursor, 1),
                *self._cursor_style(n),
            )
            # The two-beat path is an open semicircle. Other outlines close
            # from the last vertex to the first. Unity sets the arrow material.
            segments = zip(path, path[1:] if n == 2 else path[1:] + path[:1])
            edges = []
            for start, end in segments:
                edge = base + 1000 + len(self.edges)
                self.edges.append(edge)
                edges.append(_message("/world/environment/set_arrow", edge, *start, *end, 6.0))
            self._send(*edges)

        # The bridge exposes no world text endpoint. Ten passive dots carry
        # the count-in, active-trial cue, and a ten-percent-resolution result.
        self.status_nodes = tuple(base + 800 + i for i in range(10))
        positions = []
        for index, node in enumerate(self.status_nodes):
            positions.extend((node, *self._board_position((index - 4.5) * 27, -405)))
        self._send(
            _message("/world/agents/add/id", 0, 0, 16.0, self.reply_ip, self.reply_port, *self.status_nodes),
            _message("/world/agents/position/id", *positions),
            *(_message("/agents/audio/mute", node, 1) for node in self.status_nodes),
        )
        self.show_status("preview")

    def show_status(self, state, percent=None):
        """Show the trial cue or rounded score below the MR board."""
        colors = ["424956"] * 10
        if state == "countdown":
            colors = ["edae42"] * 10
        elif state == "trial":
            colors[4:6] = ["44f6a6"] * 2
        elif state in ("feedback", "complete") and percent is not None:
            filled = max(0, min(10, math.floor(percent / 10 + 0.5)))
            colors = ["44f6a6"] * filled + ["743d42"] * (10 - filled)
        if colors != self.status_colors and self.status_nodes:
            pairs = [value for pair in zip(self.status_nodes, colors) for value in pair]
            self._send(_message("/agents/color/id", *pairs))
            self.status_colors = colors

    def _end_pulse(self, n):
        vertex, _ = self.playing.pop(n)
        return [
            _message("/agents/audio/synth/note", vertex, 0, NOTES[n], 0),
            _message("/world/agents/size/id", vertex, DIAMETER_MM),
            self._node_colors(n, self._idle_brightness(n)),
        ]

    def set_enabled(self, n, enabled):
        self.enabled[n] = enabled
        if n in self.nodes:
            lighting = (self._end_pulse(n) if n in self.playing
                        else [self._node_colors(n, self._idle_brightness(n))])
            self._send(*lighting, *self._cursor_style(n))

    def beats(self, hits, now):
        commands = []
        for n, step in hits:
            if not self.enabled[n]:
                continue
            if n in self.playing:
                commands.extend(self._end_pulse(n))
            vertex = self.nodes[n][step]
            commands.extend((
                _message("/agents/audio/synth/note", vertex, 0, NOTES[n], 116 if step == 0 else 88),
                _message("/world/agents/size/id", vertex, FLASH_DIAMETER_MM),
                self._node_colors(n, 1.0),
            ))
            self.playing[n] = vertex, now + FLASH_SECONDS
        self._send(*commands)

    def hands_ready(self, now):
        return self.hand_claps.ready(now)

    def tick(self, now):
        """Update live OSC and return clap times on the laptop's monotonic clock."""
        # Score review can last much longer than Companion's idle timeout.
        # Keep the route alive without adding messages to active beat traffic.
        if self.bridge_linked and now - self.last_send >= BRIDGE_PING_SECONDS:
            self._send(_message("/bridge/ping"))
        expired = [n for n, (_, until) in self.playing.items() if until <= now]
        self._send(*(message for n in expired for message in self._end_pulse(n)))
        # Continuing feedback checks headset liveness; it never moves the board.
        claps = []
        for _ in range(64):
            try:
                replies = self._receive()
            except BlockingIOError:
                break
            for reply in replies:
                if self.companion and reply.address == "/error" and reply.params[:1] == ["/bridge"]:
                    reason = reply.params[1] if len(reply.params) > 1 else "Check the bridge in Companion."
                    raise RuntimeError(f"Companion rejected a command. {reason}")
                if self.bridge_linked and reply.address == "/bridge/pause":
                    self.pause.receive(reply.params)
                elif reply.address == "/xr/user/pose":
                    self.last_pose = now
                    self.hand_claps.head(reply.params, now)
                elif reply.address == "/xr/hands/pose" and self.hand_claps.hand(reply.params, now):
                    claps.append(now)
        if now - self.last_pose > 5:
            raise TimeoutError("SpatialMAS stopped sending head poses. Check the headset and reconnect.")
        return claps

    def silence(self):
        self._send(*(message for n in list(self.playing) for message in self._end_pulse(n)))

    def close(self):
        if self.sock is None:
            return
        try:
            if self.nodes:
                ids = ([i for nodes in self.nodes.values() for i in nodes]
                       + list(self.cursors.values()) + list(self.status_nodes))
                cleanup = [_message("/agents/audio/synth/remove/id", *ids),
                           _message("/agents/remove/id", *ids)]
                cleanup.extend(_message("/arrow/remove", i) for i in self.edges)
                # Removal by ID is idempotent, so repeat once over UDP.
                for _ in range(2):
                    self._send(*cleanup)
            if self.bridge_linked:
                self._send(_message("/bridge/stop"))
        finally:
            self.sock.close()
            self.sock = self.frame = None
            self.bridge_linked = False
            self.pause = self.reporter = None
            self.last_send = None
            self.nodes.clear()
            self.cursors.clear()
            self.cursor_frame = None
            self.status_nodes = ()
            self.status_colors = None
            self.edges.clear()
            self.playing.clear()
            self.hand_claps = HandClaps()
