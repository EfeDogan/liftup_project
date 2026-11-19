from pymavlink import mavutil

drone = mavutil.mavlink_connection("127.0.0.1:14550")

drone.wait_heartbeat()

print("Connection is succesful.")

lat = -35.363261
lon = 149.165230
alt = 10

drone.mav.set_position_target_global_int_send(
    0, drone.target_system, drone.target_component,
    mavutil.mavlink.MAV_FRAME_GLOBAL_RELATIVE_ALT_INT,
    0b110111111000,
    int(lat * 1e7),
    int(lon * 1e7),
    alt,
    0,0,0,0,0,0,0,0
)
