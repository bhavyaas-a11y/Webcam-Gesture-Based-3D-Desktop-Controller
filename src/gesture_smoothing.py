
"""Temporal smoothing for stable gesture recognition."""


from collections import deque, Counter


class GestureSmoother:
    def __init__(self, confirm_frames=5, release_frames=8):
        self.confirm_frames = confirm_frames
        self.release_frames = release_frames

        self.history = deque(maxlen=confirm_frames)
        self.current_gesture = "UNKNOWN"
        self.unknown_count = 0

    def update(self, gesture):
        if not gesture or gesture == "UNKNOWN":
            self.unknown_count += 1
            self.history.clear()

            if self.unknown_count >= self.release_frames:
                self.current_gesture = "UNKNOWN"

            return self.current_gesture

        self.unknown_count = 0
        self.history.append(gesture)

        if len(self.history) == self.confirm_frames:
            counts = Counter(self.history)
            candidate, votes = counts.most_common(1)[0]

            if votes >= self.confirm_frames - 1:
                self.current_gesture = candidate

        return self.current_gesture