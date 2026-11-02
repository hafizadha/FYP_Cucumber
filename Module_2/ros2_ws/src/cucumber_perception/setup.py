from glob import glob
import os

from setuptools import find_packages, setup

package_name = "cucumber_perception"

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
    description="YOLOv11-seg cucumber detection node (Module 2 perception).",
    license="MIT",
    tests_require=["pytest"],
    entry_points={
        "console_scripts": [
            "color_forward_node = cucumber_perception.color_forward_node:main",
            "cucumber_seg_node = cucumber_perception.cucumber_seg_node:main",
            "cucumber_analysis_node = "
            "cucumber_perception.cucumber_analysis_node:main",
            "cucumber_depth_node = cucumber_perception.cucumber_depth_node:main",
        ],
    },
)
