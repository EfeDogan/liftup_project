import sys
from pymavlink import mavutil

# Start a connection listening on a UDP port
drone = mavutil.mavlink_connection("127.0.0.1:14550")

# Wait a heartbeat before sending commands
drone.wait_heartbeat()
print("Connection is successful.")

# Choose a mode
mode = 'GUIDED'

# Check if mode is available
if mode not in drone.mode_mapping():
    print('Unknown mode : {}'.format(mode))
    print('Try:', list(drone.mode_mapping().keys()))
    sys.exit(1)

# Get mode ID
mode_id = drone.mode_mapping()[mode]
# Set new mode
# drone.mav.command_long_send(
#    drone.target_system, drone.target_component,
#    mavutil.mavlink.MAV_CMD_DO_SET_MODE, 0,
#    0, mode_id, 0, 0, 0, 0, 0) or:
# drone.set_mode(mode_id) or:
drone.mav.set_mode_send(
    drone.target_system,
    mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED,
    mode_id)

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

# Takeoff
drone.mav.command_long_send(
    drone.target_system,
    drone.target_component,
    mavutil.mavlink.MAV_CMD_NAV_TAKEOFF,
    0,
    0, 0, 0, 0, 0, 0, 10
)

# check altitude
while True:
    msg = drone.recv_match()
    if not msg:
        continue
    if msg.get_type() == 'HEARTBEAT':
        # print("\n\n*****Got message: %s*****" % msg.get_type())
        # print("Message: %s" % msg)
        # print("\nAs dictionary: %s" % msg.to_dict())
        # # Armed = MAV_STATE_STANDBY (4), Disarmed = MAV_STATE_ACTIVE (3)
        # print("\nSystem status: %s" % msg.system_status)

        # Request altitude data
        msg1 = drone.recv_match(type="GLOBAL_POSITION_INT", blocking=True)
        #print(f"Global position int = {msg1}")
        altitude = msg1.relative_alt/1000
        print(f"Altitude = {altitude}")