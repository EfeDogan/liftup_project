import argparse
import math
from dataclasses import dataclass
from ultralytics import YOLO
import time
import cv2
import rclpy
import torch
from mavlink_gimbal import SitlGimbal
from cv_bridge import CvBridge
from gz.msgs.pose_v_pb2 import Pose_V
from gz.transport import Node
from sensor_msgs.msg import Image
from rclpy.executors import ExternalShutdownException
from rclpy.qos import QoSProfile, qos_profile_sensor_data
from sitl_follow import follow_point, gazebo_camera_angles, gazebo_heading, move_to_gazebo_point

pending_correction = None

"""
Köprüyü kur:

docker compose exec drone bash -c '
kamera=/world/tracking_world/model/iris_with_gimbal/model/gimbal/link/pitch_link/sensor/camera/image
ros2 run ros_gz_bridge parameter_bridge \
  "${kamera}@sensor_msgs/msg/Image[gz.msgs.Image" \
  --ros-args -r "${kamera}:=/ros2_alistirma/kamera"
'

"""

TOPIC = "/ros2_alistirma/kamera"
POSE_TOPIC = "/world/tracking_world/pose/info"
DRONE_MODEL = "iris_with_gimbal"
CAR_LABELS = {"yolo_car_red": "Kirmizi araba", "yolo_car_blue": "Mavi araba"}
WINDOW_NAME = "YOLO + ByteTrack"
CORRECTION_INTERVAL = 0.15
MAX_FRAME_AGE = 0.6
model = YOLO("/workspace/runtime/yolo-ilk-deneme/yolov8m.pt")
bridge = CvBridge() # create a CvBridge object to convert ROS2 Image messages to OpenCV images
visible_tracks = {} # dictionary to store tracked objects with their IDs and bounding box coordinates
selected_id = None


@dataclass(frozen=True)
class GazeboSample:
    received_at: float
    drone_xy: tuple[float, float]
    target_xy: tuple[float, float]
    distance_m: float
    drone_heading: float
    camera_angles: tuple[float, float]


class GazeboDistance:
    def __init__(self, desired_m):
        self.desired_m = desired_m
        self.selected_model = None
        self.models_by_track = {}
        self.latest_sample = None
        self.fixed_target = None
        self.fixed_model = None
        self.node = Node()
        if not self.node.subscribe(Pose_V, POSE_TOPIC, self.on_pose):
            raise RuntimeError("Gazebo konum bilgisine abone olunamadı.")

    def on_pose(self, msg):
        model_name = self.selected_model
        if model_name is None:
            return
        poses = {pose.name: pose for pose in msg.pose if pose.name in (DRONE_MODEL, model_name)}
        drone = poses.get(DRONE_MODEL)
        car = poses.get(model_name)
        if drone is not None and car is not None:
            distance_m = math.hypot(
                car.position.x - drone.position.x, car.position.y - drone.position.y,
            )
            car_yaw = gazebo_heading(car.orientation)
            drone_heading = gazebo_heading(drone.orientation)
            target = follow_point(car.position.x, car.position.y, car_yaw, self.desired_m)
            camera_angles = gazebo_camera_angles(drone.position, car.position, drone_heading)
            self.latest_sample = (
                model_name,
                GazeboSample(
                    time.monotonic(), (drone.position.x, drone.position.y), target, distance_m,
                    drone_heading, camera_angles,
                ),
            )

    def current_sample(self):
        latest = self.latest_sample
        if latest is None:
            return None
        model_name, sample = latest
        if model_name != self.selected_model or time.monotonic() - sample.received_at > 1.0:
            return None
        return sample

    def has_fixed_target(self):
        return self.fixed_target is not None and self.fixed_model == self.selected_model

    def go_to_preview(self, gimbal):
        if self.has_fixed_target():
            return
        sample = self.current_sample()
        if sample is None:
            print("Önce Gazebo araçlarından birini seç ve güncel konumunu bekle.")
            return
        move_to_gazebo_point(gimbal, sample.drone_xy, sample.target_xy, sample.drone_heading)
        self.fixed_target = sample.target_xy
        self.fixed_model = self.selected_model
        target_x, target_y = self.fixed_target
        print(f"{CAR_LABELS[self.fixed_model]} için sabit SITL hedefi: X={target_x:.2f} m, Y={target_y:.2f} m")

    def overlay_lines(self):
        if selected_id is None:
            return ("Takip edilen nesne: secim bekleniyor",)
        label = CAR_LABELS.get(self.selected_model)
        if label is None:
            return (f"Takip edilen nesne: ID {selected_id}  Gazebo konumu eslesmedi",)
        sample = self.current_sample()
        if sample is None:
            return (f"Takip edilen nesne: {label}  Gazebo konumu bekleniyor",)

        distance_m = sample.distance_m
        error_m = distance_m - self.desired_m
        if not self.has_fixed_target():
            target_x, target_y = sample.target_xy
            target_text = f"Takip noktasi: X {target_x:.2f} m  Y {target_y:.2f} m  [g: git]"
        else:
            target_x, target_y = self.fixed_target
            drone_x, drone_y = sample.drone_xy
            remaining_m = math.hypot(target_x - drone_x, target_y - drone_y)
            target_text = f"Sabit nokta: X {target_x:.2f} m  Y {target_y:.2f} m  Kalan: {remaining_m:.2f} m"
        return (
            f"Takip edilen nesne: {label}  {distance_m:.2f}/{self.desired_m:.2f} m  Hata: {error_m:+.2f} m",
            target_text,
        )

    def close(self):
        self.node.unsubscribe(POSE_TOPIC)


