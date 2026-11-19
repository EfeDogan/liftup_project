#!/usr/bin/env bash
set -euo pipefail
world=${1:-tracking}
if [ "$#" -gt 0 ]; then shift; fi
case "$world" in
    tracking) world_file=/workspace/project/simulation/worlds/tracking_world.sdf ;;
    runway) world_file=/opt/ardupilot-gazebo/share/ardupilot_gazebo/worlds/iris_runway.sdf ;;
    *) echo 'Kullanım: bash start-gazebo.sh [tracking|runway] [gz sim seçenekleri]' >&2; exit 2 ;;
esac
exec gz sim -r "$@" "$world_file"
