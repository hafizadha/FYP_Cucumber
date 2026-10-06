from setuptools import find_packages, setup

package_name = 'agrobot_scene'

setup(
    name=package_name,
    version='0.0.1',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='hafizadha',
    maintainer_email='hafizadhaazahari@gmail.com',
    description='Planning scene setup: table and grading bins',
    license='MIT',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'scene_setup     = agrobot_scene.scene_setup:main',
            'pick_place      = agrobot_scene.pick_place:main',
            'reset           = agrobot_scene.reset:main',
            'arm_home        = agrobot_scene.arm_home:main',
            'robot_hw        = agrobot_scene.robot_hw:main',
        ],
    },
)
