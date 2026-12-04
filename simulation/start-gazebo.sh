#!/usr/bin/env bash
set -euo pipefail
world=${1:-tracking}
if [ "$#" -gt 0 ]; then shift; fi
case "$world" in
    tracking) world_file=/workspace/project/simulation/worlds/tracking_world.sdf ;;
    runway) world_file=/opt/ardupilot-gazebo/share/ardupilot_gazebo/worlds/iris_runway.sdf ;;
    *) echo 'Kullanım: bash start-gazebo.sh [tracking|runway] [gz sim seçenekleri]' >&2; exit 2 ;;
esac
export GZ_SIM_RESOURCE_PATH="/workspace/project/simulation/models:/workspace/project/scripts/lidar/models${GZ_SIM_RESOURCE_PATH:+:$GZ_SIM_RESOURCE_PATH}"
exec gz sim -r "$@" "$world_file"
