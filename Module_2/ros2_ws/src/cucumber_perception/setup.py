from glob import glob
import os

from setuptools import find_packages, setup

packageName = "cucumber_perception"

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
    description="YOLOv11-seg cucumber detection node (Module 2 perception).",
    license="MIT",
    entry_points={
        "console_scripts": [
            "cucumber_seg_node = cucumber_perception.cucumber_seg_node:main",
            "cucumber_analysis_node = "
            "cucumber_perception.cucumber_analysis_node:main",
            "cucumber_depth_node = cucumber_perception.cucumber_depth_node:main",
        ],
    },
)
