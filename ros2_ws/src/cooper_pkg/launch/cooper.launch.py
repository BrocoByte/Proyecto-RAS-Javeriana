from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    esp32_ip = LaunchConfiguration('esp32_ip')
    esp32_port = LaunchConfiguration('esp32_port')
    adaptive_speed = LaunchConfiguration('adaptive_speed')
    slowdown_start_cm = LaunchConfiguration('slowdown_start_cm')
    turn_speed = LaunchConfiguration('turn_speed')
    obstacle_distance_cm = LaunchConfiguration('obstacle_distance_cm')
    clear_distance_cm = LaunchConfiguration('clear_distance_cm')
    turn_direction = LaunchConfiguration('turn_direction')
    reverse_alarm = LaunchConfiguration('reverse_alarm')

    return LaunchDescription([
        DeclareLaunchArgument(
            'esp32_ip',
            default_value='192.168.0.22',
            description='Direccion IP de la ESP32 en la red Wi-Fi',
        ),
        DeclareLaunchArgument(
            'esp32_port',
            default_value='8080',
            description='Puerto TCP del servidor WiFiServer en la ESP32',
        ),
        DeclareLaunchArgument(
            'adaptive_speed',
            default_value='true',
            description='Activar desaceleracion progresiva al acercarse a un obstaculo',
        ),
        DeclareLaunchArgument(
            'slowdown_start_cm',
            default_value='60.0',
            description='Distancia (cm) desde donde empieza a reducir velocidad al avanzar',
        ),
        DeclareLaunchArgument(
            'turn_speed',
            default_value='240',
            description='Velocidad PWM usada al girar izquierda/derecha (80-255)',
        ),
        DeclareLaunchArgument(
            'obstacle_distance_cm',
            default_value='25.0',
            description='Distancia en cm para iniciar maniobra de evasion autonoma',
        ),
        DeclareLaunchArgument(
            'clear_distance_cm',
            default_value='35.0',
            description='Distancia minima en cm para considerar camino despejado tras girar',
        ),
        DeclareLaunchArgument(
            'turn_direction',
            default_value='right',
            description='Direccion de giro en modo autonomo (left o right)',
        ),
        DeclareLaunchArgument(
            'reverse_alarm',
            default_value='true',
            description='Activar pitido clasico de reversa (pip, pip, pip)',
        ),
        Node(
            package='cooper_pkg',
            executable='wifi_bridge',
            name='cooper_wifi_bridge',
            output='screen',
            parameters=[{
                'esp32_ip': esp32_ip,
                'esp32_port': ParameterValue(esp32_port, value_type=int),
                'adaptive_speed': ParameterValue(adaptive_speed, value_type=bool),
                'slowdown_start_cm': ParameterValue(
                    slowdown_start_cm, value_type=float
                ),
                'turn_speed': ParameterValue(turn_speed, value_type=int),
            }],
        ),
        Node(
            package='cooper_pkg',
            executable='obstacle_avoider',
            name='cooper_obstacle_avoider',
            output='screen',
            parameters=[{
                'obstacle_distance_cm': ParameterValue(
                    obstacle_distance_cm, value_type=float
                ),
                'clear_distance_cm': ParameterValue(
                    clear_distance_cm, value_type=float
                ),
                'turn_direction': turn_direction,
            }],
        ),
        Node(
            package='cooper_pkg',
            executable='reverse_alarm',
            name='cooper_reverse_alarm',
            output='screen',
            parameters=[{
                'enabled': ParameterValue(reverse_alarm, value_type=bool),
            }],
        ),
    ])
