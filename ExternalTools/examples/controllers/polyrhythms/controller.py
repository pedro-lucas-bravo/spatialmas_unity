#!/usr/bin/env python3
"""Conduct five polyrhythms in SpatialMAS and clap along through five levels."""

import argparse
import sys
import time
import tkinter as tk
from tkinter import messagebox, ttk

from rhythm_engine import LAYERS, RhythmEngine
from shapes import COLORS, NAMES, RADII, cursor_point, shape_points


PAPER = "#f5f3ec"
INK = "#172723"
BOARD = "#152421"
DIM = "#51625d"


def shade(color, strength):
    rgb = bytes.fromhex(color.lstrip("#"))
    return "#" + "".join(f"{int(c * strength):02x}" for c in rgb)


class Board(tk.Canvas):
    def __init__(self, parent):
        super().__init__(parent, bg=BOARD, highlightthickness=0, width=330, height=280)
        self.bind("<Configure>", self.layout)
        self.radius = 0

    def point(self, n, point):
        r = self.radius * RADII[n]
        return self.cx + r * point[0], self.cy - r * point[1]

    def layout(self, event):
        self.delete("all")
        self.cx, self.cy = event.width / 2, event.height / 2
        self.radius = max(1, min(self.cx - 20, self.cy - 18))
        self.create_line(self.cx, self.cy, self.cx, self.cy - self.radius,
                         fill="#55615b", dash=(2, 5))
        for n in reversed(LAYERS):
            path = [self.point(n, p) for p in shape_points(n)]
            outline = path if n == 2 else path + path[:1]
            self.create_line(*[v for p in outline for v in p], fill=COLORS[n],
                             tags=f"path{n}", width=2)
            for x, y in ((path[0], path[-1]) if n == 2 else path):
                self.create_oval(x-3, y-3, x+3, y+3, outline="", fill=COLORS[n], tags=f"node{n}")
            self.create_oval(0, 0, 0, 0, outline="", fill=COLORS[n], tags=f"cursor{n}")
        self.create_oval(self.cx-4, self.cy-4, self.cx+4, self.cy+4,
                         outline="", fill="#698077", tags="downbeat")

    def draw(self, phase, enabled, flashes, running, now):
        if self.radius <= 0:
            return
        for n in LAYERS:
            color = COLORS[n]
            flashing = running and enabled[n] and now < flashes[n]
            self.itemconfigure(f"path{n}", fill=color if flashing else shade(color, .70 if enabled[n] else .30),
                               width=3 if flashing else 2)
            self.itemconfigure(f"node{n}", fill=color if enabled[n] else shade(color, .48))
            x, y = self.point(n, cursor_point(n, phase))
            r = 7 if flashing else 4
            self.coords(f"cursor{n}", x-r, y-r, x+r, y+r)
            self.itemconfigure(f"cursor{n}", fill="#fff9df" if flashing else color,
                               state="normal" if enabled[n] else "hidden")
        self.itemconfigure("downbeat", fill="#fff9df" if running and phase < .10 else "#698077")


