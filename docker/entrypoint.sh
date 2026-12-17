#!/bin/bash
set -e

source /opt/ros/${ROS_DISTRO}/setup.bash
source /opt/crazyswarm2_ws/install/setup.bash
source /root/.ros_venv/bin/activate

# any explicit command (e.g. `docker compose run sim bash`) replaces the launch
if [ "$#" -gt 0 ]; then
  exec "$@"
fi

args=(
  "backend:=${BACKEND:-cpp}"
  "rviz:=${RVIZ:-False}"
  "teleop:=${TELEOP:-False}"
  "mocap:=${MOCAP:-True}"
)
if [ -n "${TELEOP_CF}" ]; then
  args+=("teleop_cf:=${TELEOP_CF}")
fi

exec ros2 launch /opt/crazyswarm2/swarm.launch.py "${args[@]}"
