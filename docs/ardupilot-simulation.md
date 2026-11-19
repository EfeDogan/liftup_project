# ArduPilot Iris ve kırmızı kutu takibi — Docker

Bu rehber ana makinede çalıştırılan eski Gazebo/ArduPilot akışının Docker karşılığıdır. Ana makinede `drone_env` / `drone_control` ortamını etkinleştirmeyin. Python, Gazebo eklentisi ve ArduCopter imaj içinde hazırlanır. ROS 2 Jazzy ve Gazebo Harmonic korunur; eski makinedeki Jetty sanal ortamı kopyalanmaz.

## Hangi dosyalar taşındı?

- `scripts/drone_camera.py`: gimbal kamerası; pencere veya tek kare kaydı.
- `scripts/move_target.py`: kırmızı kutunun line, range ve slalom rotaları.
- `scripts/track_target.py`: HSV + CamShift, yalnızca görsel takip.
- `scripts/follow_target.py`: HSV veya isteğe bağlı YOLO + ByteTrack; `--fly` ile MAVLink hız komutları.
- `simulation/worlds/tracking_world.sdf`: yereldeki dünya; Iris, kırmızı kutu ve engel.
- `scripts/legacy/`: eski arm, mod, kalkış/iniş, telemetri ve hareket denemeleri. Kaynak olarak korunur; yeni doğrulanmış uçuş akışının parçası değildir. Örneğin `armed_disarmed.py` başta reboot gönderir; hepsini topluca çalıştırmayın.

Scriptler ve dünya dosyası önceki yerel Gazebo kurulumundan alındı. Orijinal kurulum değiştirilmedi. Eski sanal ortamlar, `__pycache__`, `mav.parm` ve uçuş kayıtları alınmadı. `README-original.md` ve `requirements-jetty-original.txt` yalnızca önceki ortamın kayıtlarıdır; Docker kurulumu için kullanılmazlar.

## İlk hazırlık

Ana makinede, proje kökünde:

```bash
bash docker/prepare-host.sh
docker compose build
docker compose up -d
```

Başka bilgisayarda önce ana [README](../README.md) içindeki Docker ve ekran hazırlığını tamamlayın. İmaj ArduCopter ve eklentiyi şu kaynaklardan alıp derler:

