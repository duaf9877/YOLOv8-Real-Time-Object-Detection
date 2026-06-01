"""
detector.py
-----------
Wraps the YOLOv8 model for clean, reusable inference.

Responsibilities
----------------
* Load the YOLOv8n pretrained model (COCO 80 classes).
* Run per-frame inference and return structured DetectionResult objects.
* Expose confidence-threshold filtering.
* Track per-session detection statistics.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import List, Dict, Optional

import numpy as np

# ---------------------------------------------------------------------------
# Optional ultralytics import — gives a friendly error if missing
# ---------------------------------------------------------------------------
try:
    from ultralytics import YOLO
except ImportError as exc:
    raise ImportError(
        "ultralytics is not installed.\n"
        "Run:  pip install ultralytics"
    ) from exc


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass
class Detection:
    """A single bounding-box detection."""
    class_id: int
    class_name: str
    confidence: float
    x1: int
    y1: int
    x2: int
    y2: int

    @property
    def width(self) -> int:
        return self.x2 - self.x1

    @property
    def height(self) -> int:
        return self.y2 - self.y1

    @property
    def center(self):
        return ((self.x1 + self.x2) // 2, (self.y1 + self.y2) // 2)


@dataclass
class FrameResult:
    """Aggregated result for one processed frame."""
    detections: List[Detection] = field(default_factory=list)
    inference_time_ms: float = 0.0
    object_counts: Dict[str, int] = field(default_factory=dict)
    total_objects: int = 0

    def build_counts(self):
        """Compute per-class counts from detections list."""
        counts: Dict[str, int] = {}
        for det in self.detections:
            counts[det.class_name] = counts.get(det.class_name, 0) + 1
        self.object_counts = counts
        self.total_objects = len(self.detections)


# ---------------------------------------------------------------------------
# Detector
# ---------------------------------------------------------------------------

class YOLODetector:
    """
    Thin wrapper around ultralytics YOLO for per-frame detection.

    Parameters
    ----------
    model_path : str
        Path to .pt weights file, or a model name like 'yolov8n.pt'
        (auto-downloaded on first use).
    confidence_threshold : float
        Minimum confidence to include a detection (0–1).
    device : str
        'cpu', 'cuda', or '' (auto-detect).
    """

    # COCO 80-class colour palette (BGR)
    PALETTE = [
        (56, 56, 255), (151, 157, 255), (31, 112, 255), (29, 178, 255),
        (49, 210, 207), (10, 249, 72),  (23, 204, 146), (134, 219, 61),
        (52, 147, 26),  (187, 212, 0),  (168, 153, 44), (255, 194, 0),
        (147, 69, 52),  (255, 113, 0),  (0, 121, 255),  (255, 157, 151),
        (168, 0, 50),   (208, 0, 255),  (255, 178, 195),(255, 0, 0),
    ]

    def __init__(
        self,
        model_path: str = "yolov8n.pt",
        confidence_threshold: float = 0.40,
        device: str = "",
    ):
        self.model_path = model_path
        self.confidence_threshold = confidence_threshold
        self.device = device

        self._model: Optional[YOLO] = None
        self._class_names: Dict[int, str] = {}

        # Session stats
        self.total_frames_processed: int = 0
        self.total_detections: int = 0
        self.session_class_counts: Dict[str, int] = {}

    # ------------------------------------------------------------------
    # Model loading
    # ------------------------------------------------------------------

    def load(self) -> None:
        """Load the YOLO model. Called once before detection loop."""
        self._model = YOLO(self.model_path)
        # Extract class names from the model
        self._class_names = self._model.names  # {0: 'person', 1: 'bicycle', ...}

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    @property
    def class_names(self) -> Dict[int, str]:
        return self._class_names

    # ------------------------------------------------------------------
    # Inference
    # ------------------------------------------------------------------

    def detect(self, frame: np.ndarray) -> FrameResult:
        """
        Run YOLOv8 inference on a single BGR frame (OpenCV format).

        Parameters
        ----------
        frame : np.ndarray
            H×W×3 uint8 BGR image.

        Returns
        -------
        FrameResult
            Structured detections + counts.
        """
        if not self.is_loaded:
            raise RuntimeError("Model not loaded. Call .load() first.")

        t0 = time.perf_counter()

        results = self._model.predict(
            source=frame,
            conf=self.confidence_threshold,
            device=self.device if self.device else None,
            verbose=False,
            stream=False,
        )

        inference_ms = (time.perf_counter() - t0) * 1000.0

        frame_result = FrameResult(inference_time_ms=inference_ms)
        detections: List[Detection] = []

        for result in results:
            boxes = result.boxes
            if boxes is None:
                continue
            for box in boxes:
                xyxy = box.xyxy[0].cpu().numpy().astype(int)
                conf = float(box.conf[0].cpu().numpy())
                cls_id = int(box.cls[0].cpu().numpy())
                cls_name = self._class_names.get(cls_id, f"class_{cls_id}")

                det = Detection(
                    class_id=cls_id,
                    class_name=cls_name,
                    confidence=conf,
                    x1=xyxy[0], y1=xyxy[1],
                    x2=xyxy[2], y2=xyxy[3],
                )
                detections.append(det)

                # Session statistics
                self.session_class_counts[cls_name] = (
                    self.session_class_counts.get(cls_name, 0) + 1
                )
                self.total_detections += 1

        frame_result.detections = detections
        frame_result.build_counts()

        self.total_frames_processed += 1
        return frame_result

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def colour_for_class(self, class_id: int) -> tuple:
        """Return a stable BGR colour for a given class ID."""
        return self.PALETTE[class_id % len(self.PALETTE)]

    def reset_session_stats(self) -> None:
        self.total_frames_processed = 0
        self.total_detections = 0
        self.session_class_counts = {}
