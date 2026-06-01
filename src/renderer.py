"""
renderer.py
-----------
All OpenCV drawing/overlay logic, kept separate from detection logic.

Responsibilities
----------------
* Draw bounding boxes with rounded corners effect.
* Render class label + confidence badge.
* Render semi-transparent HUD overlay (FPS, counts, stats panel).
* Maintain a rolling FPS buffer for smooth display.
* Provide a helper to resize frames for display.
"""

from __future__ import annotations

import time
from collections import deque
from typing import Dict, List, Optional

import cv2
import numpy as np

from .detector import Detection, FrameResult, YOLODetector


# ---------------------------------------------------------------------------
# FPS tracker
# ---------------------------------------------------------------------------

class FPSTracker:
    """Rolling-window FPS calculator."""

    def __init__(self, window: int = 30):
        self._times: deque = deque(maxlen=window)

    def tick(self) -> None:
        self._times.append(time.perf_counter())

    @property
    def fps(self) -> float:
        if len(self._times) < 2:
            return 0.0
        elapsed = self._times[-1] - self._times[0]
        if elapsed <= 0:
            return 0.0
        return (len(self._times) - 1) / elapsed


# ---------------------------------------------------------------------------
# Renderer
# ---------------------------------------------------------------------------

class FrameRenderer:
    """
    Draws detections and HUD elements onto OpenCV frames.

    Parameters
    ----------
    detector : YOLODetector
        Used to look up class colours.
    show_stats_panel : bool
        Whether to draw the per-class count sidebar.
    """

    # HUD constants
    FONT          = cv2.FONT_HERSHEY_DUPLEX
    FONT_SMALL    = cv2.FONT_HERSHEY_SIMPLEX
    ALPHA_BOX     = 0.35       # transparency for filled box background
    PANEL_WIDTH   = 240        # width of right-side stats panel
    HUD_BG_ALPHA  = 0.55

    def __init__(self, detector: YOLODetector, show_stats_panel: bool = True):
        self.detector = detector
        self.show_stats_panel = show_stats_panel
        self.fps_tracker = FPSTracker(window=30)

        # FPS history for mini-graph
        self._fps_history: deque = deque(maxlen=60)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def render(self, frame: np.ndarray, result: FrameResult) -> np.ndarray:
        """
        Draw all overlays onto frame (in-place) and return it.

        Parameters
        ----------
        frame : np.ndarray
            BGR frame from OpenCV.
        result : FrameResult
            Detections from YOLODetector.detect().

        Returns
        -------
        np.ndarray
            Annotated frame.
        """
        self.fps_tracker.tick()
        fps = self.fps_tracker.fps
        self._fps_history.append(fps)

        # 1. Draw bounding boxes & labels
        for det in result.detections:
            self._draw_detection(frame, det)

        # 2. Draw top HUD bar (FPS + total objects)
        self._draw_hud_bar(frame, fps, result)

        # 3. Draw stats panel (right side)
        if self.show_stats_panel and result.object_counts:
            self._draw_stats_panel(frame, result.object_counts)

        # 4. Draw mini FPS graph (bottom-left)
        self._draw_fps_graph(frame)

        return frame

    # ------------------------------------------------------------------
    # Private drawing helpers
    # ------------------------------------------------------------------

    def _draw_detection(self, frame: np.ndarray, det: Detection) -> None:
        """Draw one bounding box with label badge."""
        colour = self.detector.colour_for_class(det.class_id)

        # ---- Filled semi-transparent box ----
        overlay = frame.copy()
        cv2.rectangle(overlay, (det.x1, det.y1), (det.x2, det.y2), colour, -1)
        cv2.addWeighted(overlay, self.ALPHA_BOX, frame, 1 - self.ALPHA_BOX, 0, frame)

        # ---- Solid border ----
        cv2.rectangle(frame, (det.x1, det.y1), (det.x2, det.y2), colour, 2)

        # ---- Corner accents (makes it look technical) ----
        self._draw_corner_marks(frame, det.x1, det.y1, det.x2, det.y2, colour)

        # ---- Label badge ----
        label = f"{det.class_name}  {det.confidence:.0%}"
        (lw, lh), baseline = cv2.getTextSize(label, self.FONT_SMALL, 0.55, 1)
        badge_y1 = max(det.y1 - lh - baseline - 6, 0)
        badge_y2 = badge_y1 + lh + baseline + 6
        badge_x2 = det.x1 + lw + 10

        # Badge background
        cv2.rectangle(frame, (det.x1, badge_y1), (badge_x2, badge_y2), colour, -1)
        # Badge text (white)
        cv2.putText(
            frame, label,
            (det.x1 + 5, badge_y2 - baseline - 2),
            self.FONT_SMALL, 0.55, (255, 255, 255), 1, cv2.LINE_AA,
        )

    @staticmethod
    def _draw_corner_marks(
        frame: np.ndarray,
        x1: int, y1: int, x2: int, y2: int,
        colour: tuple,
        length: int = 14,
        thickness: int = 3,
    ) -> None:
        """Draw L-shaped corner marks inside a rectangle."""
        pts = [
            # top-left
            ((x1, y1 + length), (x1, y1), (x1 + length, y1)),
            # top-right
            ((x2 - length, y1), (x2, y1), (x2, y1 + length)),
            # bottom-left
            ((x1, y2 - length), (x1, y2), (x1 + length, y2)),
            # bottom-right
            ((x2 - length, y2), (x2, y2), (x2, y2 - length)),
        ]
        for (p1, vertex, p2) in pts:
            cv2.line(frame, p1, vertex, colour, thickness, cv2.LINE_AA)
            cv2.line(frame, vertex, p2, colour, thickness, cv2.LINE_AA)

    def _draw_hud_bar(
        self, frame: np.ndarray, fps: float, result: FrameResult
    ) -> None:
        """Render a dark top bar with FPS, inference time, object count."""
        h, w = frame.shape[:2]
        bar_h = 42

        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (w, bar_h), (15, 15, 15), -1)
        cv2.addWeighted(overlay, self.HUD_BG_ALPHA, frame, 1 - self.HUD_BG_ALPHA, 0, frame)

        # Accent line
        cv2.line(frame, (0, bar_h), (w, bar_h), (0, 200, 100), 2)

        # ---- Left section: logo / title ----
        cv2.putText(
            frame, "YOLOv8 | Object Detection",
            (12, 28), self.FONT_SMALL, 0.65,
            (0, 220, 120), 1, cv2.LINE_AA,
        )

        # ---- Center: FPS ----
        fps_colour = (0, 255, 100) if fps >= 15 else (0, 180, 255) if fps >= 8 else (0, 80, 255)
        fps_str = f"FPS: {fps:.1f}"
        (fw, _), _ = cv2.getTextSize(fps_str, self.FONT, 0.7, 1)
        cv2.putText(
            frame, fps_str,
            ((w - fw) // 2, 28), self.FONT, 0.7,
            fps_colour, 1, cv2.LINE_AA,
        )

        # ---- Right section: inference time + object count ----
        right_text = f"Infer: {result.inference_time_ms:.1f}ms   Objects: {result.total_objects}"
        (rw, _), _ = cv2.getTextSize(right_text, self.FONT_SMALL, 0.55, 1)
        cv2.putText(
            frame, right_text,
            (w - rw - 12, 28), self.FONT_SMALL, 0.55,
            (200, 200, 200), 1, cv2.LINE_AA,
        )

    def _draw_stats_panel(
        self, frame: np.ndarray, counts: Dict[str, int]
    ) -> None:
        """Render a semi-transparent right-side panel with per-class counts."""
        h, w = frame.shape[:2]
        panel_x = w - self.PANEL_WIDTH
        row_h   = 24
        header_h = 36
        n_rows   = len(counts)
        panel_h  = header_h + n_rows * row_h + 10

        # Clamp so it doesn't overflow vertically
        panel_y1 = 50
        panel_y2 = min(panel_y1 + panel_h, h - 5)

        overlay = frame.copy()
        cv2.rectangle(overlay, (panel_x - 8, panel_y1), (w, panel_y2), (10, 10, 10), -1)
        cv2.addWeighted(overlay, 0.70, frame, 0.30, 0, frame)

        # Header
        cv2.line(frame, (panel_x - 8, panel_y1 + header_h),
                 (w, panel_y1 + header_h), (0, 200, 100), 1)
        cv2.putText(
            frame, "DETECTIONS",
            (panel_x, panel_y1 + 24),
            self.FONT_SMALL, 0.58, (0, 220, 120), 1, cv2.LINE_AA,
        )

        # Per-class rows
        sorted_counts = sorted(counts.items(), key=lambda x: -x[1])
        max_count = sorted_counts[0][1] if sorted_counts else 1

        for i, (cls_name, cnt) in enumerate(sorted_counts):
            row_y = panel_y1 + header_h + i * row_h + row_h - 6
            if row_y > panel_y2:
                break

            # Mini bar
            bar_max_w = self.PANEL_WIDTH - 80
            bar_w = int(bar_max_w * (cnt / max_count))
            bar_y = row_y - 10
            colour = self.detector.colour_for_class(
                next((d.class_id for d in []), 0)
            )
            # Use a fixed green bar for simplicity
            cv2.rectangle(
                frame,
                (panel_x, bar_y),
                (panel_x + bar_w, bar_y + 8),
                (0, 170, 80), -1,
            )

            # Class name + count
            cv2.putText(
                frame, f"{cls_name[:14]:<14} {cnt}",
                (panel_x, row_y),
                self.FONT_SMALL, 0.45,
                (230, 230, 230), 1, cv2.LINE_AA,
            )

    def _draw_fps_graph(self, frame: np.ndarray) -> None:
        """Draw a mini line graph of recent FPS at bottom-left."""
        history = list(self._fps_history)
        if len(history) < 4:
            return

        h, w = frame.shape[:2]
        g_w, g_h = 120, 40
        gx, gy = 10, h - g_h - 10

        # Background
        overlay = frame.copy()
        cv2.rectangle(overlay, (gx - 4, gy - 4), (gx + g_w + 4, gy + g_h + 14), (10, 10, 10), -1)
        cv2.addWeighted(overlay, 0.65, frame, 0.35, 0, frame)

        # Label
        cv2.putText(
            frame, "FPS Graph",
            (gx, gy + g_h + 12),
            self.FONT_SMALL, 0.35, (160, 160, 160), 1, cv2.LINE_AA,
        )

        # Normalize
        max_fps = max(max(history), 1)
        pts = []
        for i, f in enumerate(history):
            px = gx + int(i * g_w / max(len(history) - 1, 1))
            py = gy + g_h - int(f * g_h / max_fps)
            pts.append((px, py))

        # Draw line
        for i in range(1, len(pts)):
            cv2.line(frame, pts[i - 1], pts[i], (0, 200, 100), 1, cv2.LINE_AA)

        # Latest FPS label on graph
        if pts:
            cv2.putText(
                frame, f"{history[-1]:.0f}",
                (pts[-1][0] - 10, pts[-1][1] - 4),
                self.FONT_SMALL, 0.35, (0, 255, 140), 1, cv2.LINE_AA,
            )

    # ------------------------------------------------------------------
    # Utility
    # ------------------------------------------------------------------

    @staticmethod
    def resize_for_display(frame: np.ndarray, max_width: int = 1280, max_height: int = 720) -> np.ndarray:
        """Downscale frame to fit within max_width × max_height, keeping aspect ratio."""
        h, w = frame.shape[:2]
        scale = min(max_width / w, max_height / h, 1.0)
        if scale < 1.0:
            new_w, new_h = int(w * scale), int(h * scale)
            frame = cv2.resize(frame, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
        return frame
