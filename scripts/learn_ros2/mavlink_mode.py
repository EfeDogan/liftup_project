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

    if armed:
        raise RuntimeError("Bu SITL alıştırmasına disarmed durumda başla.")

    requested_mode = "GUIDED"
    link.set_mode(requested_mode)

    for _ in range(3):
        new_heartbeat = link.wait_heartbeat(timeout=2)
        if new_heartbeat is None:
            continue

        current_mode = mavutil.mode_string_v10(new_heartbeat)
        print(f"SITL'in bildirdiği mod: {current_mode}")

        if current_mode == requested_mode:
            break
    else:
        raise RuntimeError("GUIDED geçişi heartbeat ile doğrulanamadı.")
finally:
    link.close()