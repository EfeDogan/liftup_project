# Ek geliştirme adımları

Önce [ana README](../README.md) ile Docker ortamını açın. Aşağıdaki `docker compose` komutları, bilgisayarınızdaki proje kökünde çalıştırılır.

## Yeni model ekleme

Model dosyalarını bilgisayarınızda şu düzende oluşturun. `simulation/` klasörü zaten Docker'a bağlıdır:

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

Boş `meshes` / `materials` klasörleri şart değildir; modelin kullandığı dosyaları ekleyin. Dünya dosyasına modelinizi dahil edin:

```xml
<include>
  <uri>model://benim_modelim</uri>
  <pose>3 2 0 0 0 0</pose>
</include>
```

Özel model klasörünü Gazebo'nun arama yoluna ekleyerek dünyayı açın:

```bash
docker compose exec drone bash -c 'export GZ_SIM_RESOURCE_PATH="/workspace/project/simulation/models:$GZ_SIM_RESOURCE_PATH"; gz sim -r /workspace/project/simulation/worlds/yeni_dunya.sdf'
```

Bu komut imajdaki hazır Iris/runway model yollarını da korur. Yalnızca dosya eklemek için build gerekmez. Model C++ eklentisi veya yeni sistem paketi istiyorsa ayrıca imajın derleme/bağımlılık ayarları gerekir; dosyaları kopyalamak tek başına yeterli değildir.

Yeni dünya mevcut takip scriptlerini kullanacaksa `tracking_world`, `iris_with_gimbal` ve `target` adları korunmalı veya script yolları uyarlanmalıdır. İkinci bir drone eklemek ayrıca JSON/MAVLink portlarının ayrılmasını gerektirir; mevcut başlatıcılar tek Iris içindir.

## ROS paketi ekleme

Doğrudan Python scriptleri `scripts/` altındadır; bunlar için colcon gerekmez. Bir ROS 2 paketi geliştiriyorsanız kaynaklarını `ros2_ws/src/` içine koyun.

Mevcut olmayan `yeni_ros_paketi` adıyla örnek Python paketi oluşturma:

```bash
docker compose exec drone bash -c 'cd /workspace/ros2_ws/src && ros2 pkg create --build-type ament_python --license Apache-2.0 --dependencies rclpy -- yeni_ros_paketi'
```

Paketinizin kodunu bilgisayarınızdaki `ros2_ws/src/yeni_ros_paketi/` altında düzenleyin. Bağımlılıklarını `package.xml` içine yazın. Kontrol etmek için:

```bash
docker compose exec drone bash -c 'rosdep update --rosdistro jazzy && rosdep check --from-paths src --ignore-src --rosdistro jazzy'
```

Eksik bağımlılık varsa gereken sistem paketlerini Dockerfile'a ekleyip build/recreate uygulayın. Ardından ROS workspace'i derleyin:

```bash
docker compose exec drone bash -c 'colcon build --symlink-install'
```

Yeni terminal komutları derlenen ortamı otomatik yükler. Mevcut açık konteyner kabuğunda `source /workspace/ros2_ws/install/setup.bash` gerekir.

Paketin çalıştırılabilirlerini görmek için:

```bash
docker compose exec drone bash -c 'ros2 pkg executables yeni_ros_paketi'
```

`ros2 pkg create` tek başına çalışan bir uçuş düğümü oluşturmaz. Düğüm kodunu ve `setup.py` içindeki girişini ekledikten sonra çalıştırın; aşağıdaki `DUGUM_ADI` yerine kaydettiğiniz giriş adını yazın:

```bash
docker compose exec drone bash -c 'ros2 run yeni_ros_paketi DUGUM_ADI'
```

Paketin testleri varsa:

```bash
docker compose exec drone bash -c 'colcon test && colcon test-result --verbose'
```

## Bağımlılık dosyaları

- `scripts/requirements.txt`: ortak Python scriptlerinin ek kütüphaneleri.
- `docker/requirements-build.txt`: ArduPilot derlemesinde gereken Python araçları.
- `docker/requirements-sitl.txt`: MAVProxy gibi SITL çalışma araçları.
- `Dockerfile`: sistem paketleri, ArduPilot ve Gazebo eklentisi derlemesi.

NumPy, OpenCV ve protobuf mevcut ortamda sistem/ROS paketlerinden gelir. Yeni bir kütüphanenin bunları yükseltmesi gerekirse Gazebo Python bağlayıcılarıyla uyumunu kontrol edin. Eski Jetty gereksinim dosyasını bu ortama kurmayın.

Bağımlılık güncellemesinden sonra çalışan simülasyon süreçlerini kapatın, ardından:

```bash
docker compose build
docker compose up -d --force-recreate
```

Bütün ekip değişen bağımlılıkları aldıktan sonra aynı adımı uygular. Konteynere elle kurulan paketler yeniden oluşturma sırasında kaybolur.
