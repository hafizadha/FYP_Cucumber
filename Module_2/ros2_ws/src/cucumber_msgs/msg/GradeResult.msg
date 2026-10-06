# Final grading + grasp target for one cucumber instance.
# Consumed by sort_controller; no grade result = no arm motion.

std_msgs/Header header
string instance_id

# A | B | C
string grade

# Pick target in the robot base frame (metres), computed by perception.
geometry_msgs/Point pick_xyz

# Yaw/grasp angle on the tray (radians), computed by perception.
float32 pick_angle_rad

# Detection confidence that produced this grade.
float32 confidence

# low_confidence | incomplete_analysis
string[] flags
