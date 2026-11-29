import time
import rclpy
from rclpy.node import Node
from std_msgs.msg import Float32, String
from std_srvs.srv import SetBool


class ObstacleAvoider(Node):

    def __init__(self):
        super().__init__('obstacle_avoider')

        self.declare_parameter('obstacle_distance_cm', 25.0)
        self.declare_parameter('clear_distance_cm', 35.0)
        self.declare_parameter('stop_pause_sec', 0.25)
        self.declare_parameter('backup_duration_sec', 0.45)
        self.declare_parameter('turn_duration_sec', 0.65)
        self.declare_parameter('max_turn_sec', 2.0)
        self.declare_parameter('turn_direction', 'right')
        self.declare_parameter('sensor_timeout_sec', 1.5)

        self.autonomous_enabled = False
        self.state = 'IDLE'
        self.state_entered_at = time.time()
        self.last_distance = None
        self.last_sensor_time = 0.0
        self.last_sent_cmd = None
        self.current_turn_dir = self._read_turn_direction()

        self.dist_sub = self.create_subscription(
            Float32,
            'ultrasonic_distance',
            self.distance_callback,
            10,
        )
        self.cmd_pub = self.create_publisher(String, 'robot_cmd', 10)
        self.state_pub = self.create_publisher(
            String, 'cooper/autonomous_state', 10
        )
        self.mode_srv = self.create_service(
            SetBool,
            'cooper/autonomous',
            self.autonomous_service_callback,
        )

        self.create_timer(0.1, self.control_loop)
        self._publish_state('IDLE')
        self.get_logger().info(
            'Nodo obstacle_avoider listo (modo autonomo DESACTIVADO). '
            'Activalo con: ros2 service call /cooper/autonomous '
            'std_srvs/srv/SetBool "{data: true}"'
        )

    def _read_turn_direction(self) -> str:
        turn_dir = str(self.get_parameter('turn_direction').value).strip().lower()
        return turn_dir if turn_dir in ('left', 'right') else 'right'

    def distance_callback(self, msg: Float32):
        self.last_distance = float(msg.data)
        self.last_sensor_time = time.time()

    def _publish_state(self, state_name: str):
        msg = String()
        msg.data = state_name
        self.state_pub.publish(msg)

    def _publish_cmd(self, cmd: str, force: bool = False):
        if not force and cmd == self.last_sent_cmd:
            return
        msg = String()
        msg.data = cmd
        self.cmd_pub.publish(msg)
        self.last_sent_cmd = cmd
        self.get_logger().info(f'[Autonomo | {self.state}] -> {cmd}')

    def _enter_state(self, new_state: str):
        self.state = new_state
        self.state_entered_at = time.time()
        self._publish_state(new_state)

    def autonomous_service_callback(self, request, response):
        if request.data:
            self.autonomous_enabled = True
            self.current_turn_dir = self._read_turn_direction()
            self.last_sent_cmd = None
            self._enter_state('FORWARD')
            response.success = True
            response.message = 'Modo autonomo ACTIVADO'
            self.get_logger().info(response.message)
        else:
            self.autonomous_enabled = False
            self._enter_state('IDLE')
            self._publish_cmd('stop', force=True)
            response.success = True
            response.message = 'Modo autonomo DESACTIVADO (STOP enviado)'
            self.get_logger().info(response.message)
        return response

    def control_loop(self):
        if not self.autonomous_enabled:
            return

        now = time.time()
        obstacle_dist = float(self.get_parameter('obstacle_distance_cm').value)
        clear_dist = float(self.get_parameter('clear_distance_cm').value)
        stop_pause = float(self.get_parameter('stop_pause_sec').value)
        backup_dur = float(self.get_parameter('backup_duration_sec').value)
        turn_dur = float(self.get_parameter('turn_duration_sec').value)
        max_turn = float(self.get_parameter('max_turn_sec').value)
        sensor_timeout = float(self.get_parameter('sensor_timeout_sec').value)

        if self.last_distance is None or (now - self.last_sensor_time) > sensor_timeout:
            self._publish_cmd('stop')
            return

        elapsed = now - self.state_entered_at
        obstacle_ahead = 0.0 < self.last_distance <= obstacle_dist
        path_clear = self.last_distance >= clear_dist

        if self.state == 'FORWARD':
            if obstacle_ahead:
                self._enter_state('STOPPING')
                self._publish_cmd('stop')
            else:
                self._publish_cmd('forward')

        elif self.state == 'STOPPING':
            if elapsed >= stop_pause:
                self._enter_state('BACKING_UP')
                self._publish_cmd('backward')
            else:
                self._publish_cmd('stop')

        elif self.state == 'BACKING_UP':
            if elapsed >= backup_dur:
                self._enter_state('TURNING')
                self._publish_cmd(self.current_turn_dir)
            else:
                self._publish_cmd('backward')

        elif self.state == 'TURNING':
            if elapsed >= turn_dur and path_clear:
                self._enter_state('FORWARD')
                self._publish_cmd('forward')
            elif elapsed >= max_turn:
                self.current_turn_dir = (
                    'left' if self.current_turn_dir == 'right' else 'right'
                )
                self.get_logger().warn(
                    f'Esquina detectada: alternando giro hacia {self.current_turn_dir}'
                )
                self._enter_state('STOPPING')
                self._publish_cmd('stop')
            else:
                self._publish_cmd(self.current_turn_dir)

    def destroy_node(self):
        if self.autonomous_enabled:
            self._publish_cmd('stop', force=True)
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = ObstacleAvoider()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
