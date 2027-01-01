from glob import glob
import os

from setuptools import find_packages, setup

packageName = "cucumber_control"

setup(
    name=packageName,
    version="0.1.0",
    packages=find_packages(),
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + packageName]),
        ("share/" + packageName, ["package.xml"]),
        (os.path.join("share", packageName, "launch"), glob("launch/*.launch.py")),
        (os.path.join("share", packageName, "config"), glob("config/*.yaml")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="hafizadha",
    maintainer_email="hafizadhaazahari@gmail.com",
    description="Grasp + MoveIt IK + sort FSM (Module 2 Week 3).",
    license="MIT",
    entry_points={
        "console_scripts": [
            "sort_controller = cucumber_control.sort_controller:main",
            "system_ready = cucumber_control.system_ready:main",
        ],
    },
)
