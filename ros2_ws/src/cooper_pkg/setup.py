import os
from glob import glob
from setuptools import find_packages, setup

package_name = 'cooper_pkg'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'),
            glob(os.path.join('launch', '*launch.[pxy][yma]*'))),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='BrocoByte',
    maintainer_email='sebasbolano08@gmail.com',
    description='Control ROS 2 de Cooper (ESP32 Wi-Fi TCP + HC-SR04)',
    license='MIT',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'teleop_keyboard = cooper_pkg.teleop_keyboard:main',
        ],
    },
)
