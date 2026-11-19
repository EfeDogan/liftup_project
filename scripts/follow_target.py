#!/usr/bin/env python3
"""Kırmızı kutuyu kameradan bulur ve Iris ile mesafeli takip yapar."""

import argparse
import math
import time
from dataclasses import dataclass
from pathlib import Path

import cv2
from pymavlink import mavutil

from drone_camera import CAMERA_TOPIC, DroneCamera
from track_target import detect_red_box, red_mask


MAV = mavutil.mavlink
VELOCITY_AND_YAW_RATE = (
    MAV.POSITION_TARGET_TYPEMASK_X_IGNORE
    | MAV.POSITION_TARGET_TYPEMASK_Y_IGNORE
    | MAV.POSITION_TARGET_TYPEMASK_Z_IGNORE
    | MAV.POSITION_TARGET_TYPEMASK_AX_IGNORE
    | MAV.POSITION_TARGET_TYPEMASK_AY_IGNORE
    | MAV.POSITION_TARGET_TYPEMASK_AZ_IGNORE
    | MAV.POSITION_TARGET_TYPEMASK_YAW_IGNORE
)
CAMERA_HFOV = 2.0  # gimbal_small_3d/model.sdf
BOX_HEIGHT_M = 1.5  # tracking_world.sdf
BOX_HALF_DEPTH_M = 0.35
MIN_ALTITUDE_M = 3.0


@dataclass(frozen=True)
class TrackedBox:
    track_id: int
    bounds: tuple[float, float, float, float]
    confidence: float


class TargetLock:
    """Mevcut hedefe öncelik verir ve yeni hedefi doğrular."""

    def __init__(self):
        self.track_id = None
        self.last_seen = -math.inf
        self.streak = 0

    def update(self, candidates, now):
        current = next((box for box in candidates if box.track_id == self.track_id), None)
        if current is None:
            self.streak = 0
            if not candidates or now - self.last_seen < 0.6:
                return None
            current = max(candidates, key=lambda box: box.confidence)
            self.track_id = current.track_id
        self.last_seen = now
        self.streak += 1
        return current


class SitlLink:
    """Yerel ArduCopter SITL bağlantısında hız ve yaw komutu gönderir."""

    def __init__(self, port):
        self.connection = mavutil.mavlink_connection(f"udpin:127.0.0.1:{port}", source_system=245)
        self.remote = None
        self.heartbeat = self.attitude = self.position = None
        self.heartbeat_at = self.attitude_at = self.position_at = -math.inf
        self.last_request = -math.inf
        self.sent_motion = False

    def poll(self):
        now = time.monotonic()
        for _ in range(200):
            msg = self.connection.recv_match()
            if msg is None:
                break
            sender = (msg.get_srcSystem(), msg.get_srcComponent())
            kind = msg.get_type()
            if self.remote is None:
                if (
                    kind != "HEARTBEAT"
                    or msg.autopilot != MAV.MAV_AUTOPILOT_ARDUPILOTMEGA
                    or msg.type != MAV.MAV_TYPE_QUADROTOR
                ):
                    continue
                self.remote = sender
            if sender != self.remote:
                continue
            if kind == "HEARTBEAT":
                self.heartbeat, self.heartbeat_at = msg, now
            elif kind == "ATTITUDE":
                self.attitude, self.attitude_at = msg, now
            elif kind == "GLOBAL_POSITION_INT":
                self.position, self.position_at = msg, now

        if self.remote is not None and now - self.last_request >= 3:
            if now - min(self.attitude_at, self.position_at) > 1:
                for msg_id in (MAV.MAVLINK_MSG_ID_ATTITUDE, MAV.MAVLINK_MSG_ID_GLOBAL_POSITION_INT):
                    self.connection.mav.command_long_send(
                        *self.remote, MAV.MAV_CMD_SET_MESSAGE_INTERVAL, 0,
                        msg_id, 100_000, 0, 0, 0, 0, 0,
                    )
                self.last_request = now

    def guided(self, now):
        return (
            now - self.heartbeat_at < 2.0
            and self.heartbeat.custom_mode == MAV.COPTER_MODE_GUIDED
            and bool(self.heartbeat.base_mode & MAV.MAV_MODE_FLAG_SAFETY_ARMED)
        )

    def ready(self, now):
        return (
            self.guided(now)
            and now - min(self.attitude_at, self.position_at) < 0.8
            and self.position.relative_alt >= MIN_ALTITUDE_M * 1000
        )

    def send(self, forward, right, yaw_rate):
        self.connection.mav.set_position_target_local_ned_send(
            0, *self.remote, MAV.MAV_FRAME_BODY_OFFSET_NED, VELOCITY_AND_YAW_RATE,
            0, 0, 0, forward, right, 0, 0, 0, 0, 0, yaw_rate,
        )
        self.sent_motion = self.sent_motion or bool(forward or right or yaw_rate)

    def close(self):
        try:
            if self.sent_motion and self.guided(time.monotonic()):
                self.send(0, 0, 0)
        finally:
            self.connection.close()


