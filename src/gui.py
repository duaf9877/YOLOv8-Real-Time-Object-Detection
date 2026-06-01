"""
============================================================
  Real-Time Object Detection System — GUI Module
  gui.py  |  Cyber HUD Dark Dashboard
============================================================
"""

import tkinter as tk
from tkinter import ttk, filedialog
from PIL import Image, ImageTk
import threading
import time
import math
import random

# ── Colour palette ──────────────────────────────────────────
BG_DARK       = "#050709"
BG_PANEL      = "#080c12"
BG_CARD       = "#0b1018"
BG_SURFACE    = "#0f1520"
BG_ROW_ALT    = "#111825"
ACCENT        = "#00f5d4"
ACCENT2       = "#f700ff"
ACCENT3       = "#ffd500"
TEXT_PRIMARY  = "#d4e8f0"
TEXT_MUTED    = "#3d5a6a"
TEXT_DIM      = "#1e3040"
BTN_START     = "#00f5d4"
BTN_STOP      = "#ff2255"
BTN_LOAD      = "#0066ff"
BORDER        = "#0d1f2d"
BORDER_GLOW   = "#003d35"   # was #00f5d433 — alpha not supported in Tkinter
GRID_LINE     = "#0a1520"

FONT_TITLE    = ("Courier New", 17, "bold")
FONT_SUB      = ("Courier New", 9)
FONT_LABEL    = ("Courier New", 8)
FONT_MONO     = ("Courier New", 8)
FONT_HUD      = ("Courier New", 7)


# ─────────────────────────────────────────────────────────────
#  HexagonButton  — draw a flat-sided hexagon button
# ─────────────────────────────────────────────────────────────
class HexagonButton(tk.Canvas):

    def __init__(
        self,
        parent,
        text,
        command=None,
        bg_color="#00f5d4",
        fg_color="#000000",
        width=110,
        height=36,
        font_size=8,
        **kwargs
    ):
        kwargs.pop("width", None)
        kwargs.pop("height", None)

        super().__init__(
            parent,
            width=int(width),
            height=int(height),
            highlightthickness=0,
            bd=0,
            relief="flat",
            bg=BG_PANEL
        )

        self._text = text
        self._command = command
        self._bg_color = bg_color
        self._fg_color = fg_color
        self._width = int(width)
        self._height = int(height)
        self._font_size = font_size
        self._hover = False

        self._draw(self._bg_color)

        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)

    def _hex_points(self, w, h, cut=10):
        """Flat hexagon with cut corners on left/right."""
        return [
            cut, 0,
            w - cut, 0,
            w, h // 2,
            w - cut, h,
            cut, h,
            0, h // 2,
        ]

    def _draw(self, color, border_only=False):
        if not self.winfo_exists():
            return
        self.delete("all")
        w, h = self._width, self._height
        pts = self._hex_points(w, h, cut=12)

        # Outer glow ring
        glow = self._alpha_blend(color, BG_DARK, 0.18)
        glow_pts = self._hex_points(w, h, cut=11)
        self.create_polygon(glow_pts, fill=glow, outline="")

        # Fill
        fill = color if not border_only else BG_DARK
        self.create_polygon(pts, fill=fill, outline=color, width=1)

        # Corner tick marks (HUD detail)
        tick_len = 5
        corner_pairs = [
            (pts[0], pts[1], pts[0] + tick_len, pts[1]),
            (pts[0], pts[1], pts[0], pts[1] + tick_len),
            (pts[6], pts[7], pts[6] - tick_len, pts[7]),
            (pts[6], pts[7], pts[6], pts[7] + tick_len),
        ]
        for x1, y1, x2, y2 in corner_pairs:
            self.create_line(x1, y1, x2, y2, fill=ACCENT, width=1)

        # Label
        self.create_text(
            w // 2, h // 2,
            text=self._text,
            fill=self._fg_color,
            font=("Courier New", self._font_size, "bold")
        )

    @staticmethod
    def _alpha_blend(hex_fg, hex_bg, alpha):
        def parse(h): return int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)
        fr, fg, fb = parse(hex_fg)
        br, bg2, bb = parse(hex_bg)
        r = int(fr * alpha + br * (1 - alpha))
        g = int(fg * alpha + bg2 * (1 - alpha))
        b = int(fb * alpha + bb * (1 - alpha))
        return f"#{r:02x}{g:02x}{b:02x}"

    @staticmethod
    def _lighten(hex_color, amount=25):
        r = min(255, int(hex_color[1:3], 16) + amount)
        g = min(255, int(hex_color[3:5], 16) + amount)
        b = min(255, int(hex_color[5:7], 16) + amount)
        return f"#{r:02x}{g:02x}{b:02x}"

    @staticmethod
    def _darken(hex_color, amount=25):
        r = max(0, int(hex_color[1:3], 16) - amount)
        g = max(0, int(hex_color[3:5], 16) - amount)
        b = max(0, int(hex_color[5:7], 16) - amount)
        return f"#{r:02x}{g:02x}{b:02x}"

    def _on_enter(self, _):
        self._draw(self._lighten(self._bg_color))

    def _on_leave(self, _):
        self._draw(self._bg_color)

    def _on_press(self, _):
        self._draw(self._darken(self._bg_color), border_only=True)

    def _on_release(self, _):
        self._draw(self._bg_color)
        if self._command:
            self._command()

    def configure_color(self, color):
        self._bg_color = color
        self._draw(color)


