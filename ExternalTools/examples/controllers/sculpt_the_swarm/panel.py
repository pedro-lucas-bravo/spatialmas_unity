"""Optional Tk researcher controls. Only the controller sends OSC."""

import math
import time
import tkinter as tk
from tkinter import font, ttk

from bridge import REST
from feedback import Condition
from sound import TONES
from swarm import COUNT, Settings

BG, CARD, INK, DIM = "#111611", "#1c241e", "#f6f7ef", "#bfceb9"
ACCENT, GREEN, LINE = "#ff8059", "#b8ec99", "#374538"


def _halo_color(color, alpha):
    """Approximate the headset's translucent halo against the preview background."""
    base = bytes.fromhex(CARD[1:])
    tint = bytes.fromhex(color)
    return "#" + "".join(f"{round(a + alpha*(b-a)):02x}" for a, b in zip(base, tint))


class Panel:
    def __init__(self, root, controller):
        self.root, self.controller = root, controller
        root.title("SpatialMAS  ·  Sculpt the Swarm")
        root.configure(bg=BG, padx=20, pady=18)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(1, weight=1)
        self.family = font.nametofont("TkDefaultFont").actual("family")
        theme = ttk.Style(root)
        theme.theme_use("clam")
        theme.configure("Horizontal.TScale", background=GREEN, troughcolor=LINE,
                        bordercolor=CARD, lightcolor=GREEN, darkcolor=GREEN)
        theme.map("Horizontal.TScale", background=[("active", ACCENT)])

        theme.configure("Feedback.TRadiobutton", background=CARD, foreground=INK,
                        font=(self.family, 10), indicatorbackground=CARD, padding=(6, 4),
                        upperbordercolor=DIM, lowerbordercolor=DIM, indicatorsize="8p",
                        indicatormargin=(1, 2, 5, 2))
        theme.map("Feedback.TRadiobutton", foreground=[("disabled", "#899386"), ("selected", GREEN)],
                  indicatorbackground=[("disabled", LINE), ("selected", GREEN), ("active", DIM)],
                  indicatorforeground=[("selected", BG)], background=[("selected", LINE), ("active", LINE)])

        header = tk.Frame(root, bg=BG)
        header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 15))
        self.label(header, "Sculpt the Swarm", 19, bold=True).pack(side="left")
        self.label(header, f"COMPANION   /   UDP {controller.bridge.destination[1]}", 9, GREEN, True).pack(side="right")

        view = tk.Frame(root, bg=CARD, padx=14, pady=14)
        view.grid(row=1, column=0, sticky="nsew", padx=(0, 12))
        self.label(view, f"MOTION PREVIEW    /    {COUNT} AGENTS", 9, DIM, True).pack(anchor="w")
        self.canvas = tk.Canvas(view, bg=CARD, width=340, height=220, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.palms = [self.canvas.create_line(0, 0, 0, 0, width=4, fill="#778c7a",
                                              capstyle="round", state="hidden") for _ in range(2)]
        self.halos = [self.canvas.create_oval(0, 0, 0, 0, outline="", state="hidden") for _ in range(COUNT)]
        self.dots = [self.canvas.create_oval(0, 0, 0, 0, outline="", state="hidden") for _ in range(COUNT)]
        self._drawn = {}
        self.rings = [self.canvas.create_oval(0, 0, 0, 0, width=2, state="hidden") for _ in range(2)]
        legend = tk.Frame(view, bg=CARD)
        legend.pack(pady=(0, 6))
        for voice, name in zip(TONES, ("C4", "D4", "E4", "G4", "A4")):
            self.label(legend, "● " + name, 9, "#" + voice.color, True).pack(side="left", padx=6)
        row = tk.Frame(view, bg=CARD)
        row.pack(fill="x")
        self.sides = [self.label(row, "", 10, DIM, True) for _ in range(2)]
        self.sides[0].pack(side="left")
        self.sides[1].pack(side="right")

        tuning = tk.Frame(root, bg=CARD, padx=16, pady=10)
        tuning.grid(row=1, column=1, sticky="ns")
        top = tk.Frame(tuning, bg=CARD)
        top.pack(fill="x", pady=(0, 4))
        self.label(top, "MOVEMENT", 9, DIM, True).pack(side="left")
        self.button(top, "Reset", self.reset, CARD, GREEN).pack(side="right")
        self.sliders = {}
        for name in vars(Settings()):
            line = tk.Frame(tuning, bg=CARD)
            line.pack(fill="x", pady=(4, 0))
            self.label(line, name.title()).pack(side="left")
            number = self.label(line, "1.00×", 10, GREEN)
            number.pack(side="right")
            slider = ttk.Scale(tuning, from_=0.5, to=1.5, length=215, value=1.0,
                               command=lambda value, n=name, label=number: self.tune(n, value, label))
            slider.pack(fill="x", pady=(1, 3))
            self.sliders[name] = slider

        modes = tk.Frame(root, bg=CARD, padx=14, pady=8)
        modes.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        self.label(modes, "FEEDBACK", 9, DIM, True).pack(side="left", padx=(0, 10))
        self.selection = tk.StringVar(root)
        self.choices = {}
        for condition in Condition:
            choice = ttk.Radiobutton(modes, text=condition.label, value=condition.value,
                                     variable=self.selection, style="Feedback.TRadiobutton",
                                     command=lambda c=condition: self.select(c))
            choice.pack(side="left", expand=True)
            self.choices[condition] = choice

        audio = tk.Frame(root, bg=CARD, padx=14, pady=8)
        audio.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(1, 0))
        self.label(audio, "SPATIAL AUDIO", 9, DIM, True).pack(side="left")
        self.level = self.label(audio, "45%", 10, GREEN, True)
        self.play = self.button(audio, "Test sound", lambda: controller.test_sound(time.monotonic()))
        self.play.pack(side="right")
        self.mute = self.button(audio, "Mute", self.toggle_mute)
        self.mute.pack(side="right", padx=8)
        self.level.pack(side="right", padx=6)
        self.volume = ttk.Scale(audio, from_=0, to=100, length=155, value=controller.volume*100,
                                command=self.set_volume)
        self.volume.pack(side="left", padx=12, fill="x", expand=True)
        self.status = self.label(root, controller.status, 10, DIM)
        self.status.grid(row=4, column=0, columnspan=2, sticky="w", pady=12)
        actions = tk.Frame(root, bg=BG)
        actions.grid(row=5, column=0, columnspan=2, sticky="ew")
        self.pause = self.button(actions, "Pause motion", self.toggle)
        self.pause.pack(side="left")
        self.center = self.button(actions, "Recenter", lambda: controller.recenter(time.monotonic()))
        self.center.pack(side="left", padx=8)
        self.button(actions, "Stop swarm", root.quit, ACCENT, BG).pack(side="right")
        root.protocol("WM_DELETE_WINDOW", root.quit)
        root.update_idletasks()
        root.minsize(root.winfo_reqwidth(), root.winfo_reqheight())
        self.render(time.monotonic())

    def label(self, parent, text, size=10, color=INK, bold=False):
        return tk.Label(parent, text=text, fg=color, bg=parent["bg"], anchor="w",
                        font=(self.family, size, "bold" if bold else "normal"))

    def button(self, parent, text, command, bg=LINE, fg=INK):
        return tk.Button(parent, text=text, command=command, font=(self.family, 10, "bold"),
                         bg=bg, fg=fg, activebackground=GREEN, activeforeground=BG,
                         disabledforeground="#94a393", relief="flat", borderwidth=0, padx=12, pady=6)

    def tune(self, name, value, label):
        values = vars(self.controller.settings).copy()
        values[name] = round(float(value), 2)
        self.controller.settings = Settings(**values)
        label.configure(text=f"{values[name]:.2f}×")

    def reset(self):
        for slider in self.sliders.values():
            slider.set(1.0)

    def toggle(self):
        if not self.controller.bridge.pause.requested:
            self.controller.local_paused = not self.controller.local_paused

    def select(self, condition):
        self.controller.select_condition(condition)
        self.render(time.monotonic())

    def set_volume(self, value):
        self.controller.volume = round(float(value)) / 100

    def toggle_mute(self):
        self.controller.muted = not self.controller.muted

    def render(self, now):
        c = self.controller
        self.status.configure(text=c.status)
        selected = c.condition.value if c.bridge.linked else ""
        if self.selection.get() != selected:
            self.selection.set(selected)
        for condition, choice in self.choices.items():
            available = c.bridge.linked and (not condition.audio or c.bridge.audio)
            choice.state(["!disabled" if available else "disabled"])
        enabled = c.bridge.linked and c.bridge.audio and c.condition.audio
        self.volume.configure(state="normal" if enabled else "disabled")
        self.mute.configure(text="Unmute" if c.muted else "Mute",
                            state="normal" if enabled else "disabled")
        self.play.configure(state="normal" if c.audible else "disabled")
        if enabled:
            level = "Muted" if c.muted else f"{c.volume:.0%}"
        elif not c.bridge.linked:
            level = "Waiting"
        else:
            level = "Off" if c.bridge.audio else "Not granted"
        self.level.configure(text=level)
        remote = c.bridge.pause.requested
        self.pause.configure(text="Paused remotely" if remote else "Resume motion" if c.local_paused else "Pause motion",
                             state="normal" if c.swarm and not remote else "disabled")
        can_center = c.swarm and not c.paused and c.bridge.tracking.frame(now)
        self.center.configure(state="normal" if can_center else "disabled")
        for side, label, hand in zip(("Left", "Right"), self.sides, c.hands):
            mode = ("Pinching" if hand.pinching else "Open") if hand else "Untracked"
            label.configure(text=f"{side}   ·   {mode}", fg=GREEN if hand else DIM)
        if c.swarm is None:
            return
        cx, cy, cz = c.frame.center
        fx, _, fz = c.frame.forward
        width, height = self.canvas.winfo_width(), self.canvas.winfo_height()
        zoom = min(width / 920, height / 660)

        # Orthographic front view from the placement heading, not a headset video.
        def screen(point):
            dx, dy, dz = point[0] - cx, point[1] - cy, point[2] - cz
            return width / 2 + (dx*fz - dz*fx)*zoom, height / 2 - dy*zoom

        def project(item, point, radius):
            x, y = screen(point)
            depth = (point[0] - cx)*fx + (point[2] - cz)*fz
            r = radius * zoom * (1 - 0.25 * math.tanh(depth / 150))
            self.canvas.coords(item, x-r, y-r, x+r, y+r)
            self.canvas.itemconfigure(item, state="normal")

        for agent, (dot, halo, point) in enumerate(zip(self.dots, self.halos, c.swarm.positions), 1):
            lighting = c.lights.get(agent, REST[agent])
            if self._drawn.get(agent) != lighting:
                self.canvas.itemconfigure(dot, fill="#" + lighting.core)
                self.canvas.itemconfigure(halo, fill=_halo_color(REST[agent].core, lighting.alpha))
                self._drawn[agent] = lighting
            project(halo, point, lighting.radius)
            project(dot, point, 10)
        for ring, palm, hand in zip(self.rings, self.palms, c.hands):
            if hand and hand.root is not None and not hand.pinching:
                self.canvas.coords(palm, *screen(hand.root), *screen(hand.position))
                self.canvas.itemconfigure(palm, state="normal")
            else:
                self.canvas.itemconfigure(palm, state="hidden")
            if hand:
                project(ring, hand.position, 26 if hand.pinching else 44)
                self.canvas.itemconfigure(ring, outline=ACCENT if hand.pinching else INK)
            else:
                self.canvas.itemconfigure(ring, state="hidden")


def run_panel(controller):
    try:
        root = tk.Tk()
    except tk.TclError as error:
        raise RuntimeError("A working Tk display is required. Use --headless for terminal mode.") from error
    errors = []

    def fail(_, error, traceback):
        errors.append(error)
        root.quit()

    root.report_callback_exception = fail
    try:
        panel = Panel(root, controller)

        def tick():
            now = time.monotonic()
            controller.tick(now)
            panel.render(now)
            root.after(max(1, math.ceil(1000 * (1 / 60 - (time.monotonic() - now)))), tick)

        root.after(0, tick)
        root.mainloop()
    finally:
        root.destroy()
    if errors:
        raise errors[0]
