#!/usr/bin/env python3
"""tracking_world içindeki kırmızı arabayı seçilen test rotasında hareket ettirir."""

import argparse
import math
import time

from gz.msgs.boolean_pb2 import Boolean
from gz.msgs.pose_pb2 import Pose
from gz.transport import Node


POSE_SERVICE = "/world/tracking_world/set_pose/blocking"
UPDATE_HZ = 20
CAR_START_X = 11.5
CAR_START_Y = 2.0
CIRCLE_RADIUS = 3.0
DEFAULT_PERIOD = {"circle": 24.0, "route": 36.0, "line": 12.0, "slalom": 40.0, "range": 28.0}


def circle_pose(phase):
    angle = math.pi + math.tau * phase
    x = CAR_START_X + CIRCLE_RADIUS * (1.0 + math.cos(angle))
    y = CAR_START_Y + CIRCLE_RADIUS * math.sin(angle)
    # The model faces local +X. The direction of travel is tangent to the circle.
    yaw = angle + math.pi / 2.0
    return x, y, yaw


def long_route_pose(phase):
    angle = math.tau * phase
    x = CAR_START_X + 5.0 * math.sin(angle) + 2.5 * (1.0 - math.cos(angle))
    y = CAR_START_Y + 1.75 * math.sin(2.0 * angle) + 0.7 * (1.0 - math.cos(angle))
    # Derivatives of x and y give the direction of travel at each point.
    dx = 5.0 * math.cos(angle) + 2.5 * math.sin(angle)
    dy = 3.5 * math.cos(2.0 * angle) + 0.7 * math.sin(angle)
    return x, y, math.atan2(dy, dx)


def target_position(phase, end_y, pattern):
    angle = math.tau * phase
    if pattern == "range":
        return 8.0 + 2.5 * math.sin(angle), 0.0
    y = end_y * (1 - math.cos(angle)) / 2
    if pattern == "slalom":
        return 8.0 + 2.5 * math.sin(angle), y + 0.35 * abs(end_y) * math.sin(2 * angle)
    return CAR_START_X, CAR_START_Y + y


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pattern", choices=tuple(DEFAULT_PERIOD), default="circle", help="Araba rotası")
    parser.add_argument("--end-y", type=float, help="line ve slalom için Y hareketinin ölçeği (metre)")
    parser.add_argument("--period", type=float, help="Bir turun süresi (saniye)")
    args = parser.parse_args()
    slalom = args.pattern == "slalom"
    end_y = args.end_y if args.end_y is not None else (-5.0 if slalom else -3.0)
    period = args.period if args.period is not None else DEFAULT_PERIOD[args.pattern]
    if not math.isfinite(end_y) or not math.isfinite(period) or period <= 0:
        parser.error("Son Y sonlu, periyot ise sonlu ve pozitif olmalı.")

    node = Node()
    pose = Pose(name="yolo_car_red")
    pose.position.z = 0.0
    pose.orientation.w = 1.0

    start = time.monotonic()
    print(f"Kırmızı araba {args.pattern} rotasını {period:g} saniyede tamamlıyor. Çıkış Ctrl+C.", flush=True)
    try:
        while True:
            tick = time.monotonic()
            phase = ((tick - start) % period) / period
            if args.pattern in ("circle", "route"):
                route = circle_pose if args.pattern == "circle" else long_route_pose
                pose.position.x, pose.position.y, yaw = route(phase)
                pose.orientation.z = math.sin(yaw / 2.0)
                pose.orientation.w = math.cos(yaw / 2.0)
            else:
                pose.position.x, pose.position.y = target_position(phase, end_y, args.pattern)
            ok, response = node.request(POSE_SERVICE, pose, Pose, Boolean, 1500)
            if not ok or not response.data:
                parser.exit(
                    1,
                    f"Kırmızı arabanın pozu güncellenemedi ({POSE_SERVICE}). "
                    "tracking_world dünyasının duraklatılmadan çalıştığını kontrol et.\n",
                )
            time.sleep(max(0, tick + 1 / UPDATE_HZ - time.monotonic()))
    except KeyboardInterrupt:
        print("Hareket durdu. Araba son konumunda kaldı.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
