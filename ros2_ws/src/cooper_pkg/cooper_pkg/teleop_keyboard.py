import os
import select
import sys
import termios
import time
import tty

os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'

import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from std_srvs.srv import SetBool

MIN_SPEED = 80
MAX_SPEED = 255
SPEED_STEP = 15

KEY_MAP = {
    'w': 'forward',
    's': 'backward',
    'a': 'left',
    'd': 'right',
}

HELP_TEXT = (
    "\n=== Control de Cooper (/robot_cmd + /cooper/autonomous) ===\n"
    "  W / S / A / D (o Flechas) -> moverse (frena al soltar)\n"
    "  M / Tab (o clic en AUTO)  -> activar / desactivar modo autonomo\n"
    "  Espacio o X               -> STOP inmediato\n"
    "  + / -                     -> subir / bajar velocidad PWM\n"
    "  Q, Esc o Ctrl+C           -> detener y salir\n"
    "===========================================================\n"
)


class TeleopKeyboard(Node):

    def __init__(self):
        super().__init__('teleop_keyboard')

        self.declare_parameter('initial_speed', 165)
        self.speed = max(
            MIN_SPEED, min(MAX_SPEED, int(self.get_parameter('initial_speed').value))
        )

        self.cmd_pub = self.create_publisher(String, 'robot_cmd', 10)
        self.auto_client = self.create_client(SetBool, 'cooper/autonomous')
        self.auto_state_sub = self.create_subscription(
            String,
            'cooper/autonomous_state',
            self._auto_state_callback,
            10,
        )

        self.active_cmd = 'stop'
        self.autonomous_enabled = False
        self.autonomous_state = 'IDLE'
        self._pending_auto_future = None
        self._pending_auto_target = None

    def _auto_state_callback(self, msg: String):
        state = msg.data.strip().upper()
        if state:
            self.autonomous_state = state
            self.autonomous_enabled = (state != 'IDLE')

    def publish_command(self, command: str, force: bool = False):
        if not rclpy.ok():
            return
        if not force and command == self.active_cmd:
            return
        msg = String()
        msg.data = command
        self.cmd_pub.publish(msg)
        if command in ('forward', 'backward', 'left', 'right', 'stop'):
            self.active_cmd = command
        print(f'[Cooper] comando: {command}', flush=True)

    def change_speed(self, delta: int):
        new_speed = max(MIN_SPEED, min(MAX_SPEED, self.speed + delta))
        if new_speed != self.speed:
            self.speed = new_speed
            self.publish_command(f'speed:{self.speed}', force=True)

    def set_autonomous(self, enable: bool):
        if not rclpy.ok():
            return
        if not self.auto_client.service_is_ready():
            print(
                '[Cooper] servicio /cooper/autonomous no disponible '
                '(ejecuta cooper.launch.py)',
                flush=True,
            )
            self.autonomous_enabled = False
            self.autonomous_state = 'IDLE'
            return

        req = SetBool.Request()
        req.data = bool(enable)
        self.autonomous_enabled = bool(enable)
        self.autonomous_state = 'FORWARD' if enable else 'IDLE'
        self._pending_auto_future = self.auto_client.call_async(req)
        self._pending_auto_target = bool(enable)
        estado = 'ACTIVADO' if enable else 'DESACTIVADO'
        print(f'[Cooper] modo autonomo: {estado}', flush=True)

    def poll_ros(self) -> bool:
        if not rclpy.ok():
            return False
        rclpy.spin_once(self, timeout_sec=0.0)
        if self._pending_auto_future is not None and self._pending_auto_future.done():
            was_disable = (self._pending_auto_target is False)
            self._pending_auto_future = None
            self._pending_auto_target = None
            return was_disable
        return False


