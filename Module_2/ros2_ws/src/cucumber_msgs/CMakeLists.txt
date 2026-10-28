cmake_minimum_required(VERSION 3.8)
project(cucumber_msgs)

find_package(ament_cmake REQUIRED)
find_package(rosidl_default_generators REQUIRED)
find_package(std_msgs REQUIRED)
find_package(geometry_msgs REQUIRED)

set(msg_files
  "msg/ColourResult.msg"
  "msg/CucumberDetection.msg"
  "msg/CurvatureResult.msg"
  "msg/DefectResult.msg"
  "msg/Depth3DResult.msg"
  "msg/GradeResult.msg"
)

rosidl_generate_interfaces(${PROJECT_NAME}
  ${msg_files}
  DEPENDENCIES std_msgs geometry_msgs
)

ament_export_dependencies(rosidl_default_runtime)
ament_package()