def level_ray(px, py, width, height, roll, pitch, camera_yaw):
    focal_px = width / (2 * math.tan(CAMERA_HFOV / 2))
    image_right = (px - width / 2) / focal_px
    down = (py - height / 2) / focal_px
    forward = math.cos(camera_yaw) - image_right * math.sin(camera_yaw)
    right = math.sin(camera_yaw) + image_right * math.cos(camera_yaw)
    level_right = right * math.cos(roll) - down * math.sin(roll)
    rolled_down = right * math.sin(roll) + down * math.cos(roll)
    return (
        forward * math.cos(pitch) + rolled_down * math.sin(pitch),
        level_right,
        rolled_down * math.cos(pitch) - forward * math.sin(pitch),
    )


def geometry(box, frame_shape, roll, pitch, altitude=None, camera_yaw=0.0):
    height, width = frame_shape[:2]
    x1, y1, x2, y2 = box.bounds
    center_x = (x1 + x2) / 2
    forward, right, _ = level_ray(center_x, (y1 + y2) / 2, width, height, roll, pitch, camera_yaw)
    bearing = math.atan2(right, forward)
    if min(x1, y1, width - x2) < 3 or y2 - y1 < 12:
        return bearing, None
    top = level_ray(center_x, y1, width, height, roll, pitch, camera_yaw)
    top_slope = top[2] / math.hypot(*top[:2])
    if height - y2 < 3:
        # Alt kenar kesildiğinde görünen üst kenarı ve uçuş irtifasını kullan.
        if altitude is None or top_slope <= 0.05 or altitude <= BOX_HEIGHT_M:
            return bearing, None
        distance = (altitude - BOX_HEIGHT_M) / top_slope - BOX_HALF_DEPTH_M
        return bearing, max(0.0, distance)
    bottom = level_ray(center_x, y2, width, height, roll, pitch, camera_yaw)
    bottom_slope = bottom[2] / math.hypot(*bottom[:2])
    height_per_meter = bottom_slope - top_slope
    if height_per_meter <= 0.03:
        return bearing, None
    # Kutunun görünen üst ve alt köşeleri aynı derinlik düzleminde olmayabilir.
    depth_correction = BOX_HALF_DEPTH_M * (abs(bottom_slope) + abs(top_slope))
    return bearing, (BOX_HEIGHT_M + depth_correction) / height_per_meter


def velocity(bearing, distance, desired_distance, camera_yaw=0.0):
    camera_error = math.remainder(bearing - camera_yaw, math.tau)
    yaw_limit = math.radians(25)
    yaw_rate = min(yaw_limit, max(-yaw_limit, camera_error * 1.5))
    if abs(camera_error) < math.radians(3):
        yaw_rate = 0.0
    if distance is None:
        return 0.0, 0.0, yaw_rate
    error = distance - desired_distance
    if abs(error) <= 0.35:
        return 0.0, 0.0, yaw_rate
    radial_speed = min(1.2, max(-0.9, 0.8 * error))
    return radial_speed * math.cos(bearing), radial_speed * math.sin(bearing), yaw_rate


def yolo_boxes(model, frame, device):
    result = model.track(
        frame, tracker="bytetrack.yaml", persist=True, classes=[0], conf=0.1,
        device=device, verbose=False,
    )[0]
    boxes = result.boxes
    if boxes is None or boxes.id is None:
        return []
    return [
        TrackedBox(track_id, tuple(bounds), confidence)
        for track_id, bounds, confidence in zip(
            boxes.id.int().cpu().tolist(), boxes.xyxy.cpu().tolist(), boxes.conf.cpu().tolist(),
        )
    ]


def hsv_boxes(frame):
    bounds = detect_red_box(red_mask(frame))
    if bounds is None:
        return []
    x, y, width, height = bounds
    return [TrackedBox(1, (x, y, x + width, y + height), 1.0)]


