# Gazebo ile kırmızı kutu takibi

> Bu sayfa eski Jetty kurulumunun arşividir. Güncel Docker, LiDAR ve YOLO adımları [ana README'de](../README.md).

## Dosyalar

| Dosya | İçerik |
| --- | --- |
| `drone_camera.py` | Iris’in gimbal kamerasından canlı görüntü alır ve bir OpenCV penceresinde gösterir. |
| `move_target.py` | Gazebo’daki kırmızı `target` kutusunu Y ekseninde 0 ile −3 metre arasında ileri geri hareket ettirir. |
| `track_target.py` | Kameradaki kırmızı kutuyu HSV renk filtresiyle bulur, OpenCV CamShift ile takip eder ve merkezini piksel cinsinden gösterir. |
| `follow_target.py` | Kutuyu HSV veya YOLO ve ByteTrack ile izler ve uçuş modunda ArduCopter SITL'e hız ve dönüş komutları gönderir. |

## Kurulum

Demo Gazebo Jetty ile test edildi ve `ardupilot_gazebo` modellerini ve eklentilerini kullanır. Model ve eklenti yollarını deponun [kurulum bölümüne](../README.md#configure) göre ayarla.

Gazebo Jetty kurulu Ubuntu’da ilk kurulum için aşağıdaki komutları `scripts` klasöründe çalıştır. Sanal ortam Gazebo’nun sistem Python bağlayıcılarını kullanır. [Gazebo Python kurulumu](https://gazebosim.org/api/transport/15/python.html)

```bash
sudo apt install python3-venv python3-gz-transport15 python3-gz-msgs12
/usr/bin/python3 -m venv --system-site-packages drone_control
source drone_control/bin/activate
python -m pip install -r requirements.txt
```

## Çalıştırma

1. `tracking_world.sdf` dosyası `scripts` klasöründeyse Gazebo’yu o klasörden `gz sim -v4 -r ./tracking_world.sdf` ile başlat. Dosya ilk konumundaysa `gz sim -v4 -r "$HOME/drone_tracking/worlds/tracking_world.sdf"` komutunu kullan.
2. Aşağıdaki komutları ayrı terminallerde çalıştır. Her terminalde önce `scripts` klasörüne gir ve `source drone_control/bin/activate` ile ortamı etkinleştir.

   ```bash
   python drone_camera.py --yaw-deg -90   # Canlı kamera görüntüsü
   python move_target.py                 # Kırmızı kutuyu hareket ettirir
   python track_target.py --yaw-deg -90   # İşaretli takip görüntüsü
   ```

`--yaw-deg -90` gimbalı başlangıçta hedefe çevirir. Takip scripti kameraya doğrudan bağlanır ve kendi görüntü penceresini açar. Kutunun gri engelin arkasından geçtiği rotayı denemek için hareket komutuna `--end-y 5` ekle.

## Gazebo'da mesafeli uçuş testi

Gazebo ve ArduCopter SITL çalışırken MAVProxy'de `out add 127.0.0.1:14551` ile uçuş scripti için UDP çıkışı aç. GPS ve EKF hazır olduğunda sırasıyla `mode GUIDED` ve `arm throttle` komutlarını ver. Arm onayından sonra `takeoff 3.5` ile kalk ve burnu kutuya çevir. Başlangıç konumundaki kutuya bakmak için MAVProxy'de `message COMMAND_LONG 0 0 115 0 90 25 1 0 0 0 0` ile doğuya dönebilirsin. [ArduCopter GUIDED komutları](https://ardupilot.org/dev/docs/copter-commands-in-guided-mode.html)

```bash
python follow_target.py --hsv --fly --yaw-deg -90 --distance 5
# Ayrı bir terminalde, TRACKING durumunu gördükten sonra
python move_target.py --pattern range
```

Kutu kamerada hangi gimbal açısıyla görünüyorsa uçuş komutunda da o açıyı kullan. `--yaw-deg` verilmezse kamera drone'un ileri yönüne hizalanır. Başlangıç yönündeki Iris için `-90` kutunun bulunduğu tarafa bakar.

`range` rotasında kutu dünya X ekseninde 5,5 ile 10,5 metre arasında hareket eder. Takip penceresinde mesafe hedefin üstündeyken `APPROACHING`, altındayken `BACKING AWAY` görünür. İki eksenli bir rota için `--pattern slalom` kullanabilirsin. Hedef kaybolursa takipçi hız komutunu sıfırlar. Testi bitirmek için takip scriptinden çıkıp MAVProxy'de `mode LAND` çalıştır.

## YOLO ve ByteTrack seçeneği

Bu mod Ultralytics, PyTorch ve ByteTrack'in `lap` bağımlılığını kullanır. YOLO ağırlığında sınıf 0, `red_box` olarak eğitilmiş olmalı. [YOLO veri biçimi](https://docs.ultralytics.com/datasets/detect/) · [ByteTrack kullanımı](https://docs.ultralytics.com/modes/track/)

```bash
python -m pip install ultralytics 'lap>=0.5.12'
python follow_target.py --weights best.pt --yaw-deg -90
```

İkinci komut Iris başlangıç konumundayken YOLO ve ByteTrack sonucunu görüntüler. Mesafeli uçuş deneyinde YOLO kullanmak için takip komutunu aşağıdaki gibi çalıştır.

```bash
python follow_target.py --weights best.pt --fly --distance 5
```

## Takımla paylaşma

Üç Python dosyasını, bu README’yi ve `tracking_world.sdf` dosyasını birlikte paylaşabilirsin. Dünya dosyası `runway` ve `iris_with_gimbal` modellerini `model://` adresleriyle çağırır, bu yüzden ekip arkadaşlarının da `ardupilot_gazebo` kurulumuna ihtiyacı var. Her ekip üyesi `drone_control` ortamını kendi bilgisayarında oluşturur.