class Controller:
    def __init__(self, root, output, mode, clock=time.monotonic, *, microphone=None, input_error=None):
        self.root, self.output, self.clock = root, output, clock
        self.scene = output if hasattr(output, "show_phase") else None
        self.microphone = microphone
        self.input_error = input_error
        self.engine = RhythmEngine(clock(), settle_seconds=microphone.settle_seconds if microphone else 0)
        self.lead_clock = None
        self.deadline = None
        self.next_display = 0.0
        self.enabled = {n: n in (2, 3) for n in LAYERS}
        self.flashes = dict.fromkeys(LAYERS, 0.0)
        self.last_clap = float("-inf")
        self.paused_at = None
        self.accept_after = float("-inf")
        self.claps = 0
        self.error = None

        root.title("Polyrhythms · Clap along · SpatialMAS")
        root.configure(bg=PAPER)
        root.minsize(740, 570)
        root.geometry("900x630")
        body = tk.Frame(root, bg=PAPER, padx=20, pady=16)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(1, weight=1)
        title = tk.Frame(body, bg=PAPER)
        title.grid(row=0, columnspan=2, sticky="ew", pady=(0, 12))
        tk.Label(title, text="Polyrhythms", font=("Segoe UI", 24, "bold"),
                 fg=INK, bg=PAPER).pack(side="left")
        tk.Label(title, text=mode, fg=DIM, bg=PAPER).pack(side="right")
        self.board = Board(body)
        self.board.grid(row=1, column=0, sticky="nsew", padx=(0, 20))
        controls = tk.Frame(body, bg=PAPER)
        controls.grid(row=1, column=1, sticky="news")

        def label(parent, text, bold=False):
            return tk.Label(parent, text=text, bg=PAPER, fg=INK, anchor="w",
                            font=("Segoe UI", 11, "bold" if bold else "normal"))

        label(controls, "Voices", True).pack(fill="x")
        self.buttons = {}
        for n in LAYERS:
            row = tk.Frame(controls, bg=PAPER)
            row.pack(fill="x", pady=(3, 0))
            tk.Frame(row, width=7, bg=COLORS[n]).pack(side="left", fill="y")
            self.buttons[n] = tk.Button(row, anchor="w", width=24, relief="flat",
                                        command=lambda n=n: self.set_voice(n, not self.enabled[n]))
            self.buttons[n].pack(side="left", expand=True, fill="x")
            self.set_voice(n, self.enabled[n])

        self.tempo_label = label(controls, "60 BPM · cycles per minute", True)
        self.tempo_label.pack(fill="x", pady=(12, 0))
        self.slider = tk.Scale(controls, from_=40, to=160, orient="horizontal", showvalue=False,
                               bg=PAPER, highlightthickness=0, troughcolor="#cbd7cf",
                               resolution=1, command=self.change_tempo)
        self.slider.set(60)
        self.slider.pack(fill="x")
        self.action = tk.Button(controls, text="Accept tempo & start", bg=INK, fg="white",
                                activebackground="#315349", activeforeground="white",
                                relief="flat", pady=6, command=self.action_clicked)
        self.action.pack(fill="x", pady=6)

        self.input_hint = label(body, input_error or "")
        self.input_hint.configure(wraplength=700, justify="left")
        self.input_hint.grid(row=2, columnspan=2, sticky="ew", pady=(8, 0))
        if input_error:
            self.action.configure(state="disabled")
        self.status = label(body, "Try a practice clap, then accept a tempo to begin.", True)
        self.status.grid(row=3, columnspan=2, sticky="ew", pady=(2, 6))
        columns = ("level", "score", "hits", "misses", "extra", "error")
        self.results = ttk.Treeview(body, columns=columns, show="headings", height=5, selectmode="none")
        for key, name, width in zip(columns, ("Level", "Score", "Matched beats", "Missed", "Extra claps", "Mean error*"),
                                    (135, 68, 105, 55, 70, 94)):
            self.results.heading(key, text=name)
            self.results.column(key, width=width, anchor="center", minwidth=40)
        self.results.grid(row=4, columnspan=2, sticky="ew")
        label(body, "* Absolute timing difference for matched claps, in milliseconds.").grid(
            row=5, columnspan=2, sticky="w", pady=(2, 0))

        root.protocol("WM_DELETE_WINDOW", root.destroy)
        # Tk normally just prints callback failures; terminate and let main
        # perform scoped cleanup if the live transport fails.
        root.report_callback_exception = self.callback_error
        self.pulse_job = root.after(0, self.pulse)
        root.bind("<Destroy>", self.cancel_pulse)

    def cancel_pulse(self, event):
        if event.widget is self.root and self.pulse_job is not None:
            self.root.after_cancel(self.pulse_job)
            self.pulse_job = None

    def callback_error(self, typ, value, traceback):
        self.error = value
        self.root.quit()

    def set_voice(self, n, enabled):
        self.enabled[n] = enabled
        if self.output is not None:
            self.output.set_enabled(n, enabled)
        self.buttons[n].configure(text=f"{n}   {NAMES[n]}   ·   {'On' if enabled else 'Muted'}",
                                  fg=INK if enabled else DIM, bg="#d9e3dc" if enabled else "#e8e9e2")
        self.flashes[n] = 0

    def change_tempo(self, value):
        if self.paused_at is None and self.engine.state == "preview" and self.lead_clock is None:
            self.engine.set_tempo(int(value), self.clock())
            self.tempo_label.configure(text=f"{value} BPM · cycles per minute")

    def clear_notes(self):
        if self.output is not None:
            self.output.silence()
        self.flashes = dict.fromkeys(LAYERS, 0.0)

    def action_clicked(self):
        if self.paused_at is not None:
            return
        now = self.clock()
        if self.engine.state == "preview" and self.lead_clock is None:
            self.results.delete(*self.results.get_children())
            self.saved_mix = self.enabled.copy()
            self.slider.configure(state="disabled")
            self.action.configure(text="End run")
            self.count_in(now, 2)
        else:
            self.clear_notes()
            self.lead_clock = self.deadline = None
            self.engine.preview(now)
            if self.scene:
                self.scene.show_status("preview")
            for n, enabled in self.saved_mix.items():
                self.set_voice(n, enabled)
            self.slider.configure(state="normal")
            self.action.configure(text="Accept tempo & start")
            self.status.configure(text="Try a practice clap, then accept a tempo to begin.")
        self.root.focus_set()

    def count_in(self, now, target):
        self.clear_notes()
        for n in LAYERS:
            self.set_voice(n, n == target)
        self.lead_clock = RhythmEngine(now)
        self.lead_clock.set_tempo(self.engine.bpm, now)
        self.target = target
        self.deadline = now + 2 * 60 / self.engine.bpm
        self.claps = 0
        if self.scene:
            self.scene.show_status("countdown")

    def start_trial_if_due(self, now):
        if self.lead_clock is None or now < self.deadline:
            return
        if self.target == 2:
            self.engine.start(self.deadline)
        else:
            self.engine.advance(self.deadline)
        self.lead_clock = self.deadline = None
        if self.scene:
            self.scene.show_status("trial")

    def hold(self, now):
        """Continue receiving live input but freeze all task clocks, scores and cues."""
        if self.scene is None or not self.scene.bridge_linked:
            return False
        if self.scene.paused and self.paused_at is None:
            self.paused_at = now
            self.clear_notes()
            self.last_clap = float("-inf")
            self._previous_status = self.status.cget("text")
            self.status.configure(text="Paused by SpatialMAS. Resume from Companion or the headset.")
            self.input_hint.configure(text="Claps during the pause are excluded.")
            for control in [self.action, self.slider, *self.buttons.values()]:
                control.configure(state="disabled")
            transport = self.lead_clock or self.engine
            self.board.draw(transport.phase(now), self.enabled, self.flashes, False, now)
        elif not self.scene.paused and self.paused_at is not None:
            delay = now - self.paused_at
            self.engine.delay(delay)
            if self.lead_clock is not None:
                self.lead_clock.delay(delay)
            if self.deadline is not None:
                self.deadline += delay
            self.accept_after = now
            self.paused_at = None
            self.next_display = now
            self.status.configure(text=self._previous_status)
            self.input_hint.configure(text=self.input_error or "")
            self.action.configure(state="disabled" if self.input_error else "normal")
            if self.engine.state == "preview" and self.lead_clock is None:
                self.slider.configure(state="normal")
            for control in self.buttons.values():
                control.configure(state="normal")
        self.scene.confirm_pause(now)
        return self.paused_at is not None

    def report_settings(self, now):
        if self.scene:
            self.scene.describe(now, self.engine.bpm, "countdown" if self.lead_clock else self.engine.state,
                                self.target if self.lead_clock else self.engine.level,
                                "Unavailable" if self.input_error else "Microphone" if self.microphone else "Hands")

    def pulse(self):
        now = self.clock()
        hand_claps = self.output.tick(now) if self.output is not None else ()
        claps = self.microphone.poll() if self.microphone else (hand_claps or ())
        if self.hold(now):
            self.report_settings(now)
            self.pulse_job = self.root.after(4, self.pulse)
            return
        self.start_trial_if_due(now)
        if self.engine.state == "feedback" and self.lead_clock is None and now >= self.deadline:
            self.count_in(now, self.engine.level + 1)

        if not self.input_error:
            for onset in claps:
                # The microphone reports an onset only after its decay. The
                # first sample returned after resume can still be from a hold.
                if onset <= self.accept_after:
                    continue
                self.last_clap = onset
                if self.lead_clock is None and self.engine.tap(onset):
                    self.claps += 1

        transport = self.lead_clock or self.engine
        previous_state = transport.state
        events = transport.tick(now)
        self.report_settings(now)
        if previous_state == "trial" and transport.state != "trial":
            score = transport.scores[-1]
            self.clear_notes()
            if self.scene:
                self.scene.show_status(transport.state, score.percent)
            error = "—" if score.mean_abs_ms is None else f"{score.mean_abs_ms:.1f} ms"
            self.results.insert("", "end", values=(
                f"1:{score.level}  {NAMES[score.level]}", f"{score.percent:.0f}%",
                f"{score.hits} / {score.targets}", score.misses, score.extras, error))
            if transport.state == "complete":
                self.status.configure(text="Run complete. Your scores for all five levels are below.")
                self.action.configure(text="Return to free play")
            else:
                self.deadline = now + 4.0
                self.status.configure(text=f"1:{score.level} scored {score.percent:.0f}%   ·   "
                                           f"Next up: 1:{score.level + 1}  {NAMES[score.level + 1]}")

        hits = [(e.layer, e.index) for e in events if self.enabled[e.layer] and now - e.time < .050]
        if hits and self.output is not None:
            self.output.beats(hits, now)
        for n, _ in hits:
            self.flashes[n] = now + min(.09, .55 * 60 / (transport.bpm * n))
        if now >= self.next_display:
            if not self.input_error:
                source = "Laptop microphone" if self.microphone else "Headset hands"
                if now - self.last_clap < .35:
                    hint = "Clap detected"
                elif self.microphone:
                    hint = "Listening for claps"
                elif self.scene and self.scene.hands_ready(now):
                    hint = "Hands visible · Open your hands between claps"
                else:
                    hint = "Bring both open hands into view"
                self.input_hint.configure(text=f"{source}  ·  {hint}")
            phase = transport.phase(now)
            running = transport.state == "preview" or transport.remaining(now) > 0
            self.board.draw(phase, self.enabled, self.flashes, running, now)
            if self.scene and running:
                self.scene.show_phase(phase, now)
            if self.lead_clock is not None:
                self.status.configure(text=f"Listen to 1:{self.target}  {NAMES[self.target]}   ·   "
                                           f"Clapping starts in {max(0, self.deadline-now):.1f} s")
            elif transport.state == "trial":
                self.status.configure(text=f"1:{transport.level}  {NAMES[transport.level]}   ·   "
                                           f"Clap on each beat   ·   {transport.remaining(now):.1f} s   ·   "
                                           f"{self.claps} claps")
            self.next_display = now + 1 / 60
        self.pulse_job = self.root.after(4, self.pulse)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--preview", action="store_true", help="use the laptop display and speakers")
    mode.add_argument("--visual-only", action="store_true", help="preview without laptop audio or OSC")
    mode.add_argument("--host", help="SpatialMAS IPv4 address (default: 127.0.0.1)")
    mode.add_argument("--companion", action="store_true",
                      help="use the local SpatialMAS Companion bridge and keep the research panel connected")
    parser.add_argument("--port", type=int, help="OSC port (default: 6011 direct, 7010 with --companion)")
    parser.add_argument("--reply-ip", help="laptop IPv4 address for OSC replies (default: auto)")
    parser.add_argument("--clap-input", choices=("hands", "mic"),
                        help="default: headset hand tracking in MR, laptop microphone in preview")
    args = parser.parse_args(argv)
    if args.port is None:
        args.port = 7010 if args.companion else 6011
    if args.companion and (args.reply_ip is not None or not 1024 <= args.port <= 65535):
        parser.error("Companion uses loopback only. Omit --reply-ip and choose a bridge port from 1024 to 65535.")
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    live = not (args.preview or args.visual_only)
    if args.clap_input == "hands" and not live:
        parser.error("Hand tracking requires a live SpatialMAS headset connection.")
    return args


