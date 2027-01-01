from glob import glob
import os

from setuptools import find_packages, setup

packageName = "cucumber_telemetry"

setup(
    name=packageName,
    version="0.1.0",
    packages=find_packages(),
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + packageName]),
        ("share/" + packageName, ["package.xml"]),
        (os.path.join("share", packageName, "config"), glob("config/*.yaml")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="hafizadha",
    maintainer_email="hafizadhaazahari@gmail.com",
    description="Dashboard telemetry bridge (HTTP) for the cucumber pipeline.",
    license="MIT",
    entry_points={
        "console_scripts": [
            "dashboard_bridge = cucumber_telemetry.dashboard_bridge:main",
        ],
    },
)
