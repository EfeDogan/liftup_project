# Shared by interactive Bash and BASH_ENV. Do not enable nounset: ROS setup
# scripts may reference unset variables.
source /opt/ros/jazzy/setup.bash
export GZ_SIM_SYSTEM_PLUGIN_PATH="/opt/ardupilot-gazebo/lib/ardupilot_gazebo${GZ_SIM_SYSTEM_PLUGIN_PATH:+:$GZ_SIM_SYSTEM_PLUGIN_PATH}"
export GZ_SIM_RESOURCE_PATH="/workspace/project/simulation/worlds:/opt/ardupilot-gazebo/share/ardupilot_gazebo/models:/opt/ardupilot-gazebo/share/ardupilot_gazebo/worlds${GZ_SIM_RESOURCE_PATH:+:$GZ_SIM_RESOURCE_PATH}"
if [ -f /workspace/ros2_ws/install/setup.bash ]; then
    source /workspace/ros2_ws/install/setup.bash
fi
