# Docker için taşınan scriptler

Kurulum, günlük çalıştırma ve yeni script/dünya ekleme: [ana README](../README.md).

Model ve ROS paketi ekleme: [geliştirme rehberi](../docs/gelistirme.md). Ayrıntılı simülasyon notları ve test sonuçları: [ArduPilot rehberi](../docs/ardupilot-simulation.md).

`drone_camera.py`, `move_target.py`, `track_target.py`, `follow_target.py` ana akıştır. `legacy/` altındaki eski denemeler kaynak olarak korunur; otomatik çalıştırmayın. Bu dosyalar ROS paketi değildir; doğrudan Python ile çalışır.

Python ortamı Docker imajında hazırdır. Burada yeni bir `drone_control` klasörü oluşturmayın. `requirements.txt`, Docker ortamındaki ek bağımlılıklardır; NumPy/OpenCV/protobuf sistem ve ROS vendor paketlerinden alınır. `requirements-jetty-original.txt` ve `README-original.md` eski kurulumun arşiv kopyalarıdır.
