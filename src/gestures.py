
"""Basic hand gesture recognition."""

import math


def distance(point1, point2):
    """Calculate Euclidean distance between two landmarks."""
    return math.hypot(
        point1.x - point2.x,
        point1.y - point2.y
    )


def classify_gesture(landmarks):
    """
    Recognize basic gestures using 21 hand landmarks.

    Assumption: hand is approximately upright,
    with palm facing the camera.
    """

    # Fingertip and PIP landmark indices.
    fingers = {
        "index": (8, 6),
        "middle": (12, 10),
        "ring": (16, 14),
        "pinky": (20, 18),
    }

    extended = {}

    for finger, (tip, pip) in fingers.items():
        extended[finger] = (
            landmarks[tip].y < landmarks[pip].y
        )

    # Thumb-index pinch detection.
    pinch_distance = distance(
        landmarks[4],
        landmarks[8]
    )

    if pinch_distance < 0.05:
        return "PINCH"

    index = extended["index"]
    middle = extended["middle"]
    ring = extended["ring"]
    pinky = extended["pinky"]

    if index and middle and ring and pinky:
        return "OPEN PALM"

    if index and middle and not ring and not pinky:
        return "PEACE SIGN"

    if index and not middle and not ring and not pinky:
        return "POINTING"

    return "UNKNOWN"