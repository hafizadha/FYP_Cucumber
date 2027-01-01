# Robot and laptop Ethernet setup

## 2. IP plan

Use a dedicated point-to-point Ethernet link (cable directly between the two
machines or through an unmanaged switch). No gateway/DNS is required.

| Device | Interface | Address | Services |
|---|---|---|---|
| Robot | `eth0` (or `enp*`) | `192.168.50.10/24` | TCP 8000 (HTTP) |
| Laptop | `eth0` (or `enp*`) | `192.168.50.20/24` | Vite 5173 / backend 8000 (local only) |

Find the interface name on each machine:

```bash
ip -br addr
ip route
```

### 2.1 Configure a static IP (NetworkManager, persistent)

Robot:

```bash
sudo nmcli con add type ethernet ifname eth0 con-name cucumber-eth \
  ipv4.method manual ipv4.addresses 192.168.50.10/24 \
  ipv4.never-default yes ipv6.method ignore
sudo nmcli con up cucumber-eth
```

Laptop:

```bash
sudo nmcli con add type ethernet ifname eth0 con-name cucumber-eth \
  ipv4.method manual ipv4.addresses 192.168.50.20/24 \
  ipv4.never-default yes ipv6.method ignore
sudo nmcli con up cucumber-eth
```

Replace `eth0` with the real interface. `ipv4.never-default yes` keeps the
laptop's Wi-Fi as the default route so internet still works.

### 2.2 Verify the link

```bash
# on the laptop
ping -c 3 192.168.50.10
ip -br addr show eth0

# on the robot
ping -c 3 192.168.50.20
```

If ping fails: check the cable/link LEDs, confirm both are on the same `/24`,
and make sure both interfaces are `UP`.

### 2.3 Open the robot firewall

On the robot, allow the dashboard ports from the laptop subnet:

```bash
sudo ufw allow from 192.168.50.0/24 to any port 8000 proto tcp
sudo ufw status
```

If `ufw` is inactive, no action is needed.

---

## 3. Robot setup

### 3.1 Prerequisites (one-time)

- ROS 2 Humble sourced: `source /opt/ros/humble/setup.bash`
- Orbbec driver workspace built (provides `orbbec_camera`)
- `cocoabot_ws` built (provides `cocoabot_moveit_config`,
  `ros_robot_controller`)
- System Python deps: `rclpy`, `cv_bridge`, `opencv-python`, `numpy`, `torch`,
  `ultralytics`, plus `scikit-image`, `skan`, `supervision`
- Module 1 weights: `models/cuke_seg.pt`
- The full `FYP_Cucumber` tree on the robot (`Module_1` **and** `Module_2`).
  The telemetry bridge sends grading measurements and inspection images to the dashboard backend.

Check the analytics deps:

```bash
python3 -c "import cv2, torch, ultralytics, cv_bridge, skan, supervision; print('deps ok')"
```

### 3.2 Build the workspace

`cucumber_telemetry` must be built (it provides the `dashboard_bridge`
executable). A normal `colcon build` builds all packages:

```bash
cd <path-to>/FYP_Cucumber/Module_2/ros2_ws
source /opt/ros/humble/setup.bash
colcon build --symlink-install
source install/setup.bash

# sanity check
ros2 pkg prefix cucumber_telemetry
ros2 pkg executables cucumber_telemetry     # -> dashboard_bridge
```

### Start the demo and dashboard

Build the frontend and install the backend dependencies using the
[dashboard startup instructions](../README.md). From `cucumber-dashboard`
on the robot, start the backend before launching ROS:

```bash
DASHBOARD_HOST=0.0.0.0 npm run server
```

In a second terminal on the robot, launch the physical demo from the ROS workspace:

```bash
./run_demo.sh
```

On the laptop, open `http://192.168.50.10:8000/`. The ROS bridge sends
telemetry to the robot's local dashboard backend. To run the backend on the
laptop, start it there with `DASHBOARD_HOST=0.0.0.0 npm run server` and set
`DASHBOARD_API_URL=http://<laptop-ip>:8000` on the robot before launching ROS.
