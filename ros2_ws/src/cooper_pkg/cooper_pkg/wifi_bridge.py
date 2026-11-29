import socket
import time
import rclpy
from rclpy.node import Node
from std_msgs.msg import Float32, String
from std_srvs.srv import Trigger

VALID_COMMANDS = {'forward', 'backward', 'left', 'right', 'stop'}


class WifiBridge(Node):

    def __init__(self):
        super().__init__('wifi_bridge')

        self.declare_parameter('esp32_ip', '192.168.0.22')
        self.declare_parameter('esp32_port', 8080)
        self.declare_parameter('reconnect_interval_sec', 2.0)

        self.declare_parameter('adaptive_speed', True)
        self.declare_parameter('max_speed', 180)
        self.declare_parameter('min_speed', 100)
        self.declare_parameter('turn_speed', 240)
        self.declare_parameter('slowdown_start_cm', 60.0)
        self.declare_parameter('stop_distance_cm', 20.0)

        self.esp32_ip = self.get_parameter('esp32_ip').value
        self.esp32_port = int(self.get_parameter('esp32_port').value)
        self.reconnect_interval = float(
            self.get_parameter('reconnect_interval_sec').value
        )

        self.esp32 = None
        self.connected = False
        self._last_reconnect_attempt = 0.0
        self._rx_buffer = ''
        self._last_obstacle_flag = False

        self._current_motion = 'stop'
        self._base_speed = int(self.get_parameter('max_speed').value)
        self._last_applied_speed = None

        self.cmd_sub = self.create_subscription(
            String,
            'robot_cmd',
            self.command_callback,
            10,
        )
        self.dist_pub = self.create_publisher(
            Float32,
            'ultrasonic_distance',
            10,
        )
        self.status_pub = self.create_publisher(
            String,
            'robot_status',
            10,
        )
        self.stop_srv = self.create_service(
            Trigger,
            'robot/stop',
            self.stop_service,
        )

        self.try_connect()
        self.create_timer(0.02, self.timer_callback)

    def try_connect(self):
        now = time.monotonic()
        if now - self._last_reconnect_attempt < self.reconnect_interval:
            return
        self._last_reconnect_attempt = now

        self._close_socket()
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(1.5)
        try:
            sock.connect((self.esp32_ip, self.esp32_port))
            sock.settimeout(0.01)
            self.esp32 = sock
            self.connected = True
            self._rx_buffer = ''
            self._last_applied_speed = None
            self.get_logger().info(
                f'Conectado a Cooper (ESP32) en {self.esp32_ip}:{self.esp32_port}'
            )
        except OSError as exc:
            sock.close()
            self.get_logger().warn(
                f'Esperando ESP32 en {self.esp32_ip}:{self.esp32_port} ({exc})'
            )

    def _close_socket(self):
        if self.esp32 is not None:
            try:
                self.esp32.close()
            except OSError:
                pass
            self.esp32 = None
        self.connected = False

    def _is_valid_command(self, command: str) -> bool:
        if command in VALID_COMMANDS:
            return True
        if command.startswith('speed:') or command.startswith('threshold:'):
            value_str = command.split(':', 1)[1]
            return value_str.isdigit()
        return False

    def send_raw(self, payload: str) -> bool:
        if not self.connected or self.esp32 is None:
            self.try_connect()
        if not self.connected or self.esp32 is None:
            return False
        try:
            self.esp32.send(payload.encode('utf-8'))
            return True
        except OSError as exc:
            self.get_logger().error(f'Conexion perdida al enviar datos: {exc}')
            self._close_socket()
            return False

    def send_command(self, command: str) -> bool:
        return self.send_raw(command + '\n')

    def _clamp_speed(self, speed_value: int) -> int:
        return max(80, min(255, int(speed_value)))

    def _apply_speed(self, target_speed: int):
        target_speed = self._clamp_speed(target_speed)
        if target_speed == self._last_applied_speed:
            return
        if self.send_command(f'speed:{target_speed}'):
            self._last_applied_speed = target_speed
            self.get_logger().info(f'Velocidad PWM ajustada -> {target_speed}')

    def _update_adaptive_speed(self, dist_cm: float):
        if not bool(self.get_parameter('adaptive_speed').value):
            return
        if self._current_motion != 'forward':
            return

        min_speed = int(self.get_parameter('min_speed').value)
        max_speed = max(min_speed, self._base_speed)
        slow_start = float(self.get_parameter('slowdown_start_cm').value)
        stop_dist = float(self.get_parameter('stop_distance_cm').value)

        if slow_start <= stop_dist or dist_cm >= slow_start:
            target = max_speed
        elif dist_cm <= stop_dist:
            target = min_speed
        else:
            ratio = (dist_cm - stop_dist) / (slow_start - stop_dist)
            raw = min_speed + ratio * (max_speed - min_speed)
            target = int(round(raw / 10.0) * 10)
            target = max(min_speed, min(max_speed, target))

        self._apply_speed(target)

    def command_callback(self, message: String):
        command = message.data.strip().lower()
        if not command:
            return
        if not self._is_valid_command(command):
            self.get_logger().warn(f'Comando invalido ignorado: "{command}"')
            return

        payload = command + '\n'
        pending_speed = None

        if command.startswith('speed:'):
            new_speed = self._clamp_speed(int(command.split(':', 1)[1]))
            self._base_speed = new_speed
            self._last_applied_speed = new_speed
        elif command in VALID_COMMANDS:
            self._current_motion = command
            if command in ('left', 'right'):
                turn_speed = int(self.get_parameter('turn_speed').value)
                desired_speed = self._clamp_speed(max(self._base_speed, turn_speed))
            elif command in ('forward', 'backward'):
                desired_speed = self._clamp_speed(self._base_speed)
            else:
                desired_speed = None

            if desired_speed is not None and desired_speed != self._last_applied_speed:
                payload = f'speed:{desired_speed}\n{command}\n'
                pending_speed = desired_speed

        if self.send_raw(payload):
            if pending_speed is not None:
                self._last_applied_speed = pending_speed
                self.get_logger().info(f'Velocidad PWM ajustada -> {pending_speed}')
            self.get_logger().info(f'Comando enviado: {command}')
        else:
            self.get_logger().warn(f'No conectado; no se pudo enviar "{command}"')

    def stop_service(self, request, response):
        _ = request
        self._current_motion = 'stop'
        if self.send_command('stop'):
            response.success = True
            response.message = 'Comando enviado: STOP'
        else:
            response.success = False
            response.message = 'ESP32 desconectada; no se pudo enviar STOP'
        return response

    def _process_telemetry_line(self, line: str):
        status_msg = String()
        status_msg.data = line
        self.status_pub.publish(status_msg)

        dist_val = None
        obs_flag = None
        if line.startswith('DIST:'):
            for part in line.split(','):
                if ':' not in part:
                    continue
                key, val = part.split(':', 1)
                if key == 'DIST':
                    try:
                        dist_val = float(val)
                    except ValueError:
                        pass
                elif key == 'OBS':
                    obs_flag = (val.strip() == '1')
        else:
            try:
                dist_val = float(line)
            except ValueError:
                pass

        if dist_val is not None:
            dist_msg = Float32()
            dist_msg.data = dist_val
            self.dist_pub.publish(dist_msg)
            self._update_adaptive_speed(dist_val)

        if obs_flag is not None and obs_flag != self._last_obstacle_flag:
            self._last_obstacle_flag = obs_flag
            if obs_flag:
                self.get_logger().warn(
                    f'OBSTACULO DETECTADO ({dist_val} cm) — avance bloqueado'
                )
            else:
                self.get_logger().info('Camino despejado nuevamente')

    def timer_callback(self):
        if not self.connected or self.esp32 is None:
            self.try_connect()
            return

        try:
            chunk = self.esp32.recv(1024)
        except socket.timeout:
            return
        except OSError as exc:
            self.get_logger().warn(f'Conexion TCP interrumpida: {exc}')
            self._close_socket()
            return

        if not chunk:
            self.get_logger().warn('ESP32 cerro la conexion TCP; reintentando...')
            self._close_socket()
            return

        self._rx_buffer += chunk.decode('utf-8', errors='ignore')
        while '\n' in self._rx_buffer:
            line, self._rx_buffer = self._rx_buffer.split('\n', 1)
            line = line.strip()
            if line:
                self._process_telemetry_line(line)

    def destroy_node(self):
        if self.connected and self.esp32 is not None:
            try:
                self.esp32.send(b'stop\n')
            except OSError:
                pass
        self._close_socket()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = WifiBridge()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