| Kaynak | Sabit commit |
| --- | --- |
| [ArduPilot](https://github.com/ArduPilot/ardupilot) | `0922bcedfebdda75d6a3811e0bbaddf4481f36bd` |
| [ardupilot_gazebo](https://github.com/ArduPilot/ardupilot_gazebo) | `082a0fe231f6e63bc8d1598f1cba461d9e2ea7f5` |

Bunlar yereldeki ArduPilot kaynak sürümünü ve Gazebo eklentisinin temel sürümünü eşler. Python ortamı `/opt/drone-venv` altında `--system-site-packages` ile kurulur; NumPy, OpenCV ve protobuf Noble / ROS paketlerinden gelir. Jetty ortamının `numpy`/`opencv-python`/`protobuf` pinlerini kurmak yerel Gazebo bağlayıcılarının uyumunu bozabileceği için Docker'a özel gereksinimler kullanılır. `python` komutu doğru ortamı zaten seçer.

MAVProxy, Docker'da `1.8.74` sürümüne sabitlenir. Yereldeki `1.8.75` sürümü varsayılan bağımlılıklarına 3B harita paketleri ve daha yeni NumPy/OpenCV eklediği için Noble bilimsel paketleriyle çakışır. Standart harita/konsol kullanımı korunur; 3B harita bu imajın kapsamı değildir.

## Çalıştırma — ayrı terminaller

Her komut **ana makinede, proje kökünden** çalıştırılır. GUI için aynı masaüstü oturumu hazırlığını kullanın. Varsayılan portlar 9002 (Gazebo JSON FDM), 5760 (SITL TCP), 14550 (eski örnekler) ve 14551 (takipçi) olduğundan aynı bilgisayardaki eski yerel simülasyonu önce kendi terminalinden kapatın. ROS domain veya Gazebo partition değişikliği bu portları ayırmaz.

### Terminal 1: Gazebo

Takip dünyası:

```bash
docker compose exec drone bash /workspace/project/simulation/start-gazebo.sh tracking
```

Alternatif olarak yalnızca runway dünyası:

```bash
docker compose exec drone bash /workspace/project/simulation/start-gazebo.sh runway
```

Bu iki komutu aynı anda kullanmayın. Dünya/model/eklenti yolları imaj içinde ayarlanır; ana makinenin `/usr/local/share/...` yolu kullanılmaz. Kamera/takip scriptleri `tracking_world` adını bekler; onları **tracking** dünyasıyla kullanın.

GUI açmadan sunucu ve render sensörlerini çalıştırmak için:

```bash
docker compose exec drone bash /workspace/project/simulation/start-gazebo.sh tracking -s --headless-rendering
```

`-s` pencereyi kapatır; kamera için `--headless-rendering` EGL render yolunu seçer. Yazılımsal render yavaşsa kamera ilk karesi gecikebilir. Hedefi bulamamakla kamera karesi alamamayı ayrı değerlendirin.

### Terminal 2: ArduPilot SITL + MAVProxy

Sizin harita/konsol akışınız:

```bash
docker compose exec drone bash /workspace/project/simulation/start-sitl.sh --gui
```

Harita ve GUI konsolu olmadan, MAVProxy komut satırını bu terminalde tutmak için:

```bash
docker compose exec drone bash /workspace/project/simulation/start-sitl.sh
```

Başlatıcı `-v ArduCopter -f gazebo-iris --model JSON` seçimini ve iki `--add-param-file` argümanını korur: önce `copter.parm`, sonra `gazebo-iris.parm`. Böylece son çerçeve varsayılanları `FRAME_CLASS=1`, `FRAME_TYPE=1` olur. İmajda önceden derlenen araç `--no-rebuild` ile açılır. `-w` otomatik eklenmez.

SITL durumu/kayıtları `runtime/sitl` içinde kalır. GUI'siz modda araç günlüğü `runtime/sitl/ArduCopter.log` dosyasındadır. MAVProxy aşağıdaki adrese otomatik çıkış açar; ayrıca `out add` girmeniz gerekmez:

```text
127.0.0.1:14551
```

MAVProxy isteminde `param show FRAME_CLASS` ve `param show FRAME_TYPE` ile gerçek değerleri kontrol edin. Bunlar bir Bash komutu değildir. Başlatma parametreleri mevcut `eeprom.bin` içindeki önceden saklanan değerlerin tamamını sıfırlamaz. Eski yanlış değerler varsa yalnızca ilgili simülasyon durumunu inceleyip düzeltin; `-w` tüm SITL parametrelerini sıfırlayan bilinçli bir seçimdir.

### Terminal 3: Kamera veya görsel takip

Kamera:

```bash
docker compose exec drone bash -c 'python /workspace/project/scripts/drone_camera.py --yaw-deg -90'
```

Alternatif görsel takip:

```bash
docker compose exec drone bash -c 'python /workspace/project/scripts/track_target.py --yaw-deg -90'
```

İkisini birden açmak gerekmez. `--yaw-deg -90` başlangıçta gimbalı kutuya çevirir. Kamera ve takip ayrı ROS düğümleri değildir; Gazebo Transport'a doğrudan bağlanırlar. Uçuş olmadan da görüntüyü doğrulayabilirsiniz.

### Terminal 4: Kutuyu hareket ettirme

```bash
docker compose exec drone bash -c 'python /workspace/project/scripts/move_target.py'
```

Bu varsayılan line rotasıdır. Mesafeyi koruma testi için aşağıdaki `range` rotasını kullanın; aynı anda iki hareket scripti çalıştırmayın.

## Mesafeli uçuş denemesi

Önce kamera ve hedef hareketinin çalıştığını görün. MAVProxy'de GPS/EKF hazır olmasını ve arm kontrollerinin geçmesini bekleyin. Kontrolleri kapatmak yerine hata mesajının nedenini çözün. MAVProxy isteminde:

```text
mode GUIDED
arm throttle
```

Arm onayından sonra:

```text
takeoff 3.5
```

3,5 metreye ulaştıktan sonra ayrı ana makine terminalinde:

```bash
docker compose exec drone bash -c 'python /workspace/project/scripts/follow_target.py --hsv --fly --yaw-deg -90 --distance 5'
```

`TRACKING` durumunu gördükten sonra başka terminalde:

```bash
docker compose exec drone bash -c 'python /workspace/project/scripts/move_target.py --pattern range --period 48'
```

Burada 48 saniyelik rota, Docker doğrulamasında kullanılan tempodur; scriptin argümansız range varsayılanı 28 saniyedir. Kutunun uzaklaşmasına `APPROACHING`, yaklaşmasına `BACKING AWAY` tepkisi beklenir. `WAITING` durumunda arm/mod/irtifa/telemetri koşullarını inceleyin. Görsel `track_target.py` drone'a hareket komutu göndermez; bunu `follow_target.py --fly` yapar. İlk karşılaştırmada aynı gimbal açısını koruyun.

Bitirirken hareket scriptini ve takipçiyi `Ctrl+C` ile durdurun; MAVProxy'de `mode LAND` verip inişi/disarm durumunu doğrulayın. Takipçiden çıkmak otomatik iniş anlamına gelmez. Ana makinede `docker compose down` komutunu ancak simülasyon süreçlerini kapatmaya hazır olduğunuzda kullanın.

## Basit doğrulama komutları

Ana makinede:

```bash
docker compose exec drone bash -c 'python -c "import cv2, numpy; from pymavlink import mavutil; from gz.transport import Node; from gz.msgs.image_pb2 import Image; print(cv2.__version__, numpy.__version__, Node)"'
docker compose exec drone bash -c 'python /workspace/project/scripts/drone_camera.py --yaw-deg -90 --snapshot /workspace/runtime/camera.png'
docker compose exec drone bash -c 'python /workspace/project/scripts/track_target.py --yaw-deg -90 --no-display --frames 60'
```

İkinci ve üçüncü komut için tracking dünyası çalışmalıdır. Snapshot `runtime/camera.png` olarak ana makinede görünür. Görsel pencerelerin çıkış tuşları Q/Esc veya `Ctrl+C`'dir.

## Geliştirme ve Git

`scripts/` ve `simulation/` salt okunur olarak konteynere bağlanır; ana makinedeki editörde değiştirip scripti yeniden başlatın. Yeni Python bağımlılığı için Docker gereksinim dosyalarını güncelleyip imajı tekrar derleyin. Sanal ortamı veya bütün yerel ArduPilot ağacını Git'e eklemeyin. Sabit upstream kaynakları Docker build sırasında indirilir; proje yalnızca kendi kodunu ve yapılandırmasını taşır.

`runtime/`, `mav.parm`, `*.tlog*`, `eeprom.bin` ve Python önbellekleri Git dışında tutulur. Kaynak değişikliklerini paylaşmak için ana README'deki Git iş akışını izleyin. Ortak depo: [EfeDogan/liftup_project](https://github.com/EfeDogan/liftup_project).

YOLO seçeneği script içinde korunur, ancak temel imaj Ultralytics/PyTorch veya eğitilmiş `red_box` ağırlığını içermez. Bu seçenek ayrı bağımlılık/performans testi gerektirir; HSV doğrulamasını YOLO uçuşunun doğrulandığı şeklinde yorumlamayın.

## Sorun giderme

| Belirti | İncelenecek nokta |
| --- | --- |
| `ArduPilotPlugin` bulunamıyor | Bash kullanımı, imajın yeniden derlenmesi, `GZ_SIM_SYSTEM_PLUGIN_PATH` ve build günlüğü |
| `model://...` bulunamıyor | `GZ_SIM_RESOURCE_PATH`; host modeli yerine imajdaki modeller kullanılmalı |
| Bind / address in use / JSON yanıt yok | Ana makinede başka Gazebo/SITL oturumu ve 9002/5760 port çakışması |
| Heartbeat gelmiyor | SITL/Gazebo bağlantısı; MAVProxy `out list`; dinlenecek UDP 14551 |
| Kamera karesi yok | `tracking_world`, sensör render başlangıcı, aynı `GZ_PARTITION`, doğru kamera konusu |
| Eski örnekler birbirini etkiliyor | 14550 portunu tek alıcıyla kullanın; bu örneklerin uçuş davranışı ayrıca doğrulanmalı |
| Map / console açılmıyor | X11 hazırlığı, `DISPLAY`, wxPython importu; önce GUI'siz başlatıcıyla ayırın |
| LAND sırasında `PrecLand` uyarısı | Iris parametre dosyası precision-landing / IRLOCK ayarları da içerir. Testte bu uyarıdan sonra normal iniş ve disarm tamamlandı; `LAND` komutuyla anında disarm beklemeyin. |
| Arm reddediliyor | MAVProxy prearm mesajı, gerçek FRAME_CLASS/TYPE, GPS/EKF; kayıtlı durumun etkisi |

Kaynak: [ArduPilot Gazebo eklentisi](https://github.com/ArduPilot/ardupilot_gazebo), [SITL ve Gazebo bağlantısı](https://ardupilot.org/dev/docs/sitl-with-gazebo.html). Bu proje JSON backend kullandığı için eski Gazebo Classic talimatlarıyla karıştırmayın.

## Docker doğrulama sonucu — 19 Kasım 2026

Ubuntu 26.04.1 ana makine, Harmonic 8.15.0 ve Mesa yazılımsal render ile temiz, ayrı kayıt dizininde test edildi:

- İmaj build, sabit upstream commitleri ve `pip check` başarılı. NumPy 1.26.4, OpenCV 4.6.0, protobuf 4.21.12, pymavlink 2.4.50, MAVProxy 1.8.74.
- Kamera 640×480 kare verdi; kırmızı kutu tespit edildi, CamShift `TRACKING` durumuna geçti.
- Hedefin konumu Gazebo servisiyle değiştirildi; SITL heartbeat ve gerçek `FRAME_CLASS=1`, `FRAME_TYPE=1` değerleri doğrulandı.
- Wayland/XWayland oturumunda gerçek tracking dünyası, MAVProxy Map/Console ve OpenCV takip pencerelerinin açıldığı doğrulandı; GUI takipçi `DETECTED` → `TRACKING` durumuna geçti. Pencere içi etkileşim ve harita döşemelerinin eksiksiz yüklenmesi ayrıca değerlendirilmedi.
- Normal prearm kontrolleri beklendi; GUIDED, arm, yaklaşık 3,5 metre kalkış, HSV takibi, LAND ve disarm tamamlandı. Kontroller kapatılmadı.
- 5 m hedef, 48 saniyelik range rotası ve 55 saniyelik hareket gözleminde Gazebo konumlarından alınan 26 örnekte yatay mesafe **4,42–5,52 m**, ortanca **5,01 m** oldu. Drone'un dünya X konum aralığı 4,71 m idi; her iki hareket yönü konum verileriyle doğrulandı. Bu sonuç tek bir simülasyon senaryosudur.

Ubuntu 24.04 ana makinede, donanımsal GPU ile veya YOLO/ByteTrack modunda test yapılmadı. Legacy uçuş scriptleri yalnızca sözdizimi bakımından kontrol edildi; ayrı davranış doğrulaması yapılmadı.