def display(window, frame, box, status):
    if box is not None:
        x1, y1, x2, y2 = map(round, box.bounds)
        cv2.rectangle(frame, (x1, y1), (x2, y2), (40, 255, 40), 2)
    cv2.putText(frame, status, (10, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (40, 255, 40), 2)
    cv2.imshow(window, frame)
    return cv2.waitKey(1) in (ord("q"), 27) or cv2.getWindowProperty(
        window, cv2.WND_PROP_VISIBLE,
    ) < 1


def follow(args, find_boxes):
    link = SitlLink(args.port) if args.fly else None
    lock = TargetLock()
    last_report = -math.inf
    smoothed_range = None
    displayed = False
    gimbal_yaw_deg = args.yaw_deg if args.yaw_deg is not None else 0.0
    # Gazebo gimbal yaw işareti, drone'un NED yaw işaretinin tersidir.
    camera_yaw = -math.radians(gimbal_yaw_deg)
    window = "Iris follow - HSV" if args.hsv else "Iris follow - YOLO + ByteTrack"
    try:
        with DroneCamera(args.topic) as camera:
            if args.fly or args.yaw_deg is not None:
                camera.aim(gimbal_yaw_deg)
            while True:
                frame = camera.read(timeout=0.8 if lock.track_id is not None and link else 5)
                frame_read = time.monotonic()
                candidates = find_boxes(frame)
                now = time.monotonic()
                box = lock.update(candidates, now)
                distance = None
                forward = right = yaw_rate = 0.0
                confirmed = box is not None and lock.streak >= 3 and now - frame_read < 0.45
                if link is not None:
                    link.poll()
                ready = link.ready(now) if link is not None else False
                if box is not None:
                    attitude = link.attitude if link is not None else None
                    roll, pitch = (attitude.roll, attitude.pitch) if attitude else (0.0, 0.0)
                    altitude = link.position.relative_alt / 1000 if ready else None
                    bearing, distance = geometry(box, frame.shape, roll, pitch, altitude, camera_yaw)
                    if distance is not None and smoothed_range is not None:
                        distance = 0.40 * distance + 0.60 * smoothed_range
                    if confirmed:
                        forward, right, yaw_rate = velocity(bearing, distance, args.distance, camera_yaw)
                smoothed_range = distance
                if ready:
                    link.send(forward, right, yaw_rate)
                elif link is not None and link.guided(now) and link.sent_motion:
                    link.send(0, 0, 0)
                state = "TRACKING" if ready and confirmed else ("WAITING" if link else "PREVIEW")
                target = ("Red box" if args.hsv else f"ID {box.track_id}") if box else "No target"
                range_label = f"{distance:.1f} m" if distance is not None else "-- m"
                status = f"{state} | {target} | {range_label}"
                if ready and confirmed and distance is not None:
                    motion = "HOLDING DISTANCE"
                    if forward or right:
                        motion = "APPROACHING" if distance > args.distance else "BACKING AWAY"
                    status += f" | {motion}"
                if now - last_report >= 1:
                    print(status, flush=True)
                    last_report = now
                if not args.no_display:
                    displayed = True
                    if display(window, frame, box, status):
                        break
    finally:
        if link is not None:
            link.close()
        if displayed:
            cv2.destroyAllWindows()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    detector = parser.add_mutually_exclusive_group(required=True)
    detector.add_argument("--weights", type=Path, help="red_box sınıfıyla eğitilmiş YOLO ağırlığı")
    detector.add_argument("--hsv", action="store_true", help="Mevcut kırmızı renk algılayıcısını kullan")
    parser.add_argument("--topic", default=CAMERA_TOPIC, help="Gazebo görüntü topic'i")
    parser.add_argument("--device", help="YOLO aygıtı (ör. cpu veya 0)")
    parser.add_argument("--fly", action="store_true", help="Yerel ArduCopter SITL hız kontrolünü etkinleştir")
    parser.add_argument("--port", type=int, default=14551, help="Yerel SITL/MAVProxy UDP çıkış portu")
    parser.add_argument("--distance", type=float, default=5.0, help="İstenen yatay mesafe (metre)")
    parser.add_argument("--yaw-deg", type=float, help="Gimbal yaw açısı (uçuşta varsayılan: 0°)")
    parser.add_argument("--no-display", action="store_true", help="Yalnızca terminal durumunu göster")
    args = parser.parse_args()
    if args.weights is not None and not args.weights.is_file():
        parser.error(f"YOLO ağırlığı bulunamadı ({args.weights}).")
    if not 3.0 <= args.distance <= 10.0 or not 1024 <= args.port <= 65535:
        parser.error("Mesafe 3–10 m, UDP portu 1024–65535 arasında olmalı.")
    find_boxes = hsv_boxes
    if args.weights is not None:
        try:
            from ultralytics import YOLO
        except ImportError:
            parser.exit(1, "YOLO ve ByteTrack için Ultralytics kurulumuna ihtiyaç var. README.md dosyasına bak.\n")
        model = YOLO(args.weights, task="detect")
        if model.names.get(0) != "red_box":
            parser.error("YOLO ağırlığının sıfırıncı sınıfı red_box olmalı.")

        def find_boxes(frame):
            return yolo_boxes(model, frame, args.device)

    try:
        follow(args, find_boxes)
    except KeyboardInterrupt:
        pass
    except (RuntimeError, TimeoutError, ValueError, cv2.error) as error:
        parser.exit(1, f"{error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
