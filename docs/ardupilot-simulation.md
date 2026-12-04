# Gazebo, SITL ve ROS 2 bağlantıları

Başlatma sırası ve ekip kurulumu [ana README'de](../README.md). Bu sayfadaki komutları da ana makinede proje kökünden çalıştırın.

## Gazebo dünyası ve sensörler

`simulation/start-gazebo.sh tracking`, proje modelleriyle LiDAR modelini Gazebo'nun arama yoluna ekler ve `simulation/worlds/tracking_world.sdf` dünyasını açar. SDF, `iris_with_lidar` modelini `iris_with_gimbal` dünya içi adıyla yükler. `runway` seçeneği imajdaki temel pisti açar. Bu projedeki kamera ve LiDAR komutları için `tracking` seçeneğini kullanın.

| Veri | Gazebo | ROS 2 |
| --- | --- | --- |
| Kamera | `/world/tracking_world/model/iris_with_gimbal/model/gimbal/link/pitch_link/sensor/camera/image` | `/ros2_alistirma/kamera` · `sensor_msgs/msg/Image` |
| LiDAR noktaları | `/lidar/scan/points` · `gz.msgs.PointCloudPacked` | `/lidar/points` · `sensor_msgs/msg/PointCloud2` |

Kamera köprüsü ayrı çalışır. `scripts/lidar/lidar.launch.py` ise `bridge.yaml` ile nokta bulutunu `SENSOR_DATA` QoS profiliyle taşır, `base_link → lidar_link` statik dönüşümünü yayınlar ve `lidar.rviz` ayarını açar. LiDAR, Iris gövdesinden 0,16 m yukarıdadır. 360 yatay örnek, 16 dikey çizgi ve 10 Hz tarama hızı vardır. RViz gövdeye göre son taramayı gösterir. Dünya koordinatlarında biriken bir harita için ileride zaman uyumlu hareketli TF ve haritalama düğümü gerekir.

```bash
docker compose exec drone bash -c 'gz topic -l'
docker compose exec drone bash -c 'ros2 topic list -t'
docker compose exec drone bash -c 'ros2 topic info --verbose /lidar/points'
docker compose exec drone bash -c 'ros2 run tf2_ros tf2_echo base_link lidar_link'
```

## SITL başlangıcı

`start-sitl.sh`, önceden derlenmiş ArduCopter'i `gazebo-iris` çerçevesi ve `JSON` backend ile çalıştırır. `--gui` haritayı ve MAVProxy konsolunu açar. Argümansız kullanım MAVProxy komut istemini terminalde bırakır.

Başlatıcı sırasıyla `copter.parm`, `gazebo-iris.parm` ve `simulation/gimbal-yaw.sitl.parm` dosyalarını yükler. Son dosya gimbal açı sınırlarını ve servo çıkış eşlemesini ayarlar. MAVProxy takipçi için `127.0.0.1:14551` çıkışını otomatik açar. JSON FDM bağlantısı 9002, SITL TCP bağlantısı 5760 portunu kullanır. ROS domain veya Gazebo partition ayarları bu portları ayırmaz.

SITL parametreleri ve kayıtları `runtime/sitl/` altında bulunur. GUI'siz modda araç günlüğü `runtime/sitl/ArduCopter.log` dosyasına gider. MAVProxy'de `param show FRAME_CLASS`, `param show FRAME_TYPE` ve `param show MNT1_TYPE` ile etkin değerleri görebilirsiniz. Başlangıç kontrolünde beklenen değerler sırasıyla `1`, `1` ve `1`'dir. Kayıtlı parametreler için `-w` tüm SITL ayarlarını sıfırlar. Gerektiğinde önce ilgili parametreyi ve prearm mesajını kontrol edin.

## Takip ve mesafe

YOLO görüntüden araba kutularını alır, ByteTrack bunlara takip ID'si verir. Seçim tıklanan kutunun ID'sine bağlanır. Gimbal düzeltmesi güncel görüntüdeki seçili kutunun merkez hatasını kullanır. `--dist` verilirse renk eşlemesiyle kırmızı veya mavi Gazebo modeli seçilir ve yatay mesafe Gazebo'nun dünya konumlarından hesaplanır. `g`, o anda gösterilen sabit konum için tek bir SITL isteği gönderir. ID kopmaları ve yeniden seçim işi [takip notlarında](../scripts/tracking/README_todo.md).

## Sorun giderme

| Belirti | İnceleyin |
| --- | --- |
| Gazebo, RViz veya OpenCV penceresi açılmıyor | Masaüstü terminalinden `bash docker/prepare-host.sh` komutunu tekrar çalıştırın. `DISPLAY` ve XWayland oturumunu kontrol edin. |
| `model://...` veya `ArduPilotPlugin` bulunamıyor | `start-gazebo.sh tracking` ile açın. Özel dünyalarda `GZ_SIM_RESOURCE_PATH` ve Bash oturumundaki `GZ_SIM_SYSTEM_PLUGIN_PATH` değerlerini kontrol edin. |
| Bind / address in use veya JSON yanıtı yok | Açık başka Gazebo/SITL oturumu ve 9002 / 5760 port çakışması olup olmadığına bakın. |
| Başlangıç gimbal onayı gelmiyor | `start-sitl.sh` ile `gimbal-yaw.sitl.parm` yüklenmiş mi, takipçi 14551 heartbeat'ini alıyor mu ve SITL `GUIDED` modunda havada mı kontrol edin. |
| Kamera görüntüsü gelmiyor | `gz topic -l` çıktısında kamera konusu ve `ros2 topic list -t` çıktısında `/ros2_alistirma/kamera` olmalı. Kamera köprüsünün terminalindeki mesajları kontrol edin. |
| Kamera ufka bakıyor | Gazebo başlangıcında kameranın açısı gimbal ayarına bağlıdır. Havada takipçiyi açtığınızda başlangıç gimbal komutu uygulanır. Ayrıca doğru dünyanın ve araçların yüklendiğini kontrol edin. |
| RViz'de nokta görünmüyor | `/lidar/points` konusunun mesaj aldığını, PointCloud2 aboneliğinin Best Effort kullandığını, `Fixed Frame` alanının `base_link` olduğunu ve dönüşümün yayınlandığını kontrol edin. |
| `ModuleNotFoundError` veya `CUDA bulunamadı` | Konteyner içinde `bash -c` ile doğru sanal ortamın Python'unu kullanın. `docker compose exec drone nvidia-smi` ve `setup-yolo.sh` çıktılarına bakın. |
| `nvidia-smi` çalışıyor ama Gazebo yavaş | `docker compose exec drone glxinfo -B` ile OpenGL çizicisini kontrol edin. `llvmpipe` yazılımsal çizimi gösterir. NVIDIA Compose ekinin yüklendiğini kontrol edin. |
| Arm reddediliyor | MAVProxy prearm mesajına ve gerçek `FRAME_CLASS` / `FRAME_TYPE` değerlerine bakın. GPS ve EKF hazır olana kadar bekleyin. |

## İmajın sabit sürümleri

| Kaynak | Sürüm |
| --- | --- |
| [ArduPilot](https://github.com/ArduPilot/ardupilot) | `0922bcedfebdda75d6a3811e0bbaddf4481f36bd` |
| [ardupilot_gazebo](https://github.com/ArduPilot/ardupilot_gazebo) | `082a0fe231f6e63bc8d1598f1cba461d9e2ea7f5` |
| MAVProxy | `1.8.74` |
| Temel Python | `/opt/drone-venv` ve sistem/ROS paketleri |
| YOLO Python | `runtime/yolo-venv`, sürümler [kurulum betiğinde](../scripts/tracking/setup-yolo.sh) |

JSON backend ve Gazebo Harmonic bağlantısı için [ArduPilot SITL rehberi](https://ardupilot.org/dev/docs/sitl-with-gazebo.html).
