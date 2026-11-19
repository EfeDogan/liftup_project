import sys
from pymavlink import mavutil

# Start a connection listening on a UDP port
drone = mavutil.mavlink_connection("127.0.0.1:14550")

# Restart the ArduSub board !
drone.reboot_autopilot()

# Wait for the first heartbeat
#   This sets the system and component ID of remote system for the link
drone.wait_heartbeat()
print("Connection is successful.")

# Arm
# drone.arducopter_arm() or:
drone.mav.command_long_send(
    drone.target_system,
    drone.target_component,
    mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM,
    0,
    1, 0, 0, 0, 0, 0, 0)

# wait until arming confirmed (can manually check with drone.motors_armed())
print("Waiting for the vehicle to arm")
drone.motors_armed_wait()
print('Armed!')

# Disarm
# master.arducopter_disarm() or:
drone.mav.command_long_send(
    drone.target_system,
    drone.target_component,
    mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM,
    0,
    0, 0, 0, 0, 0, 0, 0)

# wait until disarming confirmed
print("Waiting for the vehicle to disarm")
drone.motors_disarmed_wait()
print("Disarmed!")
