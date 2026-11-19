#!/usr/bin/env python3
"""Iris üzerindeki Gazebo kamerasından canlı görüntü alır."""

import argparse
import math
import time
from threading import Condition

import cv2
import numpy as np
from gz.msgs.double_pb2 import Double
from gz.msgs.image_pb2 import Image, PixelFormatType
from gz.transport import Node


CAMERA_TOPIC = (
    "/world/tracking_world/model/iris_with_gimbal/model/gimbal/"
    "link/pitch_link/sensor/camera/image"
)
YAW_TOPIC = "/gimbal/cmd_yaw"
RGB8 = PixelFormatType.Value("RGB_INT8")
BGR8 = PixelFormatType.Value("BGR_INT8")


class DroneCamera:
    """Kuyruk biriktirmeden en yeni BGR kareyi verir."""

    def __init__(self, topic=CAMERA_TOPIC):
        self.topic = topic
        self.node = Node()
        self._ready = Condition()
        self._latest = None
        self._yaw_publisher = None

    def __enter__(self):
        if not self.node.subscribe(Image, self.topic, self._on_image):
            raise RuntimeError(f"Kamera topic'ine abone olunamadı ({self.topic}).")
        return self

    def __exit__(self, *_):
        self.node.unsubscribe(self.topic)

    def _on_image(self, message):
        with self._ready:
            self._latest = message
            self._ready.notify()

    def aim(self, yaw_deg):
        """Simülasyondaki gimbalın başlangıç yaw açısını ayarlar."""
        if not -180 <= yaw_deg <= 180:
            raise ValueError("Kamera açısı -180 ile 180 derece arasında olmalı.")

        if self._yaw_publisher is None:
            self._yaw_publisher = self.node.advertise(YAW_TOPIC, Double)
        publisher = self._yaw_publisher
        deadline = time.monotonic() + 5
        while not publisher.has_connections():
            if time.monotonic() >= deadline:
                raise RuntimeError(f"Gimbal denetleyicisi bulunamadı ({YAW_TOPIC}).")
            time.sleep(0.05)

        command = Double(data=math.radians(yaw_deg))
        # Keşif tamamlandığında ilk mesaj henüz yeni bağlantıya ulaşmayabilir.
        for _ in range(4):
            if not publisher.publish(command):
                raise RuntimeError("Gimbal açısı gönderilemedi.")
            time.sleep(0.1)

    def read(self, timeout=5):
        with self._ready:
            if not self._ready.wait_for(lambda: self._latest is not None, timeout):
                raise TimeoutError(
                    f"Kamera karesi gelmedi ({self.topic}). Gazebo'nun çalıştığını "
                    "ve terminalin aynı GZ_PARTITION değerini kullandığını kontrol et."
                )
            message = self._latest
            self._latest = None

        if message.pixel_format_type not in (RGB8, BGR8):
            raise ValueError(f"Desteklenmeyen piksel biçimi ({message.pixel_format_type}).")

        width, height = message.width, message.height
        row_bytes = width * 3
        if (
            not width or not height or message.step < row_bytes
            or len(message.data) != height * message.step
        ):
            raise ValueError("Gazebo kamera karesinin boyutu veya satır adımı geçersiz.")

        rows = np.frombuffer(message.data, dtype=np.uint8).reshape(height, message.step)
        pixels = rows[:, :row_bytes].reshape(height, width, 3)
        if message.pixel_format_type == RGB8:
            return cv2.cvtColor(pixels, cv2.COLOR_RGB2BGR)
        return pixels.copy()


def add_camera_arguments(parser):
    parser.add_argument("--topic", default=CAMERA_TOPIC, help="Gazebo görüntü topic'i")
    parser.add_argument("--yaw-deg", type=float, help="Gimbalın başlangıç yaw açısı (derece)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_camera_arguments(parser)
    parser.add_argument("--snapshot", help="Bir kareyi görüntü dosyasına kaydet ve çık")
    args = parser.parse_args()

    window = "Drone camera"
    window_open = False
    try:
        with DroneCamera(args.topic) as camera:
            if args.yaw_deg is not None:
                camera.aim(args.yaw_deg)
            if args.snapshot:
                if args.yaw_deg is not None:
                    time.sleep(2)  # Gimbalın başlangıç açısına yaklaşmasını bekle.
                frame = camera.read()
                if not cv2.imwrite(args.snapshot, frame):
                    raise RuntimeError(f"Görüntü kaydedilemedi ({args.snapshot}).")
                print(f"{frame.shape[1]}×{frame.shape[0]} görüntü kaydedildi ({args.snapshot}).")
                return 0

            cv2.namedWindow(window, cv2.WINDOW_NORMAL)
            window_open = True
            print("Çıkmak için görüntü penceresinde Q veya Esc tuşuna bas.", flush=True)
            while True:
                cv2.imshow(window, camera.read())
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
