# Single cucumber instance produced by cucumber_perception per cycle.
# YOLOv11-seg may find several instances; only the highest-confidence one
# is published (see PLAN.md "Single cucumber per cycle").

std_msgs/Header header

# Unique id for this detection, "{stamp_sec}_{stamp_nanosec}".
string instance_id

# YOLO instance confidence score in [0, 1].
float32 confidence

# Source image size in pixels.
uint32 image_width
uint32 image_height

# Tight bounding box of the instance (top-left origin, pixels).
uint32 bbox_x
uint32 bbox_y
uint32 bbox_width
uint32 bbox_height

# Mask centroid at full-image resolution (pixels), float64 for a lossless mean.
# Computed once in cucumber_seg_node so the full-resolution mask never has to be
# transported (the ROI's alpha channel carries the mask instead).
float64 centroid_x
float64 centroid_y

# Mask pixel area (number of cucumber pixels).
uint32 mask_area

# BGRA crop of the detection, row-major; alpha channel is the mask.
uint32 roi_width
uint32 roi_height
uint8[] roi_bgra
