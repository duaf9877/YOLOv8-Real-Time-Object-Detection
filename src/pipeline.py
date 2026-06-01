"""
pipeline.py
-----------
Orchestrates the full detection loop.

Designed to be run in a background thread so the GUI stays responsive.
Communicates with GUI using frame_callback and stats_callback.
"""

from __future__ import annotations

import os
import threading
from dataclasses import dataclass, field
from typing import Dict, Optional

import cv2
import numpy as np

from .detector import YOLODetector
from .renderer import FrameRenderer
from .video_source import VideoSource, VideoSourceError, VideoWriter


# ---------------------------------------------------------------------------
# Status messages
# ---------------------------------------------------------------------------

@dataclass
class PipelineStatus:
    running: bool = False
    fps: float = 0.0
    total_objects: int = 0
    object_counts: Dict[str, int] = field(default_factory=dict)
    frame_index: int = 0
    progress: float = 0.0
    error: Optional[str] = None
    annotated_frame: Optional[np.ndarray] = None


# ---------------------------------------------------------------------------
# Detection Pipeline
# ---------------------------------------------------------------------------

class DetectionPipeline:
    """
    Main detection pipeline running in a background thread.
    """

    def __init__(
        self,
        source=0,
        model_name="yolov8n",
        conf_threshold=0.40,
        save_output=False,
        frame_callback=None,
        stats_callback=None,
    ):

        # GUI callbacks
        self.frame_callback = frame_callback
        self.stats_callback = stats_callback

        # Detector & renderer
        self._detector: Optional[YOLODetector] = None
        self._renderer: Optional[FrameRenderer] = None

        # Thread control
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()

        # Config
        self.model_path: str = f"{model_name}.pt"
        self.confidence: float = conf_threshold
        self.source = source
        self.save_output: bool = save_output

        self.output_path: str = os.path.join(
            "outputs",
            "detection_output.mp4"
        )

        self.show_stats_panel: bool = True
        self.max_display_width: int = 1280

    # ------------------------------------------------------------------
    # Public Interface
    # ------------------------------------------------------------------

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        """Start detection thread."""

        if self.is_running:
            return

        self._stop_event.clear()

        self._thread = threading.Thread(
            target=self._run,
            daemon=True
        )

        self._thread.start()

    def stop(self) -> None:
        """Stop detection thread."""

        self._stop_event.set()

    def set_confidence(self, value: float) -> None:
        """Update confidence threshold live."""

        self.confidence = value

        if self._detector:
            self._detector.confidence_threshold = value

    # ------------------------------------------------------------------
    # Internal helper
    # ------------------------------------------------------------------

    def _send_callbacks(self, status: PipelineStatus):

        # Send frame to GUI
        if (
            self.frame_callback
            and status.annotated_frame is not None
        ):

            self.frame_callback(
                status.annotated_frame,
                status.fps
            )

        # Send stats to GUI
        if self.stats_callback:

            formatted_stats = {}

            for cls, count in status.object_counts.items():

                # GUI expects:
                # {class_name: (count, avg_conf)}

                formatted_stats[cls] = (
                    count,
                    1.0
                )

            self.stats_callback(formatted_stats)

    # ------------------------------------------------------------------
    # Main Worker
    # ------------------------------------------------------------------

    def _run(self) -> None:

        status = PipelineStatus(running=True)

        # --------------------------------------------------------------
        # Load YOLO model
        # --------------------------------------------------------------

        try:

            if (
                self._detector is None
                or self._detector.model_path != self.model_path
            ):

                self._detector = YOLODetector(
                    model_path=self.model_path,
                    confidence_threshold=self.confidence,
                )

                self._detector.load()

            else:

                self._detector.confidence_threshold = self.confidence
                self._detector.reset_session_stats()

            self._renderer = FrameRenderer(
                self._detector,
                show_stats_panel=self.show_stats_panel,
            )

        except Exception as exc:

            status.error = f"Model load error: {exc}"
            status.running = False

            self._send_callbacks(status)

            return

        # --------------------------------------------------------------
        # Open video source
        # --------------------------------------------------------------

        try:

            video = VideoSource(source=self.source)

            video.open()

        except VideoSourceError as exc:

            status.error = str(exc)
            status.running = False

            self._send_callbacks(status)

            return

        # --------------------------------------------------------------
        # Optional video writer
        # --------------------------------------------------------------

        writer: Optional[VideoWriter] = None

        if self.save_output:

            try:

                os.makedirs(
                    os.path.dirname(
                        os.path.abspath(self.output_path)
                    ),
                    exist_ok=True
                )

                writer = VideoWriter(
                    output_path=self.output_path,
                    fps=video.actual_fps,
                    width=video.width,
                    height=video.height,
                )

                writer.open()

            except IOError as exc:

                status.error = f"Output writer error: {exc}"

        # --------------------------------------------------------------
        # Main detection loop
        # --------------------------------------------------------------

        frame_idx = 0

        try:

            for frame in video.frames():

                if self._stop_event.is_set():
                    break

                # --------------------------------------------------
                # Run detection
                # --------------------------------------------------

                result = self._detector.detect(frame)

                # --------------------------------------------------
                # Render overlays
                # --------------------------------------------------

                annotated = self._renderer.render(
                    frame,
                    result
                )

                # --------------------------------------------------
                # Save video if enabled
                # --------------------------------------------------

                if writer:
                    writer.write(annotated)

                # --------------------------------------------------
                # Update status
                # --------------------------------------------------

                status.fps = self._renderer.fps_tracker.fps

                status.total_objects = result.total_objects

                status.object_counts = dict(
                    result.object_counts
                )

                status.frame_index = frame_idx

                status.progress = video.get_progress()

                status.annotated_frame = annotated.copy()

                status.running = True

                status.error = None

                # --------------------------------------------------
                # Send updates to GUI
                # --------------------------------------------------

                self._send_callbacks(status)

                frame_idx += 1

        except Exception as exc:

            status.error = f"Runtime error: {exc}"

        finally:

            if 'video' in locals():
                video.close()

            if writer:
                writer.close()

            status.running = False

            self._send_callbacks(status)