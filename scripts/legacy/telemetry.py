import sys, time
from pymavlink import mavutil

# Start a connection listening on a UDP port
drone = mavutil.mavlink_connection("127.0.0.1:14550")

# Wait a heartbeat before sending commands
drone.wait_heartbeat()
print("Connection is successful.")


"""Request all parameters"""

# drone.mav.param_request_list_send(
#     drone.target_system, drone.target_component
# )
# while True:
#     time.sleep(0.01)
#     try:
#         message = drone.recv_match(type='PARAM_VALUE', blocking=True).to_dict()
#         print('name: %s\tvalue: %d' % (message['param_id'],
#                                        message['param_value']))
#     except Exception as error:
#         print(error)
#         sys.exit(0)

"""Request specific parameters"""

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
        print(f"Global position int = {msg1}")
        altitude = msg1.relative_alt/1000
        longitude = msg1.lon/10000000
        latitude = msg1.lat/10000000
        print(f"Long - Lat  = {longitude} - {latitude}")
