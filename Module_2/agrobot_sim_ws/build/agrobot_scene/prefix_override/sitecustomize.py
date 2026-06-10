import sys
if sys.prefix == '/usr':
    sys.real_prefix = sys.prefix
    sys.prefix = sys.exec_prefix = '/home/hafizadha/FYP_Cucumber/Module_2/agrobot_sim_ws/install/agrobot_scene'
