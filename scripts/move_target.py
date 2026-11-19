#!/usr/bin/env python3
"""tracking_world içindeki kırmızı kutuyu seçilen test rotasında taşır."""

import argparse
import math
import time

from gz.msgs.boolean_pb2 import Boolean
from gz.msgs.pose_pb2 import Pose
from gz.transport import Node


POSE_SERVICE = "/world/tracking_world/set_pose/blocking"
UPDATE_HZ = 20
DEFAULT_PERIOD = {"line": 12.0, "slalom": 40.0, "range": 28.0}


def target_position(phase, end_y, pattern):
    angle = math.tau * phase
    if pattern == "range":
        return 8.0 + 2.5 * math.sin(angle), 0.0
    y = end_y * (1 - math.cos(angle)) / 2
    if pattern == "slalom":
        return 8.0 + 2.5 * math.sin(angle), y + 0.35 * abs(end_y) * math.sin(2 * angle)
    return 8.0, y


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pattern", choices=tuple(DEFAULT_PERIOD), default="line", help="Kutu rotası")
    parser.add_argument("--end-y", type=float, help="line ve slalom için Y hareketinin ölçeği (metre)")
    parser.add_argument("--period", type=float, help="Bir turun süresi (saniye)")
    args = parser.parse_args()
    slalom = args.pattern == "slalom"
    end_y = args.end_y if args.end_y is not None else (-5.0 if slalom else -3.0)
    period = args.period if args.period is not None else DEFAULT_PERIOD[args.pattern]
    if not math.isfinite(end_y) or not math.isfinite(period) or period <= 0:
        parser.error("Son Y sonlu, periyot ise sonlu ve pozitif olmalı.")

    node = Node()
    pose = Pose(name="target")
    pose.position.z = 0.75
    pose.orientation.w = 1.0

    start = time.monotonic()
    print(f"target {args.pattern} rotasını {period:g} saniyede tamamlıyor. Çıkış Ctrl+C.", flush=True)
    try:
        while True:
            tick = time.monotonic()
            phase = ((tick - start) % period) / period
            pose.position.x, pose.position.y = target_position(phase, end_y, args.pattern)
            ok, response = node.request(POSE_SERVICE, pose, Pose, Boolean, 1500)
            if not ok or not response.data:
                parser.exit(
                    1,
                    f"target pozu güncellenemedi ({POSE_SERVICE}). "
                    "tracking_world dünyasının duraklatılmadan çalıştığını kontrol et.\n",
                )
            time.sleep(max(0, tick + 1 / UPDATE_HZ - time.monotonic()))
    except KeyboardInterrupt:
        print("Hareket durdu. Kutu son konumunda kaldı.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
