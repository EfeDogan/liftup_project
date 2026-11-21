# Drone simülasyonu

ROS 2 Jazzy, Gazebo Harmonic ve ArduPilot SITL ile ortak geliştirme ortamı. Ubuntu 24.04 veya 26.04 kullanan ekip üyeleri aynı Docker projesini çalıştırır. Bilgisayarınıza ayrıca ROS, Gazebo veya ArduPilot kurmanız gerekmez.

**Bu rehberdeki komutları kendi bilgisayarınızın terminalinde, `drone_project` klasöründe çalıştırın.** `docker compose exec` ile başlayan komutlar, ilgili programı Docker içinde açar. Eski `drone_env` / `drone_control` sanal ortamlarını etkinleştirmeyin.

## 1. Repoyu bilgisayarına indir

Bilgisayarında Git, Docker Engine ve Docker Compose bulunmalı:

```bash
docker version
docker compose version
```

İki komut da çalışmalı; `docker version` hem Client hem Server göstermeli. Docker yoksa [Ubuntu için kurulum rehberini](https://docs.docker.com/engine/install/ubuntu/) izleyin. Docker erişim izni hatası alırsanız [kurulum sonrası kullanıcı erişimini](https://docs.docker.com/engine/install/linux-postinstall/) tamamlayın.

Ekran paylaşımı ve Git için gereken yardımcı araçlar:

```bash
sudo apt update
sudo apt install git xauth xwayland
```

Projeyi saklamak istediğiniz klasörde aşağıdakileri çalıştırın:

```bash
git clone https://github.com/EfeDogan/liftup_project.git drone_project
cd drone_project
```

## 2. Docker ortamını hazırla

İlk kurulumda:

```bash
bash docker/prepare-host.sh
docker compose build
docker compose up -d
docker compose ps
```

- Hazırlık betiğini **sudo olmadan**, masaüstü oturumunuzdaki terminalde çalıştırın.
- İlk build ArduPilot'u da derler; internet, birkaç GB disk alanı ve zaman gerektirir.
- `ps` çıktısında `drone` servisi `Up` görünüyorsa ortam hazırdır. Simülasyon henüz başlamaz.

Sonraki günlerde yeniden build gerekmez:

```bash
bash docker/prepare-host.sh
docker compose up -d
```

Hazırlık betiği mevcut yerel ayarlarınızı korur ve ekran erişimini yeniler. Wayland oturumunda da aynı komutlar kullanılır.

### NVIDIA GPU ile Gazebo

Ubuntu'da NVIDIA ekran kartınız varsa Gazebo'nun 3B sahnesini ve simülasyon kamerasını GPU ile çalıştırabilirsiniz. Bu adımları her ekip üyesi kendi bilgisayarında bir kez uygular.

1. Ubuntu terminalinde `nvidia-smi` çalıştırın. Ekran kartınız listelendikten sonra [NVIDIA Container Toolkit'in Ubuntu kurulum adımlarıyla](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html#with-apt-ubuntu-debian) paketi yükleyin. Sistem genelinde kurulu Docker Engine için NVIDIA çalışma zamanını ekleyip Docker'ı yeniden başlatın. Docker'ı yeniden başlatmadan önce açık simülasyonları kapatın.

   ```bash
   sudo nvidia-ctk runtime configure --runtime=docker
   sudo systemctl restart docker
   ```

2. `drone_project` klasöründe `bash docker/prepare-host.sh` komutunu çalıştırın. Oluşan yerel `.env` dosyasına şu satırı ekleyin. Bundan sonra `docker compose up` her iki Compose dosyasını da yükler.

   ```dotenv
   COMPOSE_FILE=compose.yaml:compose.nvidia.yaml
   ```

3. İlk kurulumda yukarıdaki `docker compose build` adımını tamamlayın. Önceden oluşturulmuş bir konteyner varsa açık simülasyonu kapatın. Ardından konteyneri başlatın ve OpenGL çizicisini kontrol edin.

   ```bash
   docker compose up -d
   docker compose exec drone glxinfo -B | grep 'OpenGL renderer string'
   ```

   Çıktıda NVIDIA kartınızın modelini görmelisiniz. `llvmpipe` görünüyorsa Gazebo CPU ile çizim yapıyordur. `docker compose config` çıktısında `runtime: nvidia` ve `LIBGL_ALWAYS_SOFTWARE: "0"` değerlerini kontrol edin, ardından `docker compose up -d` komutunu tekrar çalıştırın.

## 3. Projeyi çalıştır

**Her terminalde önce aynı `drone_project` klasörüne girin.** Aşağıdaki dört program ayrı terminallerde açık kalır. Aynı bilgisayarda eski yerel Gazebo/SITL oturumunu eşzamanlı çalıştırmayın; portlar çakışır.

### Terminal 1 — Gazebo dünyası

```bash
docker compose exec drone bash /workspace/project/simulation/start-gazebo.sh tracking
```

Iris drone, gri engel ve kırmızı kutunun bulunduğu dünya açılır.

### Terminal 2 — ArduPilot ve MAVProxy

```bash
docker compose exec drone bash /workspace/project/simulation/start-sitl.sh --gui
```

SITL, harita ve konsol açılır. İlk başlangıçta GPS/EKF'nin hazır olmasını bekleyin. Bu komut drone'u kendiliğinden kaldırmaz.

### Terminal 3 — Kameradan kırmızı kutu takibi

```bash
docker compose exec drone bash -c 'python /workspace/project/scripts/track_target.py --yaw-deg -90'
```

Kamera görüntüsü açılır. Kırmızı kutunun üzerinde takip işareti ve `TRACKING` durumu görünmelidir. Bu script yalnızca görüntü takibi yapar.

### Terminal 4 — Kırmızı kutuyu hareket ettir

```bash
docker compose exec drone bash -c 'python /workspace/project/scripts/move_target.py'
```

Kutu hareket eder; takip penceresinden sonucu izleyebilirsiniz. **İlk kontrol için uçuş gerekmez.**

### İsteğe bağlı — Drone da hedefi takip etsin

MAVProxy konsolunun komut alanında aşağıdakileri sırayla girin; bunlar Ubuntu terminal komutları değildir:

```text
mode GUIDED
arm throttle
```

Arm onayı geldikten sonra:

```text
takeoff 3.5
```

Drone yaklaşık 3,5 metreye ulaştığında Terminal 3'teki görsel takipçiyi `Ctrl+C` ile durdurup uçuş takipçisini açın:

```bash
docker compose exec drone bash -c 'python /workspace/project/scripts/follow_target.py --hsv --fly --yaw-deg -90 --distance 5'
```

`TRACKING` göründüğünde Terminal 4'teki hareket scriptini durdurup mesafe test rotasını başlatın:

```bash
docker compose exec drone bash -c 'python /workspace/project/scripts/move_target.py --pattern range --period 48'
```

Drone, hedef uzaklaşınca yaklaşır; hedef yaklaşınca geri çekilerek yaklaşık 5 metre mesafeyi korumaya çalışır. İniş için takipçiyi durdurup MAVProxy'de `mode LAND` verin; inişi ve disarm durumunu bekleyin. Takipçiyi kapatmak otomatik iniş yapmaz.

## 4. Yeni script ekle ve çalıştır

Bilgisayarınızdaki editörde `scripts/yeni_script.py` dosyasını oluşturun. Örneğin:

```python
print("Yeni script Docker içinde çalışıyor.")
```

Proje klasöründeki terminalden çalıştırın:

```bash
docker compose exec drone bash -c 'python /workspace/project/scripts/yeni_script.py'
```

`scripts/` klasörü Docker'a bağlıdır. Dosyayı bilgisayarınızda kaydedin, çalışan scripti durdurup tekrar açın. **Yeni `.py` dosyası veya kod değişikliği için Docker build gerekmez.** Konteynerdeki bu kaynak klasörü salt okunurdur; düzenlemeyi kendi editörünüzde yapın.

Çıktı veya görüntü kaydedecekseniz script içinde `/workspace/runtime/` yolunu kullanın. Dosyalar bilgisayarınızdaki `runtime/` klasöründe görünür.

## 5. Yeni Gazebo dünyası ekle ve çalıştır

Dünya dosyalarını `simulation/worlds/` içine `.sdf` uzantısıyla koyun. Başlangıç için mevcut dünyayı henüz kullanılmayan bir adla kopyalayabilirsiniz:

```bash
cp simulation/worlds/tracking_world.sdf simulation/worlds/yeni_dunya.sdf
```

`yeni_dunya.sdf` dosyasını kendi editörünüzde düzenleyin. Önce çalışan Gazebo/SITL oturumunu kapatın; ardından yeni dünyayı Terminal 1'de şu komutla açın:

```bash
docker compose exec drone bash -c 'gz sim -r /workspace/project/simulation/worlds/yeni_dunya.sdf'
```

Terminal 2'de aynı SITL başlatma komutunu kullanabilirsiniz; dünya bir Iris ve ArduPilot bağlantısını içermelidir. **Yeni dünya veya SDF değişikliği için Docker build gerekmez.** Dünyayı yeniden açmanız yeterlidir.

Mevcut kamera ve hedef scriptlerini kullanacaksanız SDF içindeki `tracking_world` dünya adını, `iris_with_gimbal` modelini ve `target` hedef adını koruyun. Adlar değişirse scriptlerdeki konu/servis yolları da güncellenmelidir.

Kendi model/mesh dosyalarınızı eklemek için [model ekleme örneğine](docs/gelistirme.md#yeni-model-ekleme) bakın.

## 6. Yeni bağımlılık ekle

| Eklenen şey | Yapılacak işlem |
| --- | --- |
| Yeni Python kütüphanesi | Paket ve sürümünü `scripts/requirements.txt` içine ekleyin. |
| Yeni Ubuntu / sistem paketi | `Dockerfile` içindeki uygun `apt-get install` listesine ekleyin. |
| Yeni ROS paketi | Kaynakları `ros2_ws/src/` içine koyun; [ROS geliştirme adımlarını](docs/gelistirme.md#ros-paketi-ekleme) izleyin. |

Python veya sistem bağımlılığı değiştiğinde, çalışan simülasyonu kapattıktan sonra:

```bash
docker compose build
docker compose up -d --force-recreate
```

Sonra Terminal 1–4 komutlarıyla projeyi yeniden açın. Çalışan konteynere elle paket kurmak yerine bağımlılığı proje dosyasına yazın; böylece ekip arkadaşları da aynı ortamı kurabilir.

## 7. Ekip değişikliklerini al ve paylaş

Ekip deposundaki güncellemeleri almak için, kendi değişikliklerinizi önce commit edin veya saklayın. Ardından `main` dalında:

```bash
git switch main
git pull --ff-only
```

Yalnızca script/dünya değiştiyse ilgili programı yeniden açın. Bağımlılık veya Dockerfile değiştiyse önceki bölümdeki build ve yeniden başlatma adımlarını uygulayın.

Yeni çalışma için düzenlemeye başlamadan bir dal açın:

```bash
git switch -c feature/kisa-aciklama
```

Çalışmanızı deneyin, ardından **yalnızca değiştirdiğiniz dosyaları** ekleyip paylaşın. Örneğin yeni script için:

```bash
git add scripts/yeni_script.py
git diff --cached
git commit -m "Yeni scripti ekle"
git push -u origin feature/kisa-aciklama
```

GitHub'da bu dal için pull request açın. Dünya eklediyseniz ilgili `.sdf` ve ona ait model dosyalarını da ekleyin. `.env`, ekran çerezi, sanal ortamlar, `runtime/` ve derleme çıktıları paylaşılmaz.

Bu akış GitHub'dan klonlanmış ekip deposu içindir. `git rev-parse --show-toplevel` çıktısı **bu projenin kökü** olmalıdır.

## 8. Kapat

Uçuş varsa önce LAND, iniş ve disarm. Ardından başlattığınız programları kendi terminallerinde `Ctrl+C` ile durdurun ve proje kökünde:

```bash
docker compose down
```

Kaynak dosyaları ve `runtime/` kayıtları bilgisayarınızda kalır.

## Dosyalar nerede?

| Konum | İçerik |
| --- | --- |
| `scripts/` | Kamera, takip ve yeni Python scriptleri |
| `simulation/worlds/` | Gazebo dünya dosyaları |
| `simulation/models/` | Ekleyeceğiniz özel modeller; yükleme adımı geliştirme rehberinde |
| `ros2_ws/src/` | ROS 2 paketleri |
| `runtime/` | Yerel görüntüler, kayıtlar ve SITL durumu |
| `scripts/legacy/` | Eski denemeler; ana çalıştırma akışına dahil değil |

Sorun yaşarsanız: [Gazebo/SITL sorun giderme ve teknik ayrıntılar](docs/ardupilot-simulation.md#sorun-giderme). Model ve ROS geliştirme: [geliştirme rehberi](docs/gelistirme.md).
