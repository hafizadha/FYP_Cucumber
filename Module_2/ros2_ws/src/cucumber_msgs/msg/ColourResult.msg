# Colour analysis result for one cucumber instance (Module 1 reuse).

std_msgs/Header header
string instance_id

# Percentages of the analysable (non-glare) cucumber surface.
float32 yellow_pct
float32 green_pct

# Percent of surface rejected as specular glare.
float32 glare_pct

# A | B | C | UNKNOWN
string grade
