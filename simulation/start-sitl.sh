#!/usr/bin/env bash
set -euo pipefail
gui=0
if [ "${1:-}" = --gui ]; then gui=1; shift; fi
mkdir -p /workspace/runtime/sitl
export TMPDIR=/workspace/runtime/sitl
ap_root=/opt/ardupilot
args=(
    -v ArduCopter -f gazebo-iris --model JSON --no-rebuild
    --use-dir=/workspace/runtime/sitl
    --add-param-file="$ap_root/Tools/autotest/default_params/copter.parm"
    --add-param-file="$ap_root/Tools/autotest/default_params/gazebo-iris.parm"
    --add-param-file=/workspace/project/simulation/gimbal-yaw.sitl.parm
    --out=127.0.0.1:14551
)
if [ "$gui" -eq 1 ]; then
    args+=(--map --console)
    export SITL_RITW_MINIMIZE=0
else
    # Keep SITL output in runtime/sitl/ArduCopter.log and MAVProxy in this terminal.
    export DISPLAY=
fi
cd "$ap_root/ArduCopter"
exec python "$ap_root/Tools/autotest/sim_vehicle.py" "${args[@]}" "$@"
