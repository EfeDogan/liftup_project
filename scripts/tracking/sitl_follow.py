"""Gazebo SITL'deki sabit takip noktası denemesi."""

import math
from pathlib import Path

from pymavlink import mavutil


SITL_BINARY = b"/opt/ardupilot/build/sitl/bin/arducopter"
POSITION_ONLY_MASK = 0x0DF8
POSITION_AND_YAW_MASK = POSITION_ONLY_MASK & ~mavutil.mavlink.POSITION_TARGET_TYPEMASK_YAW_IGNORE
CAR_CENTER_HEIGHT_M = 0.75
APPROACH_SPEED_M_S = 2.0


def follow_point(car_x, car_y, car_yaw, dist):
    """Arabanın dist metre arkasındaki noktanın dünya koordinatları."""
    target_x = car_x - dist * math.cos(car_yaw)
    target_y = car_y - dist * math.sin(car_yaw)
    return target_x, target_y


def gazebo_heading(orientation):
    return math.atan2(
        2.0 * (orientation.w * orientation.z + orientation.x * orientation.y),
        1.0 - 2.0 * (orientation.y ** 2 + orientation.z ** 2),
    )


def gazebo_camera_angles(drone, car, drone_heading):
    """Gazebo'daki kırmızı arabanın merkezine bakan yaw ve pitch."""
    east = car.x - drone.x
    north = car.y - drone.y
    horizontal_m = math.hypot(east, north)
    bearing = math.atan2(north, east)
    yaw_deg = math.degrees(math.remainder(drone_heading - bearing, math.tau))
    pitch_deg = math.degrees(math.atan2(car.z + CAR_CENTER_HEIGHT_M - drone.z, horizontal_m))
    return yaw_deg, pitch_deg


def _gazebo_sitl_is_running():
    for command_line in Path("/proc").glob("[0-9]*/cmdline"):
        try:
            command = command_line.read_bytes()
        except OSError:
            continue
        if command.startswith(SITL_BINARY + b"\x00") and b"\x00--model\x00JSON\x00" in command:
            return True
    return False


def move_to_gazebo_point(gimbal, drone_xy, target_xy, drone_heading):
    """Gazebo SITL'e irtifayı ve gövde yönünü koruyan bir konum hedefi gönderir."""
    if not _gazebo_sitl_is_running():
        raise RuntimeError("Yerel Gazebo ArduCopter SITL işlemi bulunamadı.")
    gimbal.check_control_state()

    # Gazebo X is east and Y is north in tracking_world.
    north = target_xy[1] - drone_xy[1]
    east = target_xy[0] - drone_xy[0]
    yaw_ned = math.remainder(math.pi / 2.0 - drone_heading, math.tau)
    if not all(math.isfinite(value) for value in (north, east, yaw_ned)):
        raise RuntimeError("Gazebo takip noktası geçerli bir konum değil.")

    link = gimbal.link
    link.mav.set_position_target_local_ned_send(
        0, gimbal.heartbeat.get_srcSystem(), gimbal.heartbeat.get_srcComponent(),
        mavutil.mavlink.MAV_FRAME_LOCAL_OFFSET_NED,
        POSITION_AND_YAW_MASK,
        north, east, 0.0,
        0.0, 0.0, 0.0,
        0.0, 0.0, 0.0,
        yaw_ned, 0.0,
    )
    link.mav.command_long_send(
        gimbal.heartbeat.get_srcSystem(), gimbal.heartbeat.get_srcComponent(),
        mavutil.mavlink.MAV_CMD_DO_CHANGE_SPEED, 0,
        mavutil.mavlink.SPEED_TYPE_GROUNDSPEED, APPROACH_SPEED_M_S, -1,
        0.0, 0.0, 0.0, 0.0,
    )
