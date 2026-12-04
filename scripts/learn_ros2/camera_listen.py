import rclpy
import cv2
from cv_bridge import CvBridge
from sensor_msgs.msg import Image
from rclpy.qos import qos_profile_sensor_data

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
bridge = CvBridge() # create a CvBridge object to convert ROS2 Image messages to OpenCV images
tracker = None # define tracker

def get_camera_message(msg):
    global tracker
    #print(f"Camera message received: width={msg.width}, height={msg.height}, encoding={msg.encoding}")
    frame = bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8') # convert the ROS2 Image message to an OpenCV image
    display = frame.copy()

    if tracker is not None:
        ok, box = tracker.update(frame)

        if ok:
            x, y, w, h = box
            cv2.rectangle(display, (x, y), (x + w - 1, y + h - 1), (0, 255, 0), 2)

    cv2.imshow("Camera Feed", display)
    key = cv2.waitKey(1) & 0xFF

    if key == ord("s"):
        x, y, w, h = cv2.selectROI("Camera Feed", frame)
        if w > 0 and h > 0:
            tracker = cv2.TrackerCSRT_create()
            tracker.init(frame, (x, y, w, h))
        print(f"x={x}, y={y}, genişlik={w}, yükseklik={h}")

def main():
    rclpy.init()
    node = rclpy.create_node("camera_listen")
    node.create_subscription(Image, TOPIC, get_camera_message, qos_profile_sensor_data)
    rclpy.spin(node)


if __name__ == "__main__":
    print("Camera listener node is running. Waiting for messages...")
    main()
