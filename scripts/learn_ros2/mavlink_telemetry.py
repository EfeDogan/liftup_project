from pymavlink import mavutil

link = mavutil.mavlink_connection("udpin:127.0.0.1:14551")
try:
    heartbeat = link.wait_heartbeat(timeout=5)
    if heartbeat is None:
        raise RuntimeError("SITL'den heartbeat gelmedi")

    print("Sistem:", heartbeat.get_srcSystem())
    print("Bileşen:", heartbeat.get_srcComponent())
    print("Mod:", mavutil.mode_string_v10(heartbeat))

    armed = bool(heartbeat.base_mode & mavutil.mavlink.MAV_MODE_FLAG_SAFETY_ARMED)
    print(f"Arm durumu: {armed}")

    position = link.recv_match(
        type="GLOBAL_POSITION_INT",
        blocking=True,
        timeout=3,
    )

    if position is None:
        print("Konum mesajı gelmedi.")
    else:
        altitude_m = position.relative_alt / 1000
        print(f"Home noktasına göre yükseklik: {altitude_m:.2f} m")
finally:
    link.close()