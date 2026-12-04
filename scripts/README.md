# Scriptler

Temiz klondan Docker ve CUDA kurulumu, LiDAR görüntüleme ve YOLO takibi [ana README'de](../README.md).

| Konum | Amaç |
| --- | --- |
| `learn_ros2/hello_publish.py`, `hello_listen.py` | İki ROS 2 düğümü arasında mesaj gönderip alma |
| `learn_ros2/camera_listen.py` | Kamera köprüsünden görüntü alma ve OpenCV'de gösterme |
| `learn_ros2/mavlink_*.py` | SITL heartbeat, mod ve telemetri denemeleri |
| `learn_ros2/yolo_detection.py` | `runtime/yolo-ilk-deneme/kamera2.png` üzerinde tek kare tespiti |
| `tracking/yolo_tracking.py` | YOLO + ByteTrack, tıklayarak seçim ve seçili aracın kadrajda ortalanması |
| `tracking/mavlink_gimbal.py`, `sitl_follow.py` | Takipçinin kullandığı SITL gimbal ve sabit konum yardımcıları |
| `tracking/move_car.py` | Gazebo'da kırmızı araç için çember, uzun rota ve ek hareket desenleri |
| `lidar/` | Iris LiDAR modeli ve takıldığı konum, ROS 2 köprüsü, launch ve RViz ayarları |
| `move_target.py` | Gazebo'daki kırmızı kutu için bağımsız hareket denemesi |

Kamera, ROS 2 ve SITL alıştırmaları için Docker içinde `python` komutu `/opt/drone-venv` ortamını kullanır. `yolo_tracking.py` ve `yolo_detection.py` için `tracking/setup-yolo.sh` ile hazırlanan `/workspace/runtime/yolo-venv/bin/python` kullanılır. Tek kare denemesi için `kamera2.png` dosyasını önce yerel `runtime/yolo-ilk-deneme/` klasörüne koyun. Kamera görüntüsü alıştırması ve takipçi ana README'deki aynı görüntü köprüsüne bağlanır.

`scripts/requirements.txt` temel imajda kullanılan ek Python bağımlılıklarını içerir. [`README-original.md`](README-original.md) ve `requirements-jetty-original.txt` önceki Jetty ortamının arşividir.
