from glob import glob
import os

from setuptools import find_packages, setup

package_name = "cucumber_control"

setup(
    name=package_name,
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
        (os.path.join("share", package_name, "launch"), glob("launch/*.launch.py")),
        (os.path.join("share", package_name, "config"), glob("config/*.yaml")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="hafizadha",
    maintainer_email="hafizadhaazahari@gmail.com",
    description="Grasp + MoveIt IK + sort FSM (Module 2 Week 3).",
    license="MIT",
    tests_require=["pytest"],
    entry_points={
        "console_scripts": [
            "sort_controller = cucumber_control.sort_controller:main",
            "demo_controller = cucumber_control.demo_controller:main",
            "autonomous_controller = cucumber_control.autonomous_controller:main",
            "arm_home = cucumber_control.arm_home:main",
            "system_ready = cucumber_control.system_ready:main",
        ],
    },
)
