"""MediaPipe hand tracking using the webcam module (Week 1)."""

from pathlib import Path
import time

import cv2
import mediapipe as mp

from .camera import FpsCounter, WebcamStream


MODEL_PATH = (
    Path(__file__).resolve().parent.parent
    / "models"
    / "hand_landmarker.task"
)

# Connections between the 21 hand landmarks.
HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17),
]


def draw_hand_landmarks(frame, landmarks):
    """Draw 21 hand landmarks and their skeleton connections."""
    height, width, _ = frame.shape
    points = [
        (int(landmark.x * width), int(landmark.y * height))
        for landmark in landmarks
    ]

    for start, end in HAND_CONNECTIONS:
        cv2.line(frame, points[start], points[end], (0, 255, 0), 2)

    for point in points:
        cv2.circle(frame, point, 5, (0, 0, 255), -1)


def run_hand_tracking():
    """Run real-time webcam hand tracking with skeleton overlay and FPS HUD."""
    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Hand tracking model not found: {MODEL_PATH}"
        )

    BaseOptions = mp.tasks.BaseOptions
    HandLandmarker = mp.tasks.vision.HandLandmarker
    HandLandmarkerOptions = mp.tasks.vision.HandLandmarkerOptions
    RunningMode = mp.tasks.vision.RunningMode

    options = HandLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(MODEL_PATH)),
        running_mode=RunningMode.VIDEO,
        num_hands=2,
        min_hand_detection_confidence=0.5,
        min_hand_presence_confidence=0.5,
        min_tracking_confidence=0.5,
    )

    fps_counter = FpsCounter()

    with HandLandmarker.create_from_options(options) as landmarker:
        with WebcamStream() as camera:
            try:
                while True:
                    frame = camera.read()
                    if frame is None:
                        break

                    # OpenCV uses BGR; MediaPipe expects SRGB.
                    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    mp_image = mp.Image(
                        image_format=mp.ImageFormat.SRGB,
                        data=rgb_frame,
                    )

                    timestamp_ms = time.monotonic_ns() // 1_000_000
                    results = landmarker.detect_for_video(mp_image, timestamp_ms)

                    hand_count = len(results.hand_landmarks)
                    for hand_landmarks in results.hand_landmarks:
                        draw_hand_landmarks(frame, hand_landmarks)

                    fps = fps_counter.tick()
                    cv2.putText(
                        frame,
                        f"Hands: {hand_count} | FPS: {fps:.1f}",
                        (16, 36),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.8,
                        (0, 255, 0),
                        2,
                        cv2.LINE_AA,
                    )

                    cv2.imshow("MediaPipe Hand Tracking", frame)
                    key = cv2.waitKey(1) & 0xFF
                    if key in (ord("q"), 27):
                        break
            finally:
                cv2.destroyAllWindows()


if __name__ == "__main__":
    run_hand_tracking()
