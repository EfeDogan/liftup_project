FROM ros:jazzy-ros-base-noble

ARG LOCAL_UID=1000
ARG LOCAL_GID=1000

RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    ros-jazzy-ros-gz \
    ros-jazzy-rviz2 \
    ros-jazzy-demo-nodes-cpp \
    python3-colcon-common-extensions \
    python3-rosdep \
    python3-opencv \
    git \
    mesa-utils \
    libgl1-mesa-dri \
    && rm -rf /var/lib/apt/lists/*

RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    build-essential cmake ninja-build pkg-config ccache gawk \
    rapidjson-dev libgstreamer1.0-dev libgstreamer-plugins-base1.0-dev \
    python3-venv python3-dev python3-lxml python3-matplotlib python3-wxgtk4.0 \
    python3-pygame python3-serial python3-psutil python3-yaml python3-pyparsing \
    xterm xfonts-base \
    && rm -rf /var/lib/apt/lists/*

COPY scripts/requirements.txt docker/requirements-build.txt /tmp/drone-requirements/
RUN python3 -m venv --system-site-packages /opt/drone-venv \
    && /opt/drone-venv/bin/pip install --no-cache-dir -r /tmp/drone-requirements/requirements-build.txt

# Noble images may already have an unused ubuntu account with UID 1000.
RUN test "${LOCAL_UID}" -ne 0 && test "${LOCAL_GID}" -ne 0 \
    && if id ubuntu >/dev/null 2>&1; then userdel ubuntu; fi \
    && if ! getent group "${LOCAL_GID}" >/dev/null; then groupadd --gid "${LOCAL_GID}" drone; fi \
    && useradd --create-home --uid "${LOCAL_UID}" --gid "${LOCAL_GID}" --shell /bin/bash drone \
    && mkdir -p /workspace/ros2_ws /opt/ardupilot /opt/ardupilot-gazebo-src /opt/ardupilot-gazebo \
    && chown drone:"${LOCAL_GID}" /workspace/ros2_ws /opt/ardupilot /opt/ardupilot-gazebo-src /opt/ardupilot-gazebo

ENV PATH=/opt/drone-venv/bin:/opt/ardupilot/Tools/autotest:${PATH} \
    GZ_VERSION=harmonic \
    SDL_VIDEODRIVER=x11

USER drone
# Match the existing local installations, but fetch clean, pinned upstream sources.
ARG ARDUPILOT_REF=0922bcedfebdda75d6a3811e0bbaddf4481f36bd
ARG ARDUPILOT_GAZEBO_REF=082a0fe231f6e63bc8d1598f1cba461d9e2ea7f5
ARG BUILD_JOBS=2
RUN git -C /opt/ardupilot init \
    && git -C /opt/ardupilot remote add origin https://github.com/ArduPilot/ardupilot.git \
    && git -C /opt/ardupilot fetch --depth 1 origin "${ARDUPILOT_REF}" \
    && git -C /opt/ardupilot checkout --detach FETCH_HEAD \
    && git -C /opt/ardupilot submodule update --init --recursive --depth 1 \
       modules/waf modules/mavlink modules/gtest modules/DroneCAN/DSDL \
       modules/DroneCAN/dronecan_dsdlc modules/DroneCAN/libcanard \
       modules/DroneCAN/pydronecan modules/lwip modules/littlefs \
    && cd /opt/ardupilot \
    && ./waf configure --board sitl --no-submodule-update \
    && ./waf copter -j "${BUILD_JOBS}"

RUN git -C /opt/ardupilot-gazebo-src init \
    && git -C /opt/ardupilot-gazebo-src remote add origin https://github.com/ArduPilot/ardupilot_gazebo.git \
    && git -C /opt/ardupilot-gazebo-src fetch --depth 1 origin "${ARDUPILOT_GAZEBO_REF}" \
    && git -C /opt/ardupilot-gazebo-src checkout --detach FETCH_HEAD \
    && /bin/bash -c 'source /opt/ros/jazzy/setup.bash && \
       cmake -S /opt/ardupilot-gazebo-src -B /opt/ardupilot-gazebo-src/build -G Ninja \
       -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/opt/ardupilot-gazebo && \
       cmake --build /opt/ardupilot-gazebo-src/build --parallel "$1" && \
       cmake --install /opt/ardupilot-gazebo-src/build' -- "${BUILD_JOBS}"

USER root
COPY docker/requirements-sitl.txt /tmp/drone-requirements/
RUN /opt/drone-venv/bin/pip install --no-cache-dir -r /tmp/drone-requirements/requirements-sitl.txt

COPY docker/ros-setup.bash /etc/drone/ros-setup.bash
RUN echo 'source /etc/drone/ros-setup.bash' >> /home/drone/.bashrc

# Also load ROS for `docker compose exec drone bash -c '...'`.
ENV HOME=/home/drone \
    BASH_ENV=/etc/drone/ros-setup.bash

USER drone
WORKDIR /workspace/ros2_ws
