
"""Connect the hand-tracking pipeline to browser and desktop controls."""

import argparse
import json
import threading
import time
import math
import pyautogui
import Quartz

pyautogui.PAUSE = 0
pyautogui.FAILSAFE = False
from websockets.sync.server import serve


HOST = "localhost"
PORT = 8765





class DesktopController:
    def __init__(self, alpha=0.18):
        pyautogui.FAILSAFE = True
        self.width, self.height = pyautogui.size()

        self.alpha = alpha
        self.x = None
        self.y = None

        self.pinch_active = False
        self.is_dragging = False
        self.pinch_start_time = 0.0

        # Two-stage thresholds: freeze aim while closing, release cleanly on open
        self.pinch_approach = 0.52   # Fingers start closing -> freeze cursor aim
        self.pinch_start = 0.30      # Fingers closed -> engage pinch
        self.pinch_release = 0.44    # Fingers open -> fire click or end drag

        # Click-Priority tuning (generous window so normal pinches ALWAYS click)
        self.hold_delay = 0.38         # Must hold >= 0.38s to enter drag mode
        self.drag_move_threshold = 20  # Or deliberately move >= 20px while pinched

        self.sensitivity = 1.5
        self.anchor_x = None
        self.anchor_y = None
        self.pinch_raw_x = None
        self.pinch_raw_y = None
        self.drag_offset_x = 0
        self.drag_offset_y = 0

    def _post_mouse_event(self, event_type, x, y):
        event = Quartz.CGEventCreateMouseEvent(
            None,
            event_type,
            (x, y),
            Quartz.kCGMouseButtonLeft,
        )
        Quartz.CGEventPost(Quartz.kCGHIDEventTap, event)

    def update(self, x, y, pinch_ratio):
        # Clamp coordinates
        x = max(0.0, min(1.0, x))
        y = max(0.0, min(1.0, y))

        # Exponential smoothing
        if self.x is None:
            self.x, self.y = x, y
        else:
            new_x = self.alpha * x + (1 - self.alpha) * self.x
            new_y = self.alpha * y + (1 - self.alpha) * self.y

            if abs(new_x - self.x) > 0.002:
                self.x = new_x
            if abs(new_y - self.y) > 0.002:
                self.y = new_y

        # Convert normalized coordinates to raw screen coordinates
        raw_screen_x = int(
            self.width / 2 + (self.x - 0.5) * self.width * self.sensitivity
        )
        raw_screen_y = int(
            self.height / 2 + (self.y - 0.5) * self.height * self.sensitivity
        )
        raw_screen_x = max(0, min(self.width - 1, raw_screen_x))
        raw_screen_y = max(0, min(self.height - 1, raw_screen_y))

        # 1. Not currently pinching
        if not self.pinch_active:
            if pinch_ratio < self.pinch_start:
                # Pinch started: lock target pixel and wait for release (Click Priority)
                self.pinch_active = True
                self.is_dragging = False
                self.pinch_start_time = time.time()

                if self.anchor_x is None:
                    self.anchor_x = raw_screen_x
                    self.anchor_y = raw_screen_y

                self.pinch_raw_x = raw_screen_x
                self.pinch_raw_y = raw_screen_y
                self.drag_offset_x = self.anchor_x - raw_screen_x
                self.drag_offset_y = self.anchor_y - raw_screen_y
                return

            elif pinch_ratio < self.pinch_approach:
                # Fingers closing toward pinch: freeze aim so cursor doesn't deviate
                if self.anchor_x is None:
                    self.anchor_x = raw_screen_x
                    self.anchor_y = raw_screen_y
                return

            else:
                # Normal pointing: update anchor and move cursor freely
                self.anchor_x = raw_screen_x
                self.anchor_y = raw_screen_y
                self._post_mouse_event(
                    Quartz.kCGEventMouseMoved, raw_screen_x, raw_screen_y
                )
                return

        # 2. Currently pinching: check if fingers opened
        if pinch_ratio > self.pinch_release:
            if self.is_dragging:
                # End drag cleanly
                drop_x = max(0, min(self.width - 1, raw_screen_x + self.drag_offset_x))
                drop_y = max(0, min(self.height - 1, raw_screen_y + self.drag_offset_y))
                self._post_mouse_event(
                    Quartz.kCGEventLeftMouseUp, drop_x, drop_y
                )
            else:
                # Priority Click: fire instant Down + Up at locked anchor
                self._post_mouse_event(
                    Quartz.kCGEventLeftMouseDown, self.anchor_x, self.anchor_y
                )
                self._post_mouse_event(
                    Quartz.kCGEventLeftMouseUp, self.anchor_x, self.anchor_y
                )

            self.pinch_active = False
            self.is_dragging = False
            self.anchor_x = None
            self.anchor_y = None
            self.drag_offset_x = 0
            self.drag_offset_y = 0
            return

        # 3. Still pinched: keep cursor frozen for click unless user deliberately holds/moves to drag
        if not self.is_dragging:
            held_duration = time.time() - self.pinch_start_time
            moved_dist = math.hypot(
                raw_screen_x - self.pinch_raw_x,
                raw_screen_y - self.pinch_raw_y,
            )
            if held_duration >= self.hold_delay or moved_dist >= self.drag_move_threshold:
                self.is_dragging = True
                self._post_mouse_event(
                    Quartz.kCGEventLeftMouseDown, self.anchor_x, self.anchor_y
                )
            else:
                # Keep cursor rock-steady so click never drifts or accidentally drags
                return

        # 4. Active drag mode: drag smoothly from locked anchor
        screen_x = max(0, min(self.width - 1, raw_screen_x + self.drag_offset_x))
        screen_y = max(0, min(self.height - 1, raw_screen_y + self.drag_offset_y))
        self._post_mouse_event(
            Quartz.kCGEventLeftMouseDragged, screen_x, screen_y
        )

    def release_all(self):
        """Release mouse button safely when stopping the controller."""
        if self.is_dragging:
            x, y = pyautogui.position()
            self._post_mouse_event(Quartz.kCGEventLeftMouseUp, x, y)

        self.pinch_active = False
        self.is_dragging = False
        self.anchor_x = None
        self.anchor_y = None
        self.drag_offset_x = 0
        self.drag_offset_y = 0



