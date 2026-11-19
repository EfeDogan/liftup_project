from pymavlink import mavutil

drone = mavutil.mavlink_connection("127.0.0.1:14550")

drone.wait_heartbeat()

print("Connection is succesful.")

x = -5
y = 5
alt = 5

drone.mav.set_position_target_local_ned_send(
    0, drone.target_system, drone.target_component,
    mavutil.mavlink.MAV_FRAME_BODY_NED,
    0b110111111000,
    x,
    y,
    alt,
    0,0,0,0,0,0,0,0
)