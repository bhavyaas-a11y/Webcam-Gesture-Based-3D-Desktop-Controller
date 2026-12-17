"""Webcam capture utilities and live FPS counter for Week 1."""

from __future__ import annotations

import time

import cv2
import numpy as np


class FpsCounter:
    """Computes an exponentially smoothed frames-per-second measurement."""

    def __init__(self, smoothing: float = 0.9) -> None:
        self._smoothing = smoothing
        self._last_time: float | None = None
        self._fps: float = 0.0

    def tick(self) -> float:
        """Advance the timer by one frame and return the smoothed FPS."""
        now = time.perf_counter()
        if self._last_time is None:
            self._last_time = now
            return self._fps

        elapsed = now - self._last_time
        self._last_time = now
        if elapsed <= 0:
            return self._fps

        instant_fps = 1.0 / elapsed
        if self._fps == 0.0:
            self._fps = instant_fps
        else:
            self._fps = self._smoothing * self._fps + (1.0 - self._smoothing) * instant_fps
        return self._fps


class WebcamStream:
    """Context-managed OpenCV webcam reader with horizontal mirroring."""

    def __init__(
        self,
        camera_index: int = 0,
        width: int = 640,
        height: int = 480,
        mirror: bool = True,
    ) -> None:
        self.camera_index = camera_index
        self.width = width
        self.height = height
        self.mirror = mirror
        self._cap: cv2.VideoCapture | None = None

    def __enter__(self) -> WebcamStream:
        cap = cv2.VideoCapture(self.camera_index)
        if not cap.isOpened():
            cap.release()
            raise RuntimeError(
                f"Could not open webcam (index={self.camera_index}). "
                "On macOS, ensure Camera permission is enabled for your terminal/IDE."
            )
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        cap.set(cv2.CAP_PROP_FPS,30)
        self._cap = cap
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None

    def read(self) -> np.ndarray | None:
        """Capture and return a BGR frame (mirrored if configured), or None on failure."""
        if self._cap is None:
            return None
        ok, frame = self._cap.read()
        if not ok:
            return None
        if self.mirror:
            frame = cv2.flip(frame, 1)
        return frame


def run_camera_preview(window_name: str = "Webcam Preview (Step 2)") -> None:
    """Open a live mirrored webcam window with an FPS overlay until 'q' or Esc is pressed."""
    fps_counter = FpsCounter()
    with WebcamStream() as stream:
        try:
            while True:
                frame = stream.read()
                if frame is None:
                    break

                fps = fps_counter.tick()
                cv2.putText(
                    frame,
                    f"FPS: {fps:.1f}  (press 'q' or Esc to quit)",
                    (16, 36),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (0, 255, 0),
                    2,
                    cv2.LINE_AA,
                )
                cv2.imshow(window_name, frame)

                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), 27):
                    break
        finally:
            cv2.destroyAllWindows()


if __name__ == "__main__":
    run_camera_preview()