import socket
import rclpy
from std_msgs.msg import String

esp32 = None
pub = None
node = None


def connect_to_esp32(esp32_ip: str, esp32_port: int):
    global esp32
    esp32 = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    esp32.connect((esp32_ip, esp32_port))
    esp32.settimeout(0.1)
    node.get_logger().info(f'Conectado a ESP32 en {esp32_ip}:{esp32_port}')


def timer_callback():
    global pub, esp32, node
    try:
        raw = esp32.recv(1024).decode('utf-8', errors='ignore').strip()
    except socket.timeout:
        return
    except OSError as exc:
        node.get_logger().warn(f'Error leyendo socket: {exc}')
        return

    if raw:
        latest_line = raw.splitlines()[-1].strip()
        if latest_line:
            msg = String()
            msg.data = latest_line
            pub.publish(msg)


def main(args=None):
    global pub, esp32, node
    rclpy.init(args=args)
    node = rclpy.create_node('wifi_receiver')

    node.declare_parameter('esp32_ip', '192.168.0.20')
    node.declare_parameter('esp32_port', 8080)
    esp32_ip = node.get_parameter('esp32_ip').value
    esp32_port = node.get_parameter('esp32_port').value

    pub = node.create_publisher(String, 'ultrasonic_distance', 10)
    connect_to_esp32(esp32_ip, esp32_port)

    node.create_timer(0.2, timer_callback)

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if esp32 is not None:
            try:
                esp32.close()
            except OSError:
                pass
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