# ─────────────────────────────────────────────────────────────
#  PulseDot — animated status indicator
# ─────────────────────────────────────────────────────────────
class PulseDot(tk.Canvas):

    def __init__(self, parent, size=14):
        super().__init__(
            parent,
            width=size,
            height=size,
            highlightthickness=0,
            bd=0,
            bg=BG_PANEL
        )
        self._size = size
        self._active = False
        self._pulse = 0
        self._animating = False
        self._draw()

    def _draw(self):
        self.delete("all")
        s = self._size
        r = s // 2 - 1
        cx, cy = s // 2, s // 2

        if self._active:
            # Outer pulse ring — blend toward background to simulate transparency
            # Tkinter does NOT support 8-digit hex (#rrggbbaa), so we pre-blend
            fade = max(0.0, 1.0 - self._pulse)
            ring_color = HexagonButton._alpha_blend("#00f5d4", BG_DARK, fade * 0.55)
            pr = int(r + 2 + self._pulse * 2)
            self.create_oval(
                cx - pr, cy - pr, cx + pr, cy + pr,
                outline=ring_color,
                width=1
            )
            self.create_oval(cx - r, cy - r, cx + r, cy + r,
                             fill="#00f5d4", outline="#00f5d4", width=1)
            # Inner bright core
            self.create_oval(cx - 3, cy - 3, cx + 3, cy + 3,
                             fill="#ffffff", outline="")
        else:
            # FIX: replaced invalid "#ff004488" with a valid 6-digit hex
            self.create_oval(cx - r, cy - r, cx + r, cy + r,
                             fill="#ff2255", outline="#7a0022", width=1)
            self.create_oval(cx - 3, cy - 3, cx + 3, cy + 3,
                             fill="#ff8899", outline="")

    def _animate(self):
        if not self._animating or not self._active:
            return
        self._pulse = (self._pulse + 0.05) % 1.0
        self._draw()
        self.after(50, self._animate)

    def set_active(self, active):
        self._active = active
        self._pulse = 0
        if active and not self._animating:
            self._animating = True
            self._animate()
        elif not active:
            self._animating = False
            self._draw()


# ─────────────────────────────────────────────────────────────
#  ScanlineOverlay — draws animated scan effect on canvas
# ─────────────────────────────────────────────────────────────
class ScanlineCanvas(tk.Canvas):
    """Canvas that shows a sweeping scan line overlay."""

    def __init__(self, parent, **kwargs):
        super().__init__(parent, **kwargs)
        self._scan_y = 0
        self._scanning = False
        self._scan_id = None

    def start_scan(self, height):
        self._scanning = True
        self._scan_height = height
        self._scan_y = 0
        self._do_scan()

    def stop_scan(self):
        self._scanning = False
        if self._scan_id:
            try:
                self.after_cancel(self._scan_id)
            except Exception:
                pass

    def _do_scan(self):
        if not self._scanning:
            return
        try:
            self.delete("scanline")
            h = self._scan_height
            # FIX: replaced "#00f5d430" and "#00f5d415" (invalid 8-digit hex)
            # with pre-blended 6-digit equivalents
            self.create_line(
                0, self._scan_y,
                self.winfo_width(), self._scan_y,
                fill="#003530", width=2, tags="scanline"   # was #00f5d430
            )
            self.create_line(
                0, self._scan_y - 1,
                self.winfo_width(), self._scan_y - 1,
                fill="#001a14", width=1, tags="scanline"   # was #00f5d415
            )
            self._scan_y = (self._scan_y + 3) % max(h, 1)
            self._scan_id = self.after(30, self._do_scan)
        except Exception:
            pass


