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

# Check if mode is set
while True:
    # Wait for ACK command
    # Would be good to add mechanism to avoid endlessly blocking
    # if the autopilot sends a NACK or never receives the message
    ack_msg = drone.recv_match(type='COMMAND_ACK', blocking=True)
    ack_msg = ack_msg.to_dict()

    # Continue waiting if the acknowledged command is not `set_mode`
    if ack_msg['command'] != mavutil.mavlink.MAV_CMD_DO_SET_MODE:
        continue

    # Print the ACK result !
    print(mavutil.mavlink.enums['MAV_RESULT'][ack_msg['result']].description)
    break
