import select
import sys
import termios
import time
import tty

import rclpy
from rclpy.node import Node
from std_msgs.msg import String

KEY_MAP = {
    'w': 'forward',
    's': 'backward',
    'a': 'left',
    'd': 'right',
}

HELP_TEXT = (
    "\r\n=== Control Manual WASD de Cooper (/robot_cmd) ===\r\n"
    "  W / S / A / D  -> moverse sin Enter (frena al soltar)\r\n"
    "  Espacio o X    -> STOP inmediato\r\n"
    "  + / -          -> subir / bajar velocidad base (PWM)\r\n"
    "  Q o Ctrl+C     -> detener y salir\r\n"
    "==================================================\r\n"
)


class TeleopKeyboard(Node):

    def __init__(self):
        super().__init__('teleop_keyboard')

        self.declare_parameter('initial_hold_sec', 0.52)
        self.declare_parameter('repeat_hold_sec', 0.06)
        self.declare_parameter('initial_speed', 180)

        self.initial_hold = float(self.get_parameter('initial_hold_sec').value)
        self.repeat_hold = float(self.get_parameter('repeat_hold_sec').value)
        self.speed = int(self.get_parameter('initial_speed').value)

        self.pub = self.create_publisher(String, 'robot_cmd', 10)
        self.active_cmd = 'stop'

    def publish_command(self, command: str, force: bool = False):
        if not force and command == self.active_cmd:
            return
        msg = String()
        msg.data = command
        self.pub.publish(msg)
        if command in ('forward', 'backward', 'left', 'right', 'stop'):
            self.active_cmd = command
        sys.stdout.write(f'\r[Cooper] comando: {command:<12}\r\n')
        sys.stdout.flush()


def main(args=None):
    if not sys.stdin.isatty():
        print('Error: teleop_keyboard debe ejecutarse en una terminal interactiva.')
        return

    rclpy.init(args=args)
    node = TeleopKeyboard()
    fd = sys.stdin.fileno()
    old_settings = termios.tcgetattr(fd)

    last_key = None
    last_key_time = 0.0
    repeat_count = 0

    try:
        tty.setraw(fd)
        sys.stdout.write(HELP_TEXT)
        sys.stdout.flush()

        while rclpy.ok():
            ready, _, _ = select.select([sys.stdin], [], [], 0.01)
            now = time.monotonic()

            if ready:
                key = sys.stdin.read(1).lower()
                if key in ('q', '\x03'):
                    break

                if key in KEY_MAP:
                    if key == last_key:
                        repeat_count += 1
                    else:
                        last_key = key
                        repeat_count = 1
                    last_key_time = now
                    node.publish_command(KEY_MAP[key])
                elif key in (' ', 'x'):
                    last_key = None
                    last_key_time = 0.0
                    repeat_count = 0
                    node.publish_command('stop', force=True)
                elif key in ('+', '='):
                    node.speed = min(255, node.speed + 15)
                    node.publish_command(f'speed:{node.speed}', force=True)
                elif key == '-':
                    node.speed = max(90, node.speed - 15)
                    node.publish_command(f'speed:{node.speed}', force=True)
            else:
                if node.active_cmd != 'stop' and last_key_time > 0.0:
                    timeout = (
                        node.repeat_hold if repeat_count >= 2 else node.initial_hold
                    )
                    if (now - last_key_time) >= timeout:
                        last_key = None
                        last_key_time = 0.0
                        repeat_count = 0
                        node.publish_command('stop')
    except KeyboardInterrupt:
        pass
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
        node.publish_command('stop', force=True)
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