def _draw_window(pygame, screen, font, small_font, node: TeleopKeyboard, auto_rect):
    screen.fill((20, 24, 33))

    # Boton superior de modo autonomo (M / Tab / clic)
    if node.autonomous_enabled:
        auto_color = (245, 158, 11)
        auto_text_color = (18, 18, 18)
        auto_label = f'AUTO: {node.autonomous_state} (M)'
    else:
        auto_color = (45, 53, 72)
        auto_text_color = (226, 232, 240)
        auto_label = 'MODO AUTO: OFF (M)'

    pygame.draw.rect(screen, auto_color, auto_rect, border_radius=8)
    pygame.draw.rect(screen, (110, 125, 155), auto_rect, 2, border_radius=8)
    txt = font.render(auto_label, True, auto_text_color)
    screen.blit(txt, txt.get_rect(center=auto_rect.center))

    # Botones visuales W / A / S / D
    buttons = [
        ('W', 'forward', pygame.Rect(140, 74, 80, 62)),
        ('A', 'left', pygame.Rect(48, 148, 80, 62)),
        ('S', 'backward', pygame.Rect(140, 148, 80, 62)),
        ('D', 'right', pygame.Rect(232, 148, 80, 62)),
    ]
    for letter, cmd_name, rect in buttons:
        active = (not node.autonomous_enabled) and (node.active_cmd == cmd_name)
        bg = (34, 197, 94) if active else (45, 53, 72)
        fg = (12, 20, 16) if active else (226, 232, 240)
        pygame.draw.rect(screen, bg, rect, border_radius=8)
        pygame.draw.rect(screen, (90, 104, 132), rect, 2, border_radius=8)
        label = font.render(letter, True, fg)
        screen.blit(label, label.get_rect(center=rect.center))

    # Barra de velocidad PWM (80 - 255)
    bar_bg = pygame.Rect(48, 230, 264, 24)
    pygame.draw.rect(screen, (45, 53, 72), bar_bg, border_radius=6)
    ratio = (node.speed - MIN_SPEED) / float(MAX_SPEED - MIN_SPEED)
    bar_fill = pygame.Rect(50, 232, max(6, int(260 * ratio)), 20)
    pygame.draw.rect(screen, (56, 189, 248), bar_fill, border_radius=5)

    info = small_font.render(
        f'PWM: {node.speed}  (+ / -)   |   Espacio: STOP', True, (203, 213, 225)
    )
    screen.blit(info, info.get_rect(center=(180, 272)))

    mode_str = f'AUTO: {node.autonomous_state}' if node.autonomous_enabled else node.active_cmd.upper()
    pygame.display.set_caption(f'Cooper | {mode_str} | PWM: {node.speed}')
    pygame.display.flip()


