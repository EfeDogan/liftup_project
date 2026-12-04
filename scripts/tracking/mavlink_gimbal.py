import time

from pymavlink import mavutil


class SitlGimbal:
    def __init__(self, sitl_airborne=False):
        self.sitl_airborne = sitl_airborne
        self.link = None
        self.heartbeat = None
        self.heartbeat_at = 0.0
        self.landed_state = None
        self.landed_state_at = 0.0
        self.ack_deadline = None
        self.last_ack_result = None
        self.command_id = mavutil.mavlink.MAV_CMD_DO_GIMBAL_MANAGER_PITCHYAW

    def _connect(self):
        self.link = mavutil.mavlink_connection("udpin:127.0.0.1:14551")
        self.heartbeat = self.link.wait_heartbeat(timeout=5)
        if self.heartbeat is None:
            raise RuntimeError("SITL'den heartbeat gelmedi")
        self.heartbeat_at = time.monotonic()

        if self.sitl_airborne:
            # MAVProxy's default stream does not include the landed state.
            mavlink = mavutil.mavlink
            self.link.mav.command_long_send(
                self.heartbeat.get_srcSystem(), self.heartbeat.get_srcComponent(),
                mavlink.MAV_CMD_SET_MESSAGE_INTERVAL, 0,
                mavlink.MAVLINK_MSG_ID_EXTENDED_SYS_STATE, 250_000, 0, 0, 0, 0, 0,
            )
            deadline = time.monotonic() + 3.0
            while self.landed_state is None and time.monotonic() < deadline:
                self.poll_result()
                self.link.select(0.05)

    def check_control_state(self):
        if time.monotonic() - self.heartbeat_at > 2.5:
            raise RuntimeError("SITL heartbeat güncel değil")

        armed = bool(self.heartbeat.base_mode & mavutil.mavlink.MAV_MODE_FLAG_SAFETY_ARMED)
        if self.sitl_airborne:
            if self.landed_state is None or time.monotonic() - self.landed_state_at > 2.5:
                raise RuntimeError("SITL'den güncel uçuş durumu alınamadı")
            if (
                self.landed_state != mavutil.mavlink.MAV_LANDED_STATE_IN_AIR
                or not armed
                or mavutil.mode_string_v10(self.heartbeat) != "GUIDED"
            ):
                raise RuntimeError("Takip için drone Gazebo SITL'de havada ve GUIDED modunda olmalı")
        elif armed:
            raise RuntimeError("Bu alıştırma için SITL disarm durumda olmalı")

    def request_angles(self, yaw_deg, pitch_deg):
        if self.link is None:
            self._connect()
        if self.ack_deadline is not None:
            raise RuntimeError("Önceki gimbal komutunun ACK mesajı bekleniyor")
        self.check_control_state()

        self.last_ack_result = None
        unused_rate = float("nan")
        self.link.mav.command_long_send(
            self.heartbeat.get_srcSystem(), self.heartbeat.get_srcComponent(),
            self.command_id, 0,
            pitch_deg, yaw_deg,          # Pitch ve yaw, derece
            unused_rate, unused_rate,  # Açısal hız alanları
            0, 0, 0,                  # Gövdeye göre yaw, birincil gimbal
        )
        self.ack_deadline = time.monotonic() + 1.0

    def poll_result(self):
        if self.link is None:
            return None

        while message := self.link.recv_match(type=["HEARTBEAT", "EXTENDED_SYS_STATE", "COMMAND_ACK"]):
            if (message.get_srcSystem(), message.get_srcComponent()) != (
                self.heartbeat.get_srcSystem(), self.heartbeat.get_srcComponent()
            ):
                continue

            message_type = message.get_type()
            if message_type == "HEARTBEAT":
                self.heartbeat = message
                self.heartbeat_at = time.monotonic()
            elif message_type == "EXTENDED_SYS_STATE":
                self.landed_state = message.landed_state
                self.landed_state_at = time.monotonic()
            elif self.ack_deadline is not None and message.command == self.command_id:
                self.ack_deadline = None
                result = mavutil.mavlink.enums["MAV_RESULT"].get(message.result)
                self.last_ack_result = result.name if result else str(message.result)
                return message.result == mavutil.mavlink.MAV_RESULT_ACCEPTED

        if self.ack_deadline is not None and time.monotonic() >= self.ack_deadline:
            raise TimeoutError("Gimbal komutunun ACK mesajı gelmedi")
        return None

    def wait_result(self):
        while (result := self.poll_result()) is None:
            time.sleep(0.005)
        return result

    def close(self):
        if self.link is not None:
            self.link.close()


def send_yaw(yaw_deg, *, pitch_deg=0.0, sitl_airborne=False):
    gimbal = SitlGimbal(sitl_airborne)
    try:
        gimbal.request_angles(yaw_deg, pitch_deg)
        return gimbal.wait_result()
    except TimeoutError:
        return False
    finally:
        gimbal.close()

if __name__ == "__main__":
    print("Komut kabul edildi:", send_yaw(yaw_deg=0.0, pitch_deg=0.0, sitl_airborne=False))
