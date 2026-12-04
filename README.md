# Drone simülasyonu

ROS 2 Jazzy, Gazebo Harmonic ve ArduPilot SITL ile ortak Docker ortamı. Takip dünyasında gimbal kameralı ve LiDAR'lı Iris, iki hatchback ve engeller bulunur. RViz'de LiDAR nokta bulutunu yerdeyken inceleyebilir, YOLO + ByteTrack ile simülasyon uçuşunda seçtiğiniz aracın görüntüsünü ortalayabilirsiniz.

## 1. Depoyu klonlayın

Ubuntu masaüstünde Git, Docker Engine, Docker Compose eklentisi ve ekran erişimi için `xauth` gerekir. Wayland oturumunda pencere erişimi XWayland üzerinden sağlanır. Docker Server, oturum kullanıcınızla erişilebilir olmalıdır. [Docker'ın Ubuntu kurulumu](https://docs.docker.com/engine/install/ubuntu/), [kullanıcı erişimi](https://docs.docker.com/engine/install/linux-postinstall/).

```bash
sudo apt install git xauth xwayland
docker version
docker compose version
git clone https://github.com/EfeDogan/liftup_project.git drone_project
cd drone_project
```

Aşağıdaki Bash komutlarını her terminalde **proje kökünden** çalıştırın. ROS, Gazebo, ArduPilot ve Python konteyner içinde gelir.

## 2. Docker ortamını hazırlayın

Masaüstünüzdeki terminalden, normal kullanıcı olarak çalıştırın.

```bash
bash docker/prepare-host.sh
docker compose build
docker compose up -d
docker compose ps
```

İlk build ArduPilot'u da derler ve ağ erişimi, birkaç GB disk alanı ve zaman gerektirir. `drone` servisi `Up` olduğunda simülasyon başlatılabilir. Günlük kullanımda `bash docker/prepare-host.sh` ve `docker compose up -d` yeterlidir.

### NVIDIA ve YOLO kurulumu

LiDAR ve RViz için önce temel Compose ortamını kullanabilirsiniz. Takipçi CUDA kullandığı için YOLO akışı NVIDIA ekran kartı, CUDA 12.8 tekerlekleriyle uyumlu sürücü ve NVIDIA Container Toolkit gerektirir. Ana makinede `nvidia-smi` ile kartı kontrol edin ve Toolkit'i kurun. [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html#with-apt-ubuntu-debian), [PyTorch CUDA sürümleri](https://pytorch.org/get-started/previous-versions/).

Sistem genelinde kurulan Docker Engine için çalışma zamanını aşağıdaki komutlarla yapılandırın. Docker'ı yeniden başlatmadan önce açık simülasyonları kapatın.

```bash
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker
```

Hazırlık betiğinin oluşturduğu yerel `.env` dosyasına şu satırı ekleyin veya mevcut `COMPOSE_FILE` satırını güncelleyin.

```dotenv
COMPOSE_FILE=compose.yaml:compose.nvidia.yaml
```

Simülasyon süreçlerini kapattıktan sonra proje kökünde çalıştırın.

```bash
docker compose up -d
docker compose exec drone nvidia-smi
docker compose exec drone bash /workspace/project/scripts/tracking/setup-yolo.sh
```

Kurulum, PyTorch CUDA 12.8 ve Ultralytics'i konteynerde `/workspace/runtime/yolo-venv` ortamına kurar. İlk kurulum birkaç GB indirir. Sanal ortam `runtime/` altında yaklaşık 7 GB yer tutar ve kurulum sırasında Docker diski de geçici alana ihtiyaç duyar. Betik GPU'nun adını yazdırır, `yolov8m.pt` ağırlığını `runtime/yolo-ilk-deneme/` altında indirip yükleyerek kontrol eder. Bir sonraki açılışta aşağıdaki takip komutu doğrudan bu Python'u seçer. [Önceden eğitilmiş Ultralytics YOLOv8 modeli](https://docs.ultralytics.com/models/yolov8/).

## 3. Gazebo dünyasını açın

**Terminal 1** açık kalsın. Aynı makinedeki başka bir SITL veya Gazebo oturumu bu projeyle aynı simülasyon portlarını kullanabilir.

```bash
docker compose exec drone bash /workspace/project/simulation/start-gazebo.sh tracking
```

`tracking_world` dünyasında LiDAR'lı Iris ile kırmızı ve mavi araçlar görünür. Aşağıdaki LiDAR ve YOLO akışları bu dünyayı paylaşır.

### LiDAR nokta bulutunu RViz'de görün

Yeni bir terminalde çalıştırın. Bu adım için Gazebo yeterlidir.

```bash
docker compose exec drone bash -c 'ros2 launch /workspace/project/scripts/lidar/lidar.launch.py'
```

Launch dosyası Gazebo → ROS 2 köprüsünü, `base_link → lidar_link` dönüşümünü ve RViz'i açar. RViz, drone'a bağlı `base_link` koordinat sisteminde `/lidar/points` üzerindeki son taramayı gösterir. Konunun veri aldığını ayrı bir terminalde kontrol edebilirsiniz.

```bash
docker compose exec drone bash -c 'ros2 topic hz /lidar/points'
```

### YOLO + ByteTrack ile araç seçin

Önce NVIDIA ve YOLO kurulumunu tamamlayın. Aşağıdaki uçuş adımları Gazebo SITL içindir.

**Terminal 2 — SITL ve MAVProxy**

```bash
docker compose exec drone bash /workspace/project/simulation/start-sitl.sh --gui
```

GPS ve EKF hazır olduğunda MAVProxy komut alanına `mode GUIDED`, ardından `arm throttle` girin. Arm onayından sonra `takeoff 3.5` verin ve simülasyondaki drone'un yaklaşık 3,5 m'ye çıkmasını bekleyin.

**Terminal 3 — Kamera köprüsü**

```bash
docker compose exec drone bash -c '
kamera=/world/tracking_world/model/iris_with_gimbal/model/gimbal/link/pitch_link/sensor/camera/image
ros2 run ros_gz_bridge parameter_bridge \
  "${kamera}@sensor_msgs/msg/Image[gz.msgs.Image" \
  --ros-args -r "${kamera}:=/ros2_alistirma/kamera"
'
```

**Terminal 4 — Takip penceresi**

```bash
docker compose exec drone bash -c '/workspace/runtime/yolo-venv/bin/python /workspace/project/scripts/tracking/yolo_tracking.py --dist 5'
```

- Kırmızı veya mavi aracın kutusuna tıklayarak o anki takip ID'sini seçin. Aracı değiştirmek için diğer kutuya tıklayın. Araç yeniden algılanınca yeni ID aldıysa kutuyu yeniden seçin.
- `a` gimballe otomatik ortalamayı açar veya kapatır. `c` tek gimbal düzeltmesi yapar.
- `--dist 5` seçilen araca yatay uzaklığı ve 5 m hedeften farkını gösterir. `g` tuşu, aracın o anki konumuna göre hesaplanan 5 m uzaktaki noktaya bir kez gitme komutu verir. Araba hareket ettiğinde gönderilen nokta sabit kalır.
- `q` veya `Esc` pencereyi kapatır. Uçuşu bitirmek için MAVProxy'de `mode LAND` verip inişi ve disarm durumunu bekleyin.

**İsteğe bağlı — Kırmızı aracı uzun rotada hareket ettirin**

Ayrı bir terminalde aşağıdaki komutu açın. Dairesel rota için `--pattern circle` kullanabilirsiniz.

```bash
docker compose exec drone bash -c 'python /workspace/project/scripts/tracking/move_car.py --pattern route'
```

ID değişimiyle ilgili açık işler [takip yapılacaklar listesinde](scripts/tracking/README_todo.md).

## 4. Yeni script veya dünya ekleyin

| Konum | İçerik |
| --- | --- |
| [`scripts/learn_ros2/`](scripts/learn_ros2/) | ROS 2 mesajlaşma, kamera, MAVLink ve tek kare YOLO denemeleri |
| [`scripts/tracking/`](scripts/tracking/) | YOLO kurulumu, ByteTrack, gimbal, SITL konum denemesi ve araç rotaları |
| [`scripts/lidar/`](scripts/lidar/) | LiDAR'lı Iris modeli, ROS köprüsü, launch ve RViz ayarları |
| [`simulation/`](simulation/) | Dünya, araç modelleri, Gazebo/SITL başlatıcıları ve gimbal parametreleri |
| [`ros2_ws/src/`](ros2_ws/src/) | Colcon ile derlenen ROS 2 paketleri |
| `runtime/` | Bilgisayarınızdaki sanal ortam, model ağırlığı, görüntüler ve SITL kayıtları |

Scriptleri bilgisayarınızdaki editörde oluşturun. Örneğin `scripts/yeni_script.py` dosyasını şöyle çalıştırın.

```bash
docker compose exec drone bash -c 'python /workspace/project/scripts/yeni_script.py'
```

Dünyaları `simulation/worlds/` altına, özel modelleri `simulation/models/` altına koyun. Örneğin `tracking_world.sdf` dosyasının bir kopyasını `yeni_dunya.sdf` adıyla düzenledikten sonra aşağıdaki komutla açabilirsiniz. Önce çalışan Gazebo ve SITL süreçlerini kapatın.

```bash
docker compose exec drone bash -c '
export GZ_SIM_RESOURCE_PATH="/workspace/project/simulation/models:/workspace/project/scripts/lidar/models:$GZ_SIM_RESOURCE_PATH"
gz sim -r /workspace/project/simulation/worlds/yeni_dunya.sdf
'
```

Script, model veya SDF düzenlemelerinde ilgili programı tekrar açmak yeterlidir. `Dockerfile` ya da temel bağımlılıklar değiştiğinde `docker compose build` ve `docker compose up -d` çalıştırın. YOLO bağımlılıkları değiştiğinde `setup-yolo.sh` komutunu tekrar çalıştırın. [Scriptlerin ayrıntıları](scripts/README.md), [model ve ROS paketi ekleme](docs/gelistirme.md), [Gazebo/SITL sorun giderme](docs/ardupilot-simulation.md#sorun-giderme).

## 5. Kapatın veya güncelleyin

SITL uçuşu açıksa MAVProxy'de `mode LAND` verin. İnişten sonra açtığınız süreçleri kendi terminallerinde `Ctrl+C` ile durdurun ve `docker compose down` çalıştırın. Kaynaklar ve yerel `runtime/` kayıtları diskte kalır.

Ekip değişikliklerini almak için kendi düzenlemelerinizi kaydettikten sonra `main` dalında `git pull --ff-only` kullanın. Yeni değişiklikler için çalışma dalı açıp ilgili kaynakları ve modelleri commit edin. `.env`, ekran erişim dosyası, `runtime/`, `.pt` ağırlıkları ve derleme çıktıları Git tarafından dışarıda tutulur.
