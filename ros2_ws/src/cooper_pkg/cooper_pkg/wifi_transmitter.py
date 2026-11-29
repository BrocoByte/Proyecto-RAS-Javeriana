import socket
import rclpy
from std_msgs.msg import String

esp32 = None
node = None


def connect_to_esp32(esp32_ip: str, esp32_port: int):
    global esp32
    esp32 = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    esp32.connect((esp32_ip, esp32_port))
    node.get_logger().info(f'Conectado a ESP32 en {esp32_ip}:{esp32_port}')


def message_callback(msg: String):
    global esp32, node
    cmd = msg.data.strip()
    node.get_logger().info(f'Enviando comando a ESP32: {cmd}')
    esp32.send((cmd + '\n').encode('utf-8'))


def main(args=None):
    global esp32, node
    rclpy.init(args=args)
    node = rclpy.create_node('wifi_transmitter')

    node.declare_parameter('esp32_ip', '192.168.0.20')
    node.declare_parameter('esp32_port', 8080)
    esp32_ip = node.get_parameter('esp32_ip').value
    esp32_port = node.get_parameter('esp32_port').value

    sub = node.create_subscription(String, 'robot_cmd', message_callback, 10)
    connect_to_esp32(esp32_ip, esp32_port)

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if esp32 is not None:
            try:
                esp32.send(b'stop\n')
                esp32.close()
            except OSError:
                pass
        _ = sub
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