def run_pygame_teleop(node: TeleopKeyboard) -> bool:
    if not (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')):
        return False

    try:
        import pygame
    except ImportError:
        return False

    pygame.init()
    screen = pygame.display.set_mode((360, 294))
    font = pygame.font.SysFont('sans', 20, bold=True)
    small_font = pygame.font.SysFont('sans', 14)
    clock = pygame.time.Clock()
    auto_rect = pygame.Rect(48, 18, 264, 40)

    direction_keys = {
        pygame.K_w: 'forward',
        pygame.K_UP: 'forward',
        pygame.K_s: 'backward',
        pygame.K_DOWN: 'backward',
        pygame.K_a: 'left',
        pygame.K_LEFT: 'left',
        pygame.K_d: 'right',
        pygame.K_RIGHT: 'right',
    }

    print(HELP_TEXT, flush=True)
    pressed_keys = []
    running = True

    try:
        while running and rclpy.ok():
            force_stop = False
            manual_override = False

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False

                elif event.type == pygame.WINDOWFOCUSLOST:
                    if not node.autonomous_enabled:
                        pressed_keys.clear()
                        force_stop = True

                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if auto_rect.collidepoint(event.pos):
                        pressed_keys.clear()
                        node.active_cmd = 'stop'
                        node.set_autonomous(not node.autonomous_enabled)

                elif event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_q, pygame.K_ESCAPE):
                        running = False
                    elif event.key in (pygame.K_m, pygame.K_TAB):
                        pressed_keys.clear()
                        node.active_cmd = 'stop'
                        node.set_autonomous(not node.autonomous_enabled)
                    elif event.key in (pygame.K_SPACE, pygame.K_x):
                        pressed_keys.clear()
                        if node.autonomous_enabled:
                            node.set_autonomous(False)
                        force_stop = True
                    elif event.key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS) or event.unicode in ('+', '='):
                        node.change_speed(+SPEED_STEP)
                    elif event.key in (pygame.K_MINUS, pygame.K_KP_MINUS) or event.unicode == '-':
                        node.change_speed(-SPEED_STEP)
                    elif event.key in direction_keys:
                        if event.key in pressed_keys:
                            pressed_keys.remove(event.key)
                        pressed_keys.append(event.key)
                        if node.autonomous_enabled:
                            manual_override = True

                elif event.type == pygame.KEYUP:
                    if event.key in pressed_keys:
                        pressed_keys.remove(event.key)

            if not running:
                break

            if manual_override:
                node.set_autonomous(False)
            elif force_stop:
                node.publish_command('stop', force=True)
            elif not node.autonomous_enabled:
                desired = direction_keys[pressed_keys[-1]] if pressed_keys else 'stop'
                node.publish_command(desired)

            if node.poll_ros() and not node.autonomous_enabled:
                desired = direction_keys[pressed_keys[-1]] if pressed_keys else 'stop'
                node.publish_command(desired, force=True)

            _draw_window(pygame, screen, font, small_font, node, auto_rect)
            clock.tick(120)
    except KeyboardInterrupt:
        pass
    finally:
        if node.autonomous_enabled:
            node.set_autonomous(False)
            for _ in range(10):
                node.poll_ros()
                if node._pending_auto_future is None:
                    break
                time.sleep(0.01)
        node.publish_command('stop', force=True)
        pygame.quit()

    return True


def run_terminal_teleop(node: TeleopKeyboard):
    if not sys.stdin.isatty():
        print('Error: teleop_keyboard debe ejecutarse en una terminal interactiva.')
        return

    fd = sys.stdin.fileno()
    old_settings = termios.tcgetattr(fd)
    last_key_time = 0.0

    try:
        tty.setraw(fd)
        sys.stdout.write(HELP_TEXT.replace('\n', '\r\n'))
        sys.stdout.write('Modo terminal (instala pygame para ventana en tiempo real).\r\n')
        sys.stdout.flush()

        while rclpy.ok():
            node.poll_ros()
            ready, _, _ = select.select([sys.stdin], [], [], 0.02)
            now = time.monotonic()

            if ready:
                key = sys.stdin.read(1).lower()
                if key in ('q', '\x03'):
                    break
                elif key in ('m', '\t'):
                    node.active_cmd = 'stop'
                    node.set_autonomous(not node.autonomous_enabled)
                elif key in KEY_MAP:
                    if node.autonomous_enabled:
                        node.set_autonomous(False)
                    last_key_time = now
                    node.publish_command(KEY_MAP[key])
                elif key in (' ', 'x'):
                    if node.autonomous_enabled:
                        node.set_autonomous(False)
                    node.publish_command('stop', force=True)
                elif key in ('+', '='):
                    node.change_speed(+SPEED_STEP)
                elif key == '-':
                    node.change_speed(-SPEED_STEP)
            elif not node.autonomous_enabled and node.active_cmd != 'stop':
                if (now - last_key_time) >= 0.55:
                    node.publish_command('stop')
    except KeyboardInterrupt:
        pass
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
        if node.autonomous_enabled:
            node.set_autonomous(False)
            time.sleep(0.05)
        node.publish_command('stop', force=True)


def main(args=None):
    rclpy.init(args=args)
    node = TeleopKeyboard()
    try:
        if not run_pygame_teleop(node):
            run_terminal_teleop(node)
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
