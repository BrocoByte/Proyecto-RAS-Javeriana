import math
import os
import shutil
import struct
import subprocess
import wave

import rclpy
from rclpy.node import Node
from std_msgs.msg import String

MOTION_COMMANDS = {'forward', 'backward', 'left', 'right', 'stop'}
BEEP_WAV_PATH = '/tmp/cooper_reverse_beep.wav'


def generate_beep_wav(path: str, freq_hz: int = 1250, duration_sec: float = 0.28):
    sample_rate = 22050
    num_samples = int(sample_rate * duration_sec)
    fade_samples = max(1, int(sample_rate * 0.012))
    amplitude = 17000

    with wave.open(path, 'w') as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        frames = bytearray()
        for i in range(num_samples):
            env = 1.0
            if i < fade_samples:
                env = i / fade_samples
            elif i > num_samples - fade_samples:
                env = (num_samples - i) / fade_samples
            phase = 2.0 * math.pi * freq_hz * i / sample_rate
            sample = 0.85 * math.sin(phase) + 0.15 * math.sin(3.0 * phase)
            val = int(amplitude * env * sample)
            frames.extend(struct.pack('<h', val))
        wav_file.writeframes(bytes(frames))


class ReverseAlarm(Node):

    def __init__(self):
        super().__init__('reverse_alarm')

        self.declare_parameter('enabled', True)
        self.declare_parameter('beep_freq_hz', 1250)
        self.declare_parameter('beep_duration_sec', 0.28)
        self.declare_parameter('period_sec', 0.62)

        self.enabled = bool(self.get_parameter('enabled').value)
        self.beep_freq = int(self.get_parameter('beep_freq_hz').value)
        self.beep_dur = float(self.get_parameter('beep_duration_sec').value)
        self.period = float(self.get_parameter('period_sec').value)

        self.player_bin = shutil.which('pw-play') or shutil.which('aplay')
        self.reversing = False
        self._active_proc = None

        try:
            generate_beep_wav(BEEP_WAV_PATH, self.beep_freq, self.beep_dur)
        except OSError as exc:
            self.get_logger().warn(f'No se pudo generar tono WAV: {exc}')

        self.cmd_sub = self.create_subscription(
            String,
            'robot_cmd',
            self.command_callback,
            10,
        )
        self.create_timer(self.period, self.alarm_tick)
        self.get_logger().info(
            f'Nodo reverse_alarm listo (enabled={self.enabled}, {self.beep_freq} Hz)'
        )

    def _stop_sound(self):
        if self._active_proc is not None:
            if self._active_proc.poll() is None:
                try:
                    self._active_proc.terminate()
                except OSError:
                    pass
            self._active_proc = None

    def _play_once(self):
        if not self.enabled or not self.player_bin or not os.path.exists(BEEP_WAV_PATH):
            return
        if self._active_proc is not None and self._active_proc.poll() is None:
            return
        try:
            self._active_proc = subprocess.Popen(
                [self.player_bin, BEEP_WAV_PATH],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError as exc:
            self.get_logger().warn(f'Error reproduciendo pitido de reversa: {exc}')

    def command_callback(self, msg: String):
        cmd = msg.data.strip().lower()
        if cmd not in MOTION_COMMANDS:
            return

        if cmd == 'backward':
            was_reversing = self.reversing
            self.reversing = True
            if not was_reversing:
                self._play_once()
        else:
            if self.reversing:
                self.reversing = False
                self._stop_sound()

    def alarm_tick(self):
        if self.reversing and self.enabled:
            self._play_once()

    def destroy_node(self):
        self.reversing = False
        self._stop_sound()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = ReverseAlarm()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
