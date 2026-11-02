# Laptop Ethernet Setup (ROS 2 Humble + CycloneDDS)

The robot is pinned to the wired link (`192.168.50.10`). The laptop must also be
pinned to `192.168.50.20` and use the same RMW, otherwise CycloneDDS may keep
using WiFi and ROS discovery/data can fail even though SSH and ping work.

All commands below run **on the laptop** in Fish/OhMyFish.

## 1. Stop the running laptop ROS processes

Press `Ctrl+C` in each terminal running perception or the dashboard.

## 2. Locate the laptop workspace

```fish
set WS (find ~/Downloads -maxdepth 7 -type d -path '*/Module_2/ros2_ws' 2>/dev/null | head -n1)
echo "WS=$WS"
test -d $WS; and echo "workspace found"
```

If `WS` is empty, set it explicitly to wherever your copy lives.

## 3. Pull the updated files from the robot

```fish
mkdir -p $WS/config $WS/scripts
scp robotic@192.168.50.10:/home/robotic/Downloads/FYP_Hafiz/FYP_Cucumber/Module_2/ros2_ws/config/cyclonedds_ethernet_laptop.xml $WS/config/
scp robotic@192.168.50.10:/home/robotic/Downloads/FYP_Hafiz/FYP_Cucumber/Module_2/ros2_ws/scripts/ros_network_env.sh $WS/scripts/
scp robotic@192.168.50.10:/home/robotic/Downloads/FYP_Hafiz/FYP_Cucumber/Module_2/ros2_ws/scripts/ros2_eth.sh $WS/scripts/
scp robotic@192.168.50.10:/home/robotic/Downloads/FYP_Hafiz/FYP_Cucumber/Module_2/ros2_ws/scripts/run_laptop_perception.sh $WS/scripts/
scp robotic@192.168.50.10:/home/robotic/Downloads/FYP_Hafiz/FYP_Cucumber/Module_2/ros2_ws/scripts/run_laptop_dashboard.sh $WS/scripts/
chmod +x $WS/scripts/ros_network_env.sh $WS/scripts/ros2_eth.sh $WS/scripts/run_laptop_perception.sh $WS/scripts/run_laptop_dashboard.sh
```

Files copied:

| File | Purpose |
|---|---|
| `config/cyclonedds_ethernet_laptop.xml` | Pins CycloneDDS to `192.168.50.20` |
| `scripts/ros_network_env.sh` | Selects the config and forces `rmw_cyclonedds_cpp` |
| `scripts/ros2_eth.sh` | Wrapper for ad-hoc `ros2` commands |
| `scripts/run_laptop_perception.sh` | Sources the network helper |
| `scripts/run_laptop_dashboard.sh` | Sources the network helper |

## 4. Confirm the wired IP and CycloneDDS

```fish
ip -br addr
bash -c "source /opt/ros/humble/setup.bash; ros2 pkg prefix rmw_cyclonedds_cpp"
```

Expected:

- `192.168.50.20/24` on the wired interface
- a valid package path for `rmw_cyclonedds_cpp`

If the second command errors:

```fish
sudo apt update; and sudo apt install ros-humble-rmw-cyclonedds-cpp
```

## 5. Restart the laptop daemon with the wired config

```fish
$WS/scripts/ros2_eth.sh daemon stop
```

## 6. Start perception

```fish
$WS/scripts/run_laptop_perception.sh
```

Expected output includes:

```text
[ros_network] CycloneDDS pinned to wired link: file://.../config/cyclonedds_ethernet_laptop.xml
[laptop] ROS_DOMAIN_ID=0 RMW=rmw_cyclonedds_cpp CYCLONEDDS_URI=file://...
```

## 7. Verify on the laptop

Open a second terminal:

```fish
set WS (find ~/Downloads -maxdepth 7 -type d -path '*/Module_2/ros2_ws' 2>/dev/null | head -n1)

$WS/scripts/ros2_eth.sh node list
$WS/scripts/ros2_eth.sh topic list | grep cucumber

ip maddr show dev (ip -br addr | awk '/192\.168\.50\.20/{print $1}') | grep -F 239.255.0.1
```

Expected:

- `239.255.0.1 users N` on the **wired** interface
- robot nodes appear once `run_demo.sh` / `run_autonomous.sh` is running

## 8. Start the dashboard (separate terminal)

```fish
$WS/scripts/run_laptop_dashboard.sh
```

## Important

For any manual `ros2` command on the laptop, use the wrapper:

```fish
$WS/scripts/ros2_eth.sh topic hz /cucumber/inference/image_raw
```

Plain `ros2` commands can create a second CycloneDDS participant on WiFi and
report an empty or partial graph.

## Troubleshooting

| Symptom | Check |
|---|---|
| `[ros_network] WARNING: no 192.168.50.x address found` | Wired IP is not up; check `ip -br addr` |
| `rmw_cyclonedds_cpp is not installed` | `sudo apt install ros-humble-rmw-cyclonedds-cpp` |
| `239.255.0.1` missing on wired interface | Config not loaded, or wrong interface/IP |
| Laptop cannot see robot nodes | Both sides must be launched through the updated scripts |
| Discovery works but no image data | Use `$WS/scripts/ros2_eth.sh` for subscribers too |