def gazebo_models_by_track(frame):
    # The two known Gazebo cars have distinct red and blue textures.
    models = {}
    for track_id, (x1, y1, x2, y2) in visible_tracks.items():
        box = frame[max(0, y1):y2, max(0, x1):x2]
        if not box.size:
            continue
        blue, green, red = box.astype("int16").transpose(2, 0, 1)
        red_ratio = ((red > 90) & (red > green + 25) & (red > blue + 25)).mean()
        blue_ratio = ((blue > 90) & (blue > green + 25) & (blue > red + 25)).mean()
        if red_ratio >= 0.05 and red_ratio > 1.5 * blue_ratio:
            models[track_id] = "yolo_car_red"
        elif blue_ratio >= 0.05 and blue_ratio > 1.5 * red_ratio:
            models[track_id] = "yolo_car_blue"
    return models


def track_cars(msg, *, distance_monitor=None, fixed_gazebo_target=False):
    global pending_correction, selected_id
    frame_received_at = time.monotonic()
    pending_correction = None
    #print(f"Camera message received: width={msg.width}, height={msg.height}, encoding={msg.encoding}")
    frame = bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8') # convert the ROS2 Image message to an OpenCV image

    # use yolo bytetrack to detect and track cars ([2]) in the frame
    result = model.track(
        frame,
        tracker="bytetrack.yaml",
        persist=True,
        imgsz=960,
        conf=0.1 if fixed_gazebo_target else 0.25,
        classes=[2],
        device="0",
        verbose=False,
    )[0]
    visible_tracks.clear()
    boxes = result.boxes

    if boxes is not None and boxes.id is not None:
        ids = boxes.id.int().cpu().tolist() # get the IDs of the tracked objects
        coordinates = boxes.xyxy.int().cpu().tolist() # get the bounding box coordinates of the tracked objects
        visible_tracks.update(zip(ids, coordinates))
    display = result.plot()
    visible_id = selected_id
    if distance_monitor is not None:
        distance_monitor.models_by_track = gazebo_models_by_track(frame)
        if fixed_gazebo_target:
            matches = [
                track_id for track_id, model_name in distance_monitor.models_by_track.items()
                if model_name == distance_monitor.selected_model
            ]
            if visible_id not in matches:
                visible_id = matches[0] if len(matches) == 1 else None
    if visible_id is not None and visible_id != selected_id:
        selected_id = visible_id
        print(f"Gazebo arabası yeniden seçildi: ID {selected_id}")
    selected_box = visible_tracks.get(visible_id)

    if selected_box is not None:
        x1, y1, x2, y2 = selected_box

        image_center_x = display.shape[1] // 2
        image_center_y = display.shape[0] // 2
        car_center_x = (x1 + x2) // 2
        car_center_y = (y1 + y2) // 2
        error_x = car_center_x - image_center_x
        error_y = car_center_y - image_center_y

        # MAVLink yaw is positive to the right; pitch is positive up.
        yaw_step_deg = pixel_error_to_step(error_x)
        pitch_step_deg = -pixel_error_to_step(error_y)

        pending_correction = (selected_id, yaw_step_deg, pitch_step_deg, frame_received_at)

        cv2.line(display, (image_center_x, image_center_y),
                (car_center_x, car_center_y), (0, 255, 255), 2)
        cv2.putText(display, f"Error X: {error_x:+d} px  Y: {error_y:+d} px", (12, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
        cv2.putText(display, f"Yaw step: {yaw_step_deg:+.2f}  Pitch step: {pitch_step_deg:+.2f}",
                    (12, 56), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)

        # Draw a green rectangle around the selected car
        cv2.rectangle(display, (x1, y1), (x2, y2), (0, 255, 0), 3)

    if distance_monitor is not None:
        for row, label in enumerate(distance_monitor.overlay_lines()):
            origin = (12, display.shape[0] - 40 + 22 * row)
            cv2.putText(display, label, origin, cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 3)
            cv2.putText(display, label, origin, cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)

    cv2.imshow(WINDOW_NAME, display)


def pixel_error_to_step(error_px):
    if abs(error_px) <= 15:
        return 0.0
    return max(-2.0, min(2.0, 0.03 * error_px))

# Define a mouse callback function to select a car by clicking on it
def on_mouse(event, x, y, flags, param):
    global selected_id

    if event != cv2.EVENT_LBUTTONDOWN:
        return

    for track_id, (x1, y1, x2, y2) in visible_tracks.items():
        if x1 <= x <= x2 and y1 <= y <= y2:
            selected_id = track_id
            if param is not None:
                param.selected_model = param.models_by_track.get(track_id)
            print(f"Selected ID: {selected_id}")
            break

def main(dist=None):
    global pending_correction
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA bulunamadı. Container içindeki yolo-venv ortamını kullan.")
    print(f"YOLO aygıtı: {torch.cuda.get_device_name(0)}")

    current_yaw_deg = 90.0
    current_pitch_deg = -15.0
    auto_enabled = False
    requested_angles = None
    next_send_at = 0.0

    rclpy.init()
    node = rclpy.create_node("car_tracker") # create a ROS2 node to track cars using YOLO
    gimbal = SitlGimbal(sitl_airborne=True)
    distance_monitor = None
    try:
        gimbal.request_angles(current_yaw_deg, current_pitch_deg)
        if not gimbal.wait_result():
            raise RuntimeError(
                f"SITL başlangıç gimbal açısını reddetti ({gimbal.last_ack_result}). "
                "SITL'i simulation/start-sitl.sh ile başlatıp gimbal ayarlarını yükle."
            )

        cv2.namedWindow(WINDOW_NAME)
        camera_qos = QoSProfile(depth=1, reliability=qos_profile_sensor_data.reliability)
        if dist is not None:
            distance_monitor = GazeboDistance(dist)
        cv2.setMouseCallback(WINDOW_NAME, on_mouse, distance_monitor)

        def on_camera(msg):
            fixed_gazebo_target = (
                auto_enabled and distance_monitor is not None and distance_monitor.has_fixed_target()
            )
            track_cars(msg, distance_monitor=distance_monitor, fixed_gazebo_target=fixed_gazebo_target)

        node.create_subscription(
            Image, TOPIC, on_camera, camera_qos,
        )
        while rclpy.ok():
            key = cv2.waitKey(1) & 0xFF
            visible = cv2.getWindowProperty(WINDOW_NAME, cv2.WND_PROP_VISIBLE)

            if key in (ord("q"), 27) or visible < 1:
                break

            result = gimbal.poll_result()
            gimbal.check_control_state()
            if result is not None:
                if result:
                    current_yaw_deg, current_pitch_deg = requested_angles
                    print(f"MAVLink: yaw={current_yaw_deg:.2f}°, pitch={current_pitch_deg:.2f}°")
                else:
                    auto_enabled = False
                    print("Komut onaylanmadı. Otomatik mod kapalı.")
                requested_angles = None

            if key == ord("a"):
                auto_enabled = not auto_enabled
                print("Otomatik ortalama:", auto_enabled)
            if key == ord("g") and distance_monitor is not None:
                distance_monitor.go_to_preview(gimbal)

            now = time.monotonic()
            correction_due = key == ord("c") or (auto_enabled and now >= next_send_at)

            if correction_due and requested_angles is None:
                pose_sample = None
                if auto_enabled and distance_monitor is not None and distance_monitor.has_fixed_target():
                    pose_sample = distance_monitor.current_sample()
                yaw_step_deg = pitch_step_deg = 0.0
                if pending_correction is not None:
                    track_id, yaw_step, pitch_step, calculated_at = pending_correction
                    if track_id == selected_id and now - calculated_at < MAX_FRAME_AGE:
                        yaw_step_deg, pitch_step_deg = yaw_step, pitch_step
                pending_correction = None
                yaw_reference, pitch_reference = (current_yaw_deg, current_pitch_deg)
                if pose_sample is not None:
                    yaw_reference, pitch_reference = pose_sample.camera_angles
                new_yaw_deg = max(-160.0, min(160.0, yaw_reference + yaw_step_deg))
                new_pitch_deg = max(-135.0, min(45.0, pitch_reference + pitch_step_deg))
                largest_change = max(abs(new_yaw_deg - current_yaw_deg), abs(new_pitch_deg - current_pitch_deg))
                if largest_change > (0.4 if pose_sample is not None else 0.0):
                    gimbal.request_angles(new_yaw_deg, new_pitch_deg)
                    requested_angles = (new_yaw_deg, new_pitch_deg)
                    next_send_at = time.monotonic() + CORRECTION_INTERVAL

            rclpy.spin_once(node, timeout_sec=0.05)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if distance_monitor is not None:
            distance_monitor.close()
        gimbal.close()
        node.destroy_node()
        rclpy.try_shutdown()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dist", type=float, help="Seçili Gazebo aracı için hedef yatay mesafe (metre)")
    args = parser.parse_args()
    if args.dist is not None and (not math.isfinite(args.dist) or args.dist <= 0.0):
        parser.error("--dist pozitif ve sonlu bir metre değeri olmalı")
    try:
        main(dist=args.dist)
    except (RuntimeError, TimeoutError) as error:
        raise SystemExit(str(error)) from error