class ControllerBridge:
    """Broadcasts gesture data to connected browser clients."""

    def __init__(self, desktop_enabled=False):
        self.clients = set()
        self.lock = threading.Lock()
        self.desktop = DesktopController() if desktop_enabled else None

    def _handler(self, websocket):
        with self.lock:
            self.clients.add(websocket)

        try:
            # Keep the connection alive until the browser disconnects.
            for _ in websocket:
                pass
        finally:
            with self.lock:
                self.clients.discard(websocket)

    def _run_server(self):
        print(f"WebSocket server running at ws://{HOST}:{PORT}")
        with serve(self._handler, HOST, PORT) as server:
            server.serve_forever()

    def start(self):
        thread = threading.Thread(
            target=self._run_server,
            daemon=True
        )
        thread.start()
        time.sleep(0.5)

    def publish(self, gesture, x=None, y=None,pinch_ratio=1.0):
        """Send one stable gesture and optional normalized hand position."""

        data = {
            "gesture": gesture or "UNKNOWN",
            "x": x,
            "y": y,
            "timestamp": time.time()
        }

        message = json.dumps(data)

        with self.lock:
            clients = list(self.clients)

        for client in clients:
            try:
                client.send(message)
            except Exception:
                with self.lock:
                    self.clients.discard(client)

        if self.desktop and x is not None and y is not None:
            self.desktop.update(x, y, pinch_ratio)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--desktop",
        action="store_true",
        help="Enable PyAutoGUI desktop control"
    )
    args = parser.parse_args()

    bridge = ControllerBridge(desktop_enabled=args.desktop)
    bridge.start()

    print("Controller bridge is ready. Press Ctrl+C to stop.")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nController stopped.")