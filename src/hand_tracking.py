
"""MediaPipe hand tracking using the existing webcam module."""


import math
from src.coordinate_smoothing import CoordinateSmoother
from src.controller import DesktopController

coordinate_smoother = CoordinateSmoother(alpha=0.25)
from src.controller import ControllerBridge
from .gesture_smoothing import GestureSmoother
from .gestures import classify_gesture
from pathlib import Path
import time

import cv2
import mediapipe as mp

from .camera import WebcamStream, FpsCounter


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
    """Draw hand landmarks and their connections."""

    height, width, _ = frame.shape
    points = []

    for landmark in landmarks:
        x = int(landmark.x * width)
        y = int(landmark.y * height)
        points.append((x, y))

    # Draw connections.
    for start, end in HAND_CONNECTIONS:
        cv2.line(
            frame,
            points[start],
            points[end],
            (0, 255, 0),
            2,
        )

    # Draw landmark points.
    for point in points:
        cv2.circle(frame, point, 5, (0, 0, 255), -1)


def run_hand_tracking():
    """Run real-time webcam hand tracking."""

    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Hand tracking model not found: {MODEL_PATH}"
        )

    BaseOptions = mp.tasks.BaseOptions
    HandLandmarker = mp.tasks.vision.HandLandmarker
    HandLandmarkerOptions = mp.tasks.vision.HandLandmarkerOptions
    RunningMode = mp.tasks.vision.RunningMode

    options = HandLandmarkerOptions(
        base_options=BaseOptions(
            model_asset_path=str(MODEL_PATH)
        ),
        running_mode=RunningMode.VIDEO,
        num_hands=2,
        min_hand_detection_confidence=0.5,
        min_hand_presence_confidence=0.5,
        min_tracking_confidence=0.5,
    )

    fps_counter = FpsCounter()
    smoother = GestureSmoother()
    bridge = ControllerBridge(desktop_enabled=True)
    bridge.start()
    desktop_controller = DesktopController(alpha=0.22)
    

    with HandLandmarker.create_from_options(options) as landmarker:
        with WebcamStream() as camera:

            while True:
                frame = camera.read()

                if frame is None:
                    break

                # OpenCV uses BGR; MediaPipe expects SRGB.
                rgb_frame = cv2.cvtColor(
                    frame,
                    cv2.COLOR_BGR2RGB,
                )

                mp_image = mp.Image(
                    image_format=mp.ImageFormat.SRGB,
                    data=rgb_frame,
                )

                timestamp_ms = time.monotonic_ns() // 1_000_000

                results = landmarker.detect_for_video(
                    mp_image,
                    timestamp_ms,
                )
                # for hand in results.handedness:
                    #  print(hand[0].category_name)
                

                hand_count = len(results.hand_landmarks)

                for hand_landmarks in results.hand_landmarks:
                    draw_hand_landmarks(frame, hand_landmarks)
                    

                    thumb = hand_landmarks[4]
                    index = hand_landmarks[8]
                    index_mcp = hand_landmarks[5]
                    pinky_mcp = hand_landmarks[17]

                    pinch_distance = math.hypot(
                        thumb.x - index.x,
                        thumb.y - index.y,
                )

                    palm_width = math.hypot(
                    index_mcp.x - pinky_mcp.x,
                    index_mcp.y - pinky_mcp.y,
                )

                    pinch_ratio = pinch_distance / max(palm_width, 0.001)
                    

                    raw_gesture = classify_gesture(hand_landmarks)

                    gesture = smoother.update(raw_gesture)

                    index_tip=hand_landmarks[8]
                    smooth_x, smooth_y = coordinate_smoother.update(
                        index_tip.x,
                        index_tip.y
                )
                    # Use your existing stable gesture variable here.
                    # index_tip must be the normalized index-finger tip landmark.
                   # Replace desktop_controller.update(...) with:
                    bridge.publish(
                        gesture,
                        index_tip.x,
                        index_tip.y,
                        pinch_ratio,
                )

                    cv2.putText(
                        frame,
                        gesture,
                        (30, 80),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        1,
                        (255, 0, 0),
                        2,
                    )
                    if not results.hand_landmarks:
                        coordinate_smoother.reset()
                        bridge.publish(None)

                    fps = fps_counter.tick()

                    cv2.putText(
                        frame,
                        f"Hands: {hand_count} | FPS: {fps:.1f}",
                        (16, 36),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.8,
                        (0, 255, 0),
                        2,
                    )

                    cv2.imshow("MediaPipe Hand Tracking", frame)

                    key = cv2.waitKey(1) & 0xFF

                    if key in (ord("q"), 27):
                        break

        cv2.destroyAllWindows()

if __name__ == "__main__":
    run_hand_tracking()