def main():
    args = parse_args()
    live = not (args.preview or args.visual_only)
    use_mic = args.clap_input == "mic" or not live
    output = root = microphone = None
    input_error = None
    try:
        if args.preview:
            from preview_audio import PreviewAudio
            output = PreviewAudio()
            label = "Laptop audio"
        elif args.visual_only:
            label = "Visual rehearsal · audio off"
        else:
            try:
                from mr_scene import SpatialMAS
            except ModuleNotFoundError as exc:
                raise RuntimeError("Live mode requires python-osc. Run: python -m pip install python-osc") from exc
            host = args.host or "127.0.0.1"
            print(f"Connecting to {host}:{args.port}. Select External OSC, enable pose streaming and look forward.",
                  flush=True)
            output = SpatialMAS(host, args.port, args.reply_ip, companion=args.companion)
            output.connect()
            output.setup()
            label = f"Companion · {host}:{args.port}" if args.companion else f"SpatialMAS · {host}"
        if use_mic:
            from microphone_claps import MicrophoneClaps
            try:
                microphone = MicrophoneClaps()
            except RuntimeError as exc:
                input_error = str(exc)
                print(f"Clap input: {exc}", file=sys.stderr)
        root = tk.Tk()
        app = Controller(root, output, label, microphone=microphone, input_error=input_error)
        root.mainloop()
        if app.error is not None:
            raise app.error
    except (OSError, RuntimeError, tk.TclError) as error:
        print(f"Polyrhythms: {error}", file=sys.stderr)
        if root is not None and root.winfo_exists():
            messagebox.showerror("Polyrhythms", str(error), parent=root)
        return 1
    except KeyboardInterrupt:
        pass
    finally:
        if microphone is not None:
            microphone.close()
        if output is not None:
            try:
                output.close()
            except OSError as error:
                print(f"Could not send scene cleanup: {error}. Reload External OSC to clear the board.",
                      file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
