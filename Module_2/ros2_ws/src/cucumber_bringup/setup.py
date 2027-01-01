from glob import glob
import os

from setuptools import find_packages, setup

packageName = "cucumber_bringup"

setup(
    name=packageName,
    version="0.1.0",
    packages=find_packages(),
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + packageName]),
        ("share/" + packageName, ["package.xml"]),
        (
            os.path.join("share", packageName, "launch"),
            glob("launch/*.launch.py") + glob("launch/*.launch.xml"),
        ),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="hafizadha",
    maintainer_email="hafizadhaazahari@gmail.com",
    description="Bringup launch files for the cucumber grading pipeline.",
    license="MIT",
    entry_points={"console_scripts": []},
)
