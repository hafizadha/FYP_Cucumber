from glob import glob
import os

from setuptools import find_packages, setup

package_name = "cucumber_telemetry"

setup(
    name=package_name,
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
        (os.path.join("share", package_name, "config"), glob("config/*.yaml")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="hafizadha",
    maintainer_email="hafizadhaazahari@gmail.com",
    description="Dashboard telemetry bridge (REST + WebSocket) for the cucumber pipeline.",
    license="MIT",
    tests_require=["pytest"],
    entry_points={
        "console_scripts": [
            "dashboard_bridge = cucumber_telemetry.dashboard_bridge:main",
        ],
    },
)
