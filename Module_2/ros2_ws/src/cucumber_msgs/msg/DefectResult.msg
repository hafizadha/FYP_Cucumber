# Defect analysis result for one cucumber instance (Module 1 reuse).

std_msgs/Header header
string instance_id

# Any rot detected.
bool rot_present

# Defect area as % of cucumber surface.
float32 rot_pct
float32 scar_pct

# NONE | MINOR | MAJOR | SEVERE
string category
