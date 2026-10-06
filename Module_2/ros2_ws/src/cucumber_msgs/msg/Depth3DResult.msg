# 3D position of one cucumber instance, back-projected from depth.

std_msgs/Header header
string instance_id

# Centroid in the robot base frame (metres), via TF lookup.
geometry_msgs/Point centroid_xyz

# Cucumber orientation on the tray (radians).
float32 tilt_angle_rad

# Median-pooled depth at the centroid (metres).
float32 depth_m
