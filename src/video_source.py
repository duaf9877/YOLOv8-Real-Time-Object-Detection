"""
video_source.py
---------------
Abstracts video input (webcam or file) and optional output saving.

Responsibilities
----------------
* Open and validate webcam or video file sources.
* Yield frames in a generator for the detection loop.
* Manage VideoWriter for saving annotated output.
* Provide video metadata (fps, resolution, total frames).
"""

from __future__ import annotations

import os
import time
from typing import Generator, Optional, Tuple

import cv2
import numpy as np


class VideoSourceError(Exception):
    """Raised when a video source cannot be opened."""


class VideoSource:
    """
    Context-manager-friendly video source wrapper.

    Parameters
    ----------
    source : int | str
        0 (or other int) for webcam index, or a path string for video file.
    target_fps : int
        Desired capture FPS for webcam (hint only — hardware may ignore it).
    resolution : tuple[int,int] | None
        Desired (width, height) for webcam. None = use camera default.
    """

    def __init__(
        self,
        source: int | str = 0,
        target_fps: int = 30,
        resolution: Optional[Tuple[int, int]] = None,
    ):
        self.source = source
        self.target_fps = target_fps
        self.resolution = resolution

        self._cap: Optional[cv2.VideoCapture] = None
        self._is_file: bool = isinstance(source, str)

        # Will be populated after open()
        self.actual_fps: float = 0.0
        self.width: int = 0
        self.height: int = 0
        self.total_frames: int = -1  # -1 = webcam (unknown)

    # ------------------------------------------------------------------
    # Open / Close
    # ------------------------------------------------------------------

    def open(self) -> None:
        """Open the video source. Raises VideoSourceError on failure."""
        if self._is_file:
            if not os.path.isfile(self.source):  # type: ignore[arg-type]
                raise VideoSourceError(f"Video file not found: {self.source}")
            self._cap = cv2.VideoCapture(self.source)
        else:
            self._cap = cv2.VideoCapture(int(self.source))

            # Configure webcam
            if self.resolution:
                self._cap.set(cv2.CAP_PROP_FRAME_WIDTH,  self.resolution[0])
                self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.resolution[1])
            self._cap.set(cv2.CAP_PROP_FPS, self.target_fps)

        if not self._cap.isOpened():
            source_label = f"camera index {self.source}" if not self._is_file else self.source
            raise VideoSourceError(f"Cannot open video source: {source_label}")

        # Read metadata
        self.actual_fps   = self._cap.get(cv2.CAP_PROP_FPS) or 30.0
        self.width        = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self.height       = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        self.total_frames = int(self._cap.get(cv2.CAP_PROP_FRAME_COUNT))  # -1 for webcam

    def close(self) -> None:
        if self._cap and self._cap.isOpened():
            self._cap.release()

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, *_):
        self.close()

    # ------------------------------------------------------------------
    # Frame generator
    # ------------------------------------------------------------------

    def frames(self) -> Generator[np.ndarray, None, None]:
        """
        Yield BGR frames one at a time.

        Yields
        ------
        np.ndarray
            H×W×3 uint8 BGR frame.
        """
        if self._cap is None or not self._cap.isOpened():
            raise VideoSourceError("Video source is not open.")

        while True:
            ret, frame = self._cap.read()
            if not ret:
                break  # end-of-file or capture error
            yield frame

    @property
    def is_open(self) -> bool:
        return self._cap is not None and self._cap.isOpened()

    @property
    def is_file_source(self) -> bool:
        return self._is_file

    def get_progress(self) -> float:
        """Return playback progress 0–1 (meaningful only for file sources)."""
        if not self._is_file or self.total_frames <= 0:
            return 0.0
        pos = self._cap.get(cv2.CAP_PROP_POS_FRAMES)
        return pos / self.total_frames


# ---------------------------------------------------------------------------
# Output video writer
# ---------------------------------------------------------------------------

class VideoWriter:
    """
    Wraps cv2.VideoWriter with auto codec selection and file naming.

    Parameters
    ----------
    output_path : str
        Destination .mp4 / .avi file path.
    fps : float
        Frame rate for saved video.
    width, height : int
        Frame dimensions.
    """

    PREFERRED_CODECS = ["mp4v", "avc1", "XVID"]

    def __init__(self, output_path: str, fps: float, width: int, height: int):
        self.output_path = output_path
        self.fps = fps
        self.width = width
        self.height = height

        self._writer: Optional[cv2.VideoWriter] = None
        self.frames_written: int = 0

    def open(self) -> None:
        os.makedirs(os.path.dirname(os.path.abspath(self.output_path)), exist_ok=True)
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        self._writer = cv2.VideoWriter(
            self.output_path, fourcc, self.fps, (self.width, self.height)
        )
        if not self._writer.isOpened():
            raise IOError(f"Could not open VideoWriter for: {self.output_path}")

    def write(self, frame: np.ndarray) -> None:
        if self._writer and self._writer.isOpened():
            # Ensure correct size
            if frame.shape[1] != self.width or frame.shape[0] != self.height:
                frame = cv2.resize(frame, (self.width, self.height))
            self._writer.write(frame)
            self.frames_written += 1

    def close(self) -> None:
        if self._writer and self._writer.isOpened():
            self._writer.release()

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, *_):
        self.close()

    @property
    def duration_seconds(self) -> float:
        return self.frames_written / max(self.fps, 1)
