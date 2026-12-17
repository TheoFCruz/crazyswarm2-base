# ROS 2 distro: jazzy (Ubuntu 24.04) or humble (Ubuntu 22.04)
ARG ROS_DISTRO=jazzy

# ROS2 desktop full base image with additional linux utils
FROM osrf/ros:${ROS_DISTRO}-desktop-full AS ros2-base
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update
RUN apt-get install -y \
    git \
    x11vnc \
    wget \
    unzip \
    xvfb \
    icewm \
    tree \
    dos2unix \
    vim \
    net-tools \
    iputils-ping \
    iproute2 \
    iptables \
    tcpdump \
    nano \
    tmux

# Crazyswarm2 ros2 image for development
FROM ros2-base AS crazyswarm2-base
RUN apt-get update && apt-get install -y \
    libboost-program-options-dev \
    swig \
    libusb-1.0-0-dev
RUN apt-get install -y \
    ros-${ROS_DISTRO}-tf-transformations \
    ros-${ROS_DISTRO}-motion-capture-tracking \
    python3-pip \
    python3-venv

WORKDIR /root
SHELL ["/bin/bash", "-c"]

# setup pythonvenv and install dependencies
RUN python3 -m venv /root/.ros_venv && \
   .ros_venv/bin/pip3 install \
   rowan \
   nicegui==1.4.2 \
   cflib \
   transforms3d \
   'empy<4' \
   catkin_pkg \
   lark-parser

# add source to bashrc
RUN echo "source /opt/ros/${ROS_DISTRO}/setup.bash" >> /root/.bashrc && \
    echo "source /root/.ros_venv/bin/activate" >> /root/.bashrc

# build firmware python bindings
RUN git clone \
    --branch 2025.02 --single-branch --recursive \
    https://github.com/bitcraze/crazyflie-firmware.git 
RUN make -C /root/crazyflie-firmware cf2_defconfig && \
    make -C /root/crazyflie-firmware bindings_python && \
    /root/.ros_venv/bin/pip3 install -e /root/crazyflie-firmware/build

# copy setup script (development only)
COPY ./setup.sh /root

# colored prompt
RUN sed -i 's/#force_color_prompt=yes/force_color_prompt=yes/' /root/.bashrc

CMD tail -f /dev/null

# Crazyswarm2 service image: workspace compiled inside the image
FROM crazyswarm2-base AS runtime
ARG CRAZYSWARM2_REF=bd54392f91d5c3aa29d5c170b11359767ab105d1
ENV CRAZYSWARM2_WS=/opt/crazyswarm2_ws

RUN git clone --recursive https://github.com/IMRCLab/crazyswarm2 ${CRAZYSWARM2_WS}/src/crazyswarm2 && \
    git -C ${CRAZYSWARM2_WS}/src/crazyswarm2 checkout ${CRAZYSWARM2_REF} && \
    git -C ${CRAZYSWARM2_WS}/src/crazyswarm2 submodule update --init --recursive

# motion_capture_tracking from source: the apt release (1.0.9) bundles a
# libmotioncapture that joins the Optitrack multicast group on a hardcoded
# interface (141.23.110.162), failing with ENODEV anywhere else
ARG MOCAP_TRACKING_REF=64d3af2456e534cd5e587b98ef2f15dd8ad35e8c
RUN git clone --recursive https://github.com/IMRCLab/motion_capture_tracking ${CRAZYSWARM2_WS}/src/motion_capture_tracking && \
    git -C ${CRAZYSWARM2_WS}/src/motion_capture_tracking checkout ${MOCAP_TRACKING_REF} && \
    git -C ${CRAZYSWARM2_WS}/src/motion_capture_tracking submodule update --init --recursive

RUN apt-get update && rosdep update --rosdistro ${ROS_DISTRO} && \
    rosdep install --from-paths ${CRAZYSWARM2_WS}/src --ignore-src -r -y && \
    apt-get install -y ros-${ROS_DISTRO}-joy && \
    rm -rf /var/lib/apt/lists/*

RUN source /opt/ros/${ROS_DISTRO}/setup.bash && \
    cd ${CRAZYSWARM2_WS} && \
    colcon build --cmake-args -DCMAKE_BUILD_TYPE=Release && \
    rm -rf build log

# venv packages (cflib, rowan) visible to the ROS python nodes; the firmware
# bindings are an editable install (.pth), which PYTHONPATH does not process.
# The symlink hides the python version (3.12 on jazzy, 3.10 on humble).
RUN ln -s /root/.ros_venv/lib/python3.* /root/.ros_venv/lib/python3
ENV PYTHONPATH=/root/.ros_venv/lib/python3/site-packages:/root/crazyflie-firmware/build

# `ros2` on PATH for `docker compose exec <service> ros2 ...`
RUN printf '#!/bin/bash\nsource /opt/ros/%s/setup.bash\nsource %s/install/setup.bash\nexec /opt/ros/%s/bin/ros2 "$@"\n' \
      ${ROS_DISTRO} ${CRAZYSWARM2_WS} ${ROS_DISTRO} > /usr/local/bin/ros2 && \
    chmod +x /usr/local/bin/ros2 && \
    echo "source ${CRAZYSWARM2_WS}/install/setup.bash" >> /root/.bashrc

COPY docker/swarm.launch.py /opt/crazyswarm2/swarm.launch.py
COPY docker/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

ENTRYPOINT ["/entrypoint.sh"]
CMD []

