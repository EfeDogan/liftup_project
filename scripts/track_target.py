#!/usr/bin/env python3
"""Kırmızı kutuyu HSV ile tespit eder, OpenCV CamShift ile takip eder."""

import argparse

import cv2
import numpy as np

from drone_camera import DroneCamera, add_camera_arguments


MIN_AREA = 80
CAMSHIFT_CRITERIA = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 10, 1)


def red_mask(frame):
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    # İki hue aralığı 0/179 sınırının iki tarafındaki kırmızıyı kapsar.
    # Yüksek doygunluk eşiği bu dünyadaki açık kırmızı ekseni eler.
    low = cv2.inRange(hsv, (0, 225, 55), (10, 255, 255))
    high = cv2.inRange(hsv, (170, 225, 55), (179, 255, 255))
    return cv2.morphologyEx(
        cv2.bitwise_or(low, high), cv2.MORPH_OPEN, np.ones((3, 3), dtype=np.uint8)
    )


def detect_red_box(mask):
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contour = max(contours, key=cv2.contourArea, default=None)
    if contour is None or cv2.contourArea(contour) < MIN_AREA:
        return None
    bounds = cv2.boundingRect(contour)
    return bounds if min(bounds[2:]) >= 6 else None


class RedBoxTracker:
    def __init__(self):
        self.window = None

    def update(self, frame):
        mask = red_mask(frame)
        if self.window is not None:
            box, window = cv2.CamShift(mask, self.window, CAMSHIFT_CRITERIA)
            center, size, _ = box
            x, y, width, height = window
            support = cv2.countNonZero(mask[y:y + height, x:x + width]) if width and height else 0
            if min(size) >= 6 and support >= MIN_AREA:
                self.window = window
                return "TRACKING", center, cv2.boxPoints(box).round().astype(np.int32)
            self.window = None

        bounds = detect_red_box(mask)
        if bounds is None:
            return "SEARCHING", None, None
        x, y, width, height = bounds
        self.window = bounds
        center = (x + width / 2, y + height / 2)
        points = np.array(
            [(x, y), (x + width - 1, y), (x + width - 1, y + height - 1), (x, y + height - 1)],
            dtype=np.int32,
        )
        return "DETECTED", center, points


def draw_tracking(frame, status, center, points):
    color = (0, 255, 0) if center is not None else (0, 200, 255)
    label = status
    if center is not None:
        cx, cy = map(round, center)
        cv2.polylines(frame, [points], True, color, 2)
        cv2.drawMarker(frame, (cx, cy), color, cv2.MARKER_CROSS, 12, 2)
        label = f"{status}  x={cx}  y={cy}"
    cv2.rectangle(frame, (0, 0), (320, 38), (25, 25, 25), -1)
    cv2.putText(frame, label, (12, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.62, color, 2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_camera_arguments(parser)
    parser.add_argument("--no-display", action="store_true", help="Yalnızca durumları yazdır")
    parser.add_argument("--frames", type=int, help="Bu kadar kare işledikten sonra çık")
    args = parser.parse_args()
    if args.frames is not None and args.frames < 1:
        parser.error("Kare sayısı pozitif olmalı.")

    tracker = RedBoxTracker()
    window = "Red box tracking"
    window_open = False
    processed = 0
    previous_status = None
    try:
        with DroneCamera(args.topic) as camera:
            if args.yaw_deg is not None:
                camera.aim(args.yaw_deg)
            if not args.no_display:
                cv2.namedWindow(window, cv2.WINDOW_NORMAL)
                window_open = True
            while args.frames is None or processed < args.frames:
                frame = camera.read()
                processed += 1
                status, center, points = tracker.update(frame)
                if status != previous_status:
                    print(f"Kare {processed}: {status}", flush=True)
                    previous_status = status
                if window_open:
                    draw_tracking(frame, status, center, points)
                    cv2.imshow(window, frame)
                    if cv2.waitKey(1) in (ord("q"), 27) or cv2.getWindowProperty(
                        window, cv2.WND_PROP_VISIBLE
                    ) < 1:
                        break
    except KeyboardInterrupt:
        pass
    except (RuntimeError, TimeoutError, ValueError, cv2.error) as error:
        parser.exit(1, f"{error}\n")
    finally:
        if window_open:
            cv2.destroyAllWindows()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
