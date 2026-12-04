from pymavlink import mavutil

link = mavutil.mavlink_connection("udpin:127.0.0.1:14551")
try:
    heartbeat = link.wait_heartbeat(timeout=5)
    if heartbeat is None:
        raise RuntimeError("SITL'den heartbeat gelmedi")

    print("Sistem:", heartbeat.get_srcSystem())
    print("Bileşen:", heartbeat.get_srcComponent())
    print("Mod:", mavutil.mode_string_v10(heartbeat))
finally:
    link.close()