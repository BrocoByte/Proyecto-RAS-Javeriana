import rclpy
from rclpy.node import Node
from std_srvs.srv import Trigger


class StopClient(Node):

    def __init__(self):
        super().__init__('stop_client')
        self.client = self.create_client(Trigger, 'robot/stop')

    def send_request(self):
        request = Trigger.Request()
        return self.client.call_async(request)


def main(args=None):
    rclpy.init(args=args)
    node = StopClient()
    while not node.client.wait_for_service(timeout_sec=1.0):
        node.get_logger().info('Esperando servicio robot/stop...')

    future = node.send_request()
    rclpy.spin_until_future_complete(node, future)
    result = future.result()
    node.get_logger().info(
        f'Respuesta (success={result.success}): {result.message}'
    )

    node.destroy_node()
    rclpy.try_shutdown()


if __name__ == '__main__':
    main()
