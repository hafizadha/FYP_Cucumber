# Laptop Ethernet Setup

The robot runs the full stack, including the dashboard bridge, via `run_demo.sh`.
The laptop is only a browser/dashboard client. No ROS process is required on it.

1. Set the robot Ethernet IP to `192.168.50.10/24` and the laptop to `192.168.50.20/24`.
2. Verify connectivity from the laptop: `ping 192.168.50.10`.
3. On the robot, from the ROS workspace, run `./run_demo.sh hardware:=true`.
   Only enable physical hardware when the arm is clear and supervised.
4. Configure the existing dashboard frontend to use REST
   `http://192.168.50.10:8000` and WebSocket `ws://192.168.50.10:8765/live`.

If the robot's IP is different, set `DASHBOARD_PUBLIC_HOST` when running the demo.
Optional ROS diagnostic commands can still use `scripts/ros2_eth.sh` with the
existing CycloneDDS Ethernet configuration. Check the bridge's `/health`
endpoint if the dashboard cannot connect.
