# Ek geliştirme adımları

Önce [ana README](../README.md) ile Docker ortamını açın. Aşağıdaki `docker compose` komutları, bilgisayarınızdaki proje kökünde çalıştırılır.

## Yeni model ekleme

Model dosyalarını bilgisayarınızda şu düzende oluşturun. `simulation/` klasörü Docker'a bağlıdır.

```text
simulation/
├── worlds/
│   └── yeni_dunya.sdf
└── models/
    └── benim_modelim/
        ├── model.config
        ├── model.sdf
        ├── meshes/
        └── materials/
```

`meshes` ve `materials` altına modelin kullandığı dosyaları koyun. Modelinizi dünya dosyasına aşağıdaki gibi dahil edin.

```xml
<include>
  <uri>model://benim_modelim</uri>
  <pose>3 2 0 0 0 0</pose>
</include>
```

Projedeki özel model ve LiDAR dizinlerini Gazebo'nun arama yoluna ekleyerek dünyayı açın.

```bash
docker compose exec drone bash -c '
export GZ_SIM_RESOURCE_PATH="/workspace/project/simulation/models:/workspace/project/scripts/lidar/models:$GZ_SIM_RESOURCE_PATH"
gz sim -r /workspace/project/simulation/worlds/yeni_dunya.sdf
'
```

Bu komut imajdaki hazır Iris ve runway model yollarını da korur. SDF veya mesh ekledikten sonra dünyayı yeniden açmak yeterlidir. Model C++ eklentisi veya yeni sistem paketi istiyorsa imajın derleme ve bağımlılık ayarlarını da güncelleyin.

Kamera ve takip scriptleri `tracking_world`, `iris_with_gimbal`, `yolo_car_red` ve `yolo_car_blue` adlarını kullanır. Bu adları değiştirirseniz ilgili sensör konusu ve scriptleri de güncelleyin. LiDAR modelinin montaj konumu değişirse `scripts/lidar/lidar.launch.py` içindeki statik dönüşümü de güncelleyin. Mevcut başlatıcılar tek Iris içindir. İkinci drone için ayrı JSON/MAVLink portları gerekir.

## ROS paketi ekleme

`scripts/` altındaki Python dosyaları doğrudan çalıştırılır. Bir ROS 2 paketi geliştiriyorsanız kaynaklarını `ros2_ws/src/` içine koyun.

Örneğin `yeni_ros_paketi` adıyla bir Python paketi oluşturun.

```bash
docker compose exec drone bash -c 'cd /workspace/ros2_ws/src && ros2 pkg create --build-type ament_python --license Apache-2.0 --dependencies rclpy -- yeni_ros_paketi'
```

Paketinizin kodunu bilgisayarınızdaki `ros2_ws/src/yeni_ros_paketi/` altında düzenleyin. Bağımlılıklarını `package.xml` içine yazın ve `rosdep` ile kontrol edin.

```bash
docker compose exec drone bash -c 'rosdep update --rosdistro jazzy && rosdep check --from-paths src --ignore-src --rosdistro jazzy'
```

Eksik bağımlılık varsa gereken sistem paketlerini Dockerfile'a ekleyip imajı yeniden oluşturun. Ardından ROS workspace'i derleyin.

```bash
docker compose exec drone bash -c 'colcon build --symlink-install'
```

Yeni terminal komutları derlenen ortamı otomatik yükler. Mevcut açık konteyner kabuğunda `source /workspace/ros2_ws/install/setup.bash` gerekir.

Paketin çalıştırılabilirlerini listeleyin.

```bash
docker compose exec drone bash -c 'ros2 pkg executables yeni_ros_paketi'
```

Düğüm kodunu ve `setup.py` içindeki girişini ekledikten sonra aşağıdaki `DUGUM_ADI` yerine kaydettiğiniz giriş adını yazın.

```bash
docker compose exec drone bash -c 'ros2 run yeni_ros_paketi DUGUM_ADI'
```

Paketin testleri varsa çalıştırın.

```bash
docker compose exec drone bash -c 'colcon test && colcon test-result --verbose'
```

## Bağımlılık dosyaları

| Dosya | Bağımlılıklar |
| --- | --- |
| `scripts/requirements.txt` | Temel imajdaki scriptlerin ek Python kütüphaneleri |
| `scripts/tracking/setup-yolo.sh` | Ayrı `runtime/yolo-venv` ortamının CUDA, Ultralytics ve Python bağımlılıkları |
| `docker/requirements-build.txt` | ArduPilot derlemesinde gereken Python araçları |
| `docker/requirements-sitl.txt` | MAVProxy ve diğer SITL araçları |
| `Dockerfile` | Sistem paketleri, ArduPilot ve Gazebo eklentisi derlemesi |

Temel ortam NumPy, OpenCV ve protobuf için sistem ve ROS paketlerini kullanır. Bunları değiştirirken Gazebo Python bağlayıcılarıyla uyumu kontrol edin. Yalnızca YOLO bağımlılıkları değiştiğinde `setup-yolo.sh` betiğini tekrar çalıştırın.

Temel bağımlılıklar değiştiğinde çalışan simülasyon süreçlerini kapatın ve konteyneri güncelleyin.

```bash
docker compose build
docker compose up -d --force-recreate
```

Bütün ekip değişen bağımlılıkları aldıktan sonra aynı adımı uygular. Konteynere elle kurulan paketler yeniden oluşturma sırasında kaybolur.