# ─────────────────────────────────────────────────────────────
#  AnimatedLabel  — counter-tick number display
# ─────────────────────────────────────────────────────────────
class AnimatedFPSLabel(tk.Label):
    def __init__(self, parent, **kwargs):
        super().__init__(parent, **kwargs)
        self._target = 0.0
        self._current = 0.0
        self._animating = False

    def set_fps(self, value):
        self._target = float(value)
        if not self._animating:
            self._animating = True
            self._tick()

    def _tick(self):
        diff = self._target - self._current
        if abs(diff) < 0.1:
            self._current = self._target
            self._animating = False
        else:
            self._current += diff * 0.3
            self.after(30, self._tick)
        try:
            self.config(text=f"FPS: {self._current:.1f}")
        except Exception:
            pass


# ─────────────────────────────────────────────────────────────
#  MAIN APP
# ─────────────────────────────────────────────────────────────
class DetectionApp:

    def __init__(self, root):
        self.root = root
        self.root.title("YOLOv8 // NEURAL DETECTION SYSTEM")
        self.root.geometry("1280x760")
        self.root.configure(bg=BG_DARK)
        self.root.resizable(True, True)

        self.pipeline = None
        self._running = False

        self._video_path = tk.StringVar()
        self._source_mode = tk.StringVar(value="webcam")
        self._model_size = tk.StringVar(value="yolov8n")
        self._conf_thresh = tk.DoubleVar(value=0.40)
        self._save_output = tk.BooleanVar(value=False)
        self._current_photo = None
        self._frame_count = 0

        self._build_ui()
        self._start_idle_animation()

    # ─────────────────────────────────────────────────────────
    #  Idle animation — flicker details on the header
    # ─────────────────────────────────────────────────────────
    def _start_idle_animation(self):
        self._idle_tick()

    def _idle_tick(self):
        try:
            # Update the timestamp readout
            t = time.strftime("%H:%M:%S")
            self.lbl_clock.config(text=f"SYS:{t}")
            # Random "signal" noise in the corner hex
            noise = random.choice(["◈", "◉", "◊", "◈", "◉"])
            self.lbl_signal.config(text=noise)
            self.root.after(1000, self._idle_tick)
        except Exception:
            pass

    # ─────────────────────────────────────────────────────────
    #  UI BUILD
    # ─────────────────────────────────────────────────────────
    def _build_ui(self):
        self._build_header()

        content = tk.Frame(self.root, bg=BG_DARK)
        content.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        content.columnconfigure(0, weight=3)
        content.columnconfigure(1, weight=1)
        content.rowconfigure(0, weight=1)

        # LEFT — video feed
        left_wrap = tk.Frame(content, bg=ACCENT, padx=1, pady=1)
        left_wrap.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        left = tk.Frame(left_wrap, bg=BG_DARK)
        left.pack(fill="both", expand=True)

        # Corner labels on video frame
        self._build_video_hud(left)

        # RIGHT — controls
        right = tk.Frame(content, bg=BG_DARK)
        right.grid(row=0, column=1, sticky="nsew")

        self._build_controls(right)
        self._build_table(right)

        self._build_status_bar()

    # ── Header ──────────────────────────────────────────────
    def _build_header(self):
        header = tk.Frame(self.root, bg=BG_PANEL, height=54)
        header.pack(fill="x")
        header.pack_propagate(False)

        # Left decorative block
        tk.Frame(header, bg=ACCENT, width=4).pack(side="left", fill="y")
        tk.Frame(header, bg=BG_DARK, width=4).pack(side="left", fill="y")

        # Title
        title_frame = tk.Frame(header, bg=BG_PANEL)
        title_frame.pack(side="left", padx=10)

        tk.Label(
            title_frame,
            text="NEURAL",
            font=("Courier New", 18, "bold"),
            fg=ACCENT,
            bg=BG_PANEL
        ).pack(side="left")

        tk.Label(
            title_frame,
            text=" DETECTION ",
            font=("Courier New", 18, "bold"),
            fg=TEXT_PRIMARY,
            bg=BG_PANEL
        ).pack(side="left")

        tk.Label(
            title_frame,
            text="SYSTEM v2.0",
            font=("Courier New", 18, "bold"),
            fg=TEXT_MUTED,
            bg=BG_PANEL
        ).pack(side="left")

        # Sub-label
        tk.Label(
            title_frame,
            text="  //  YOLOv8 REAL-TIME INFERENCE ENGINE",
            font=("Courier New", 8),
            fg=TEXT_DIM,
            bg=BG_PANEL
        ).pack(side="left")

        # Right side readouts
        right_info = tk.Frame(header, bg=BG_PANEL)
        right_info.pack(side="right", padx=12)

        self.lbl_signal = tk.Label(
            right_info,
            text="◈",
            font=("Courier New", 14),
            fg=ACCENT2,
            bg=BG_PANEL
        )
        self.lbl_signal.pack(side="right", padx=6)

        self.lbl_clock = tk.Label(
            right_info,
            text="SYS:--:--:--",
            font=("Courier New", 9),
            fg=TEXT_MUTED,
            bg=BG_PANEL
        )
        self.lbl_clock.pack(side="right", padx=10)

        self.lbl_fps = AnimatedFPSLabel(
            right_info,
            text="FPS: --",
            font=("Courier New", 13, "bold"),
            fg=ACCENT3,
            bg=BG_PANEL
        )
        self.lbl_fps.pack(side="right", padx=14)

        # Status dot
        self.status_dot = PulseDot(right_info, size=14)
        self.status_dot.pack(side="right", padx=4)

        # Thin accent line at bottom of header
        tk.Frame(self.root, bg=ACCENT, height=1).pack(fill="x")
        tk.Frame(self.root, bg=BG_DARK, height=1).pack(fill="x")

    # ── Video HUD ───────────────────────────────────────────
    def _build_video_hud(self, parent):
        """Build the video canvas with HUD overlays."""
        # Container
        video_outer = tk.Frame(parent, bg=BG_DARK)
        video_outer.pack(fill="both", expand=True)

        # Top bar
        top_bar = tk.Frame(video_outer, bg=BG_SURFACE, height=22)
        top_bar.pack(fill="x")
        top_bar.pack_propagate(False)

        tk.Label(top_bar, text="◀ FEED.01", font=FONT_HUD,
                 fg=ACCENT, bg=BG_SURFACE).pack(side="left", padx=8)
        tk.Label(top_bar, text="REC ●", font=FONT_HUD,
                 fg=BTN_STOP, bg=BG_SURFACE).pack(side="left", padx=4)

        self.lbl_resolution = tk.Label(
            top_bar, text="-- × --",
            font=FONT_HUD, fg=TEXT_MUTED, bg=BG_SURFACE
        )
        self.lbl_resolution.pack(side="right", padx=8)

        tk.Label(top_bar, text="INPUT //",
                 font=FONT_HUD, fg=TEXT_MUTED, bg=BG_SURFACE).pack(side="right")

        # Canvas
        self.canvas = ScanlineCanvas(
            video_outer,
            bg="#030507",
            highlightthickness=0
        )
        self.canvas.pack(fill="both", expand=True)

        # Draw idle grid on canvas
        self.canvas.bind("<Configure>", self._on_canvas_resize)

        # Bottom bar
        bot_bar = tk.Frame(video_outer, bg=BG_SURFACE, height=22)
        bot_bar.pack(fill="x")
        bot_bar.pack_propagate(False)

        self.lbl_frame_count = tk.Label(
            bot_bar, text="FRAME: 000000",
            font=FONT_HUD, fg=TEXT_MUTED, bg=BG_SURFACE
        )
        self.lbl_frame_count.pack(side="left", padx=8)

        self.lbl_obj_count = tk.Label(
            bot_bar, text="OBJECTS: --",
            font=FONT_HUD, fg=ACCENT, bg=BG_SURFACE
        )
        self.lbl_obj_count.pack(side="right", padx=8)

    def _on_canvas_resize(self, event):
        if not self._running:
            self._draw_idle_grid()

    def _draw_idle_grid(self):
        """Draw a perspective grid on the idle canvas."""
        self.canvas.delete("idle_grid")
        try:
            w = self.canvas.winfo_width()
            h = self.canvas.winfo_height()
            if w < 10 or h < 10:
                return
        except Exception:
            return

        # Horizontal lines
        for i in range(0, h, 30):
            self.canvas.create_line(
                0, i, w, i,
                fill=GRID_LINE, width=1, tags="idle_grid"
            )
        # Vertical lines
        for i in range(0, w, 30):
            self.canvas.create_line(
                i, 0, i, h,
                fill=GRID_LINE, width=1, tags="idle_grid"
            )

        # Center crosshair
        cx, cy = w // 2, h // 2
        # FIX: replaced "#00f5d420", "#00f5d415", "#00f5d410" (invalid 8-digit hex)
        # with pre-blended 6-digit equivalents
        self.canvas.create_line(cx - 30, cy, cx + 30, cy,
                                 fill="#001f18", width=1, tags="idle_grid")  # was #00f5d420
        self.canvas.create_line(cx, cy - 30, cx, cy + 30,
                                 fill="#001f18", width=1, tags="idle_grid")  # was #00f5d420
        self.canvas.create_oval(cx - 15, cy - 15, cx + 15, cy + 15,
                                  outline="#001a14", width=1, tags="idle_grid")  # was #00f5d415
        self.canvas.create_oval(cx - 40, cy - 40, cx + 40, cy + 40,
                                  outline="#00110d", width=1, tags="idle_grid")  # was #00f5d410

        # Corner brackets
        # FIX: replaced "#00f5d440" with pre-blended 6-digit equivalent
        brk = 20
        for bx, by, dx, dy in [
            (0, 0, 1, 1),
            (w, 0, -1, 1),
            (0, h, 1, -1),
            (w, h, -1, -1)
        ]:
            self.canvas.create_line(bx, by, bx + dx * brk, by,
                                     fill="#004d3d", width=1, tags="idle_grid")  # was #00f5d440
            self.canvas.create_line(bx, by, bx, by + dy * brk,
                                     fill="#004d3d", width=1, tags="idle_grid")  # was #00f5d440

        # STANDBY text
        self.canvas.create_text(
            cx, cy,
            text="[ STANDBY — NO SIGNAL ]",
            fill="#0d2535",
            font=("Courier New", 11, "bold"),
            tags="idle_grid"
        )

    # ── Controls Panel ──────────────────────────────────────
    def _build_controls(self, parent):

        # Panel header
        ph = tk.Frame(parent, bg=BG_SURFACE, height=22)
        ph.pack(fill="x")
        ph.pack_propagate(False)
        tk.Frame(ph, bg=ACCENT, width=3).pack(side="left", fill="y")
        tk.Label(ph, text=" CONTROL MATRIX",
                 font=("Courier New", 8, "bold"),
                 fg=ACCENT, bg=BG_SURFACE).pack(side="left", padx=4)
        tk.Label(ph, text="[SYS.CFG]",
                 font=FONT_HUD, fg=TEXT_DIM, bg=BG_SURFACE).pack(side="right", padx=6)

        body = tk.Frame(parent, bg=BG_CARD, padx=10, pady=8)
        body.pack(fill="x")

        # ── SOURCE ──
        self._section_label(body, "INPUT SOURCE")

        src_row = tk.Frame(body, bg=BG_CARD)
        src_row.pack(fill="x", pady=(2, 6))

        style = ttk.Style()
        style.configure("HUD.TRadiobutton",
                         background=BG_CARD,
                         foreground=TEXT_PRIMARY,
                         font=("Courier New", 8),
                         focuscolor=BG_CARD)

        for val, label in [("webcam", "▶ WEBCAM"), ("file", "▶ FILE")]:
            ttk.Radiobutton(
                src_row,
                text=label,
                variable=self._source_mode,
                value=val,
                style="HUD.TRadiobutton"
            ).pack(side="left", padx=(0, 12))

        # File row
        file_row = tk.Frame(body, bg=BG_CARD)
        file_row.pack(fill="x", pady=(0, 6))

        self.entry_video = tk.Entry(
            file_row,
            textvariable=self._video_path,
            bg=BG_SURFACE,
            fg=ACCENT,
            insertbackground=ACCENT,
            relief="flat",
            font=("Courier New", 8),
            bd=1,
            highlightthickness=1,
            highlightcolor=ACCENT,
            highlightbackground=BORDER
        )
        self.entry_video.pack(side="left", fill="x", expand=True, ipady=3)

        self.btn_browse = HexagonButton(
            file_row, "BROWSE",
            self._browse_video,
            bg_color=BTN_LOAD,
            fg_color="#ffffff",
            width=82, height=26
        )
        self.btn_browse.pack(side="left", padx=(4, 0))

        # ── MODEL ──
        self._section_label(body, "MODEL VARIANT")

        style.configure("HUD.TCombobox",
                         fieldbackground=BG_SURFACE,
                         background=BG_SURFACE,
                         foreground=ACCENT,
                         arrowcolor=ACCENT,
                         font=("Courier New", 8))
        style.map("HUD.TCombobox",
                  fieldbackground=[("readonly", BG_SURFACE)],
                  foreground=[("readonly", ACCENT)])

        self.combo_model = ttk.Combobox(
            body,
            values=["yolov8n", "yolov8s", "yolov8m"],
            textvariable=self._model_size,
            state="readonly",
            style="HUD.TCombobox",
            font=("Courier New", 8)
        )
        self.combo_model.pack(fill="x", pady=(2, 8))

        # ── CONFIDENCE ──
        self._section_label(body, "CONFIDENCE THRESHOLD")

        conf_row = tk.Frame(body, bg=BG_CARD)
        conf_row.pack(fill="x", pady=(2, 8))

        self.conf_display = tk.Label(
            conf_row,
            text="0.40",
            font=("Courier New", 9, "bold"),
            fg=ACCENT3,
            bg=BG_CARD,
            width=5
        )
        self.conf_display.pack(side="right")

        style.configure("HUD.Horizontal.TScale",
                         background=BG_CARD,
                         troughcolor=BG_SURFACE,
                         sliderrelief="flat")

        self.conf_scale = tk.Scale(
            conf_row,
            variable=self._conf_thresh,
            from_=0.10,
            to=0.95,
            resolution=0.01,
            orient="horizontal",
            bg=BG_CARD,
            fg=TEXT_MUTED,
            troughcolor=BG_SURFACE,
            activebackground=ACCENT,
            highlightthickness=0,
            showvalue=False,
            command=self._on_conf_change,
            relief="flat",
            bd=0
        )
        self.conf_scale.pack(side="left", fill="x", expand=True)

        # ── ACTION BUTTONS ──
        btn_row = tk.Frame(body, bg=BG_CARD)
        btn_row.pack(fill="x", pady=(6, 4))

        self.btn_start = HexagonButton(
            btn_row, "▶  ENGAGE",
            self._start_detection,
            bg_color=BTN_START,
            fg_color="#000000",
            width=118, height=36, font_size=8
        )
        self.btn_start.pack(side="left")

        self.btn_stop = HexagonButton(
            btn_row, "■  ABORT",
            self._stop_detection,
            bg_color=BTN_STOP,
            fg_color="#ffffff",
            width=118, height=36, font_size=8
        )
        self.btn_stop.pack(side="left", padx=6)

    def _section_label(self, parent, text):
        row = tk.Frame(parent, bg=BG_CARD)
        row.pack(fill="x", pady=(4, 0))
        tk.Frame(row, bg=ACCENT, width=3, height=10).pack(side="left")
        tk.Label(row, text=f"  {text}",
                 font=("Courier New", 7, "bold"),
                 fg=TEXT_MUTED, bg=BG_CARD).pack(side="left")

    def _on_conf_change(self, val):
        try:
            self.conf_display.config(text=f"{float(val):.2f}")
        except Exception:
            pass

    # ── Detection Table ──────────────────────────────────────
    def _build_table(self, parent):
        # Panel header
        ph = tk.Frame(parent, bg=BG_SURFACE, height=22)
        ph.pack(fill="x", pady=(6, 0))
        ph.pack_propagate(False)
        tk.Frame(ph, bg=ACCENT2, width=3).pack(side="left", fill="y")
        tk.Label(ph, text=" DETECTION LOG",
                 font=("Courier New", 8, "bold"),
                 fg=ACCENT2, bg=BG_SURFACE).pack(side="left", padx=4)

        # Custom style for treeview
        style = ttk.Style()
        style.configure("HUD.Treeview",
                         background=BG_CARD,
                         fieldbackground=BG_CARD,
                         foreground=TEXT_PRIMARY,
                         rowheight=22,
                         font=("Courier New", 8),
                         borderwidth=0)
        style.configure("HUD.Treeview.Heading",
                         background=BG_SURFACE,
                         foreground=ACCENT,
                         font=("Courier New", 8, "bold"),
                         relief="flat")
        style.map("HUD.Treeview",
                  background=[("selected", "#0d2535")],
                  foreground=[("selected", ACCENT)])

        cols = ("CLASS", "COUNT")
        self.tree = ttk.Treeview(
            parent,
            columns=cols,
            show="headings",
            height=8,
            style="HUD.Treeview"
        )
        self.tree.heading("CLASS", text="◈ OBJECT CLASS")
        self.tree.heading("COUNT", text="CNT ◈")
        self.tree.column("CLASS", width=120)
        self.tree.column("COUNT", width=60, anchor="center")
        self.tree.pack(fill="both", expand=True, padx=0)

        # Bottom panel
        bp = tk.Frame(parent, bg=BG_SURFACE, height=18)
        bp.pack(fill="x")
        bp.pack_propagate(False)
        self.lbl_total_det = tk.Label(
            bp, text="TOTAL DETECTIONS: 0",
            font=FONT_HUD, fg=TEXT_MUTED, bg=BG_SURFACE
        )
        self.lbl_total_det.pack(side="left", padx=8)

    # ── Status Bar ───────────────────────────────────────────
    def _build_status_bar(self):
        status = tk.Frame(self.root, bg=BG_PANEL, height=22)
        status.pack(fill="x", side="bottom")
        tk.Frame(status, bg=ACCENT, width=200, height=1).pack(fill="x", side="top")

        # Left
        tk.Label(status, text="[ SYS ] ",
                 font=FONT_HUD, fg=TEXT_DIM, bg=BG_PANEL).pack(side="left")
        self.lbl_status = tk.Label(
            status,
            text="NOMINAL — AWAITING COMMAND",
            fg=TEXT_MUTED,
            bg=BG_PANEL,
            font=("Courier New", 8)
        )
        self.lbl_status.pack(side="left")

        # Right
        tk.Label(status, text="YOLOv8 // ANTHROPIC-STYLE HUD v2.0",
                 font=FONT_HUD, fg=TEXT_DIM, bg=BG_PANEL).pack(side="right", padx=10)

    # ─────────────────────────────────────────────────────────
    #  HELPERS
    # ─────────────────────────────────────────────────────────
    def _browse_video(self):
        path = filedialog.askopenfilename(
            title="Select Video",
            filetypes=[
                ("Video Files", "*.mp4 *.avi *.mov *.mkv"),
                ("All Files", "*.*")
            ]
        )
        if path:
            self._video_path.set(path)

    # ─────────────────────────────────────────────────────────
    #  START
    # ─────────────────────────────────────────────────────────
    def _start_detection(self):
        if self._running:
            return

        try:
            from pipeline import DetectionPipeline
        except ImportError:
            try:
                from src.pipeline import DetectionPipeline
            except ImportError:
                self._set_status("✗ PIPELINE NOT FOUND — CHECK MODULE PATH")
                return

        source = 0
        if self._source_mode.get() == "file":
            source = self._video_path.get()
            if not source:
                self._set_status("✗ NO FILE SELECTED")
                return

        self.pipeline = DetectionPipeline(
            source=source,
            model_name=self._model_size.get(),
            conf_threshold=self._conf_thresh.get(),
            save_output=self._save_output.get(),
            frame_callback=self._on_frame,
            stats_callback=self._on_stats
        )
        self.pipeline.start()
        self._running = True
        self._frame_count = 0

        # Activate visual indicators
        self.status_dot.set_active(True)
        self.canvas.stop_scan()
        self.canvas.delete("idle_grid")

        self._set_status("▶ DETECTION ACTIVE — PROCESSING STREAM")

    # ─────────────────────────────────────────────────────────
    #  STOP
    # ─────────────────────────────────────────────────────────
    def _stop_detection(self):
        self._running = False

        if self.pipeline:
            self.pipeline.stop()
        self.pipeline = None

        self.canvas.stop_scan()
        self.canvas.delete("all")

        self.status_dot.set_active(False)

        try:
            self.lbl_fps.config(text="FPS: --")
        except Exception:
            pass

        self._draw_idle_grid()
        self._set_status("■ STREAM TERMINATED — STANDBY")

    # ─────────────────────────────────────────────────────────
    #  CALLBACKS
    # ─────────────────────────────────────────────────────────
    def _on_frame(self, frame_bgr, fps):
        self.root.after(0, self._update_canvas, frame_bgr, fps)

    def _on_stats(self, detections):
        self.root.after(0, self._update_table, detections)

    # ─────────────────────────────────────────────────────────
    #  UPDATE CANVAS
    # ─────────────────────────────────────────────────────────
    def _update_canvas(self, frame_bgr, fps):
        if not self._running:
            return
        try:
            import cv2
            frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        except Exception:
            frame_rgb = frame_bgr

        img = Image.fromarray(frame_rgb)
        cw = self.canvas.winfo_width()
        ch = self.canvas.winfo_height()
        if cw < 10 or ch < 10:
            return

        img.thumbnail((cw, ch))
        iw, ih = img.size
        self._current_photo = ImageTk.PhotoImage(img)

        self.canvas.delete("all")
        self.canvas.create_image(
            cw // 2, ch // 2,
            image=self._current_photo,
            anchor="center"
        )

        # HUD overlays on the video feed
        x0 = (cw - iw) // 2
        y0 = (ch - ih) // 2
        x1 = x0 + iw
        y1 = y0 + ih

        # Corner brackets on the actual image
        brk = 18
        for bx, by, sx, sy in [
            (x0, y0, 1, 1),
            (x1, y0, -1, 1),
            (x0, y1, 1, -1),
            (x1, y1, -1, -1)
        ]:
            self.canvas.create_line(bx, by, bx + sx * brk, by,
                                     fill=ACCENT, width=2)
            self.canvas.create_line(bx, by, bx, by + sy * brk,
                                     fill=ACCENT, width=2)

        # Update overlaid labels
        self._frame_count += 1
        try:
            self.lbl_frame_count.config(
                text=f"FRAME: {self._frame_count:06d}"
            )
            self.lbl_resolution.config(text=f"{iw} × {ih}")
            self.lbl_fps.set_fps(fps)
        except Exception:
            pass

    # ─────────────────────────────────────────────────────────
    #  UPDATE TABLE
    # ─────────────────────────────────────────────────────────
    def _update_table(self, detections):
        for row in self.tree.get_children():
            self.tree.delete(row)

        total = 0
        for cls, count_data in detections.items():
            if isinstance(count_data, tuple):
                count = count_data[0]
            else:
                count = count_data
            total += count
            self.tree.insert("", "end", values=(f"◈ {cls}", count))

        try:
            self.lbl_total_det.config(text=f"TOTAL DETECTIONS: {total}")
            self.lbl_obj_count.config(text=f"OBJECTS: {total}")
        except Exception:
            pass

    # ─────────────────────────────────────────────────────────
    #  STATUS
    # ─────────────────────────────────────────────────────────
    def _set_status(self, text):
        try:
            self.lbl_status.config(text=text)
        except Exception:
            pass


# ─────────────────────────────────────────────────────────────
#  Entry point
# ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    root = tk.Tk()
    app = DetectionApp(root)
    root.mainloop()