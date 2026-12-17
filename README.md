# crazyswarm2-base

A Docker service for the [Crazyswarm2](https://github.com/IMRCLab/crazyswarm2) server on ROS 2 Jazzy or Humble.

The image ships Crazyswarm2 already compiled. You only edit the files in `config/` and run `docker compose up -d`. The server starts with those configs, and its topics and services are visible on the host (`/cf_0/pose`, `/all/takeoff`, ...).

```
crazyswarm2-base/
├── config/                  # the only thing you edit
│   ├── crazyflies.yaml      # drones, URIs, firmware params
│   ├── server.yaml          # crazyflie_server params (including sim.*)
│   ├── motion_capture.yaml
│   ├── teleop.yaml
│   └── config.rviz
├── .env_example             # copy to .env (git-ignored): BACKEND, ROS_DOMAIN_ID, ...
├── docker/
│   ├── Dockerfile           # targets: crazyswarm2-base (dev) and runtime (service)
│   ├── entrypoint.sh
│   └── swarm.launch.py
├── docker-compose.yaml
└── ros2_ws/src/crazyswarm_package/   # optional package for your own nodes
```

## Requirements

- Docker and Docker Compose
- Linux host (host networking and USB passthrough for the Crazyradio)

## Usage

```bash
git clone https://github.com/TheoFCruz/crazyswarm2-base.git
cd crazyswarm2-base
cp .env_example .env        # local settings, not versioned
docker compose build        # compiles Crazyswarm2 inside the image, takes a while
```

Edit `config/` and `.env`, then start the server for real hardware:

```bash
docker compose up -d
docker compose logs -f swarm
```

After changing a config file, restart the service:

```bash
docker compose restart swarm
```

Stop it:

```bash
docker compose down
```

### `.env`

`.env` is git-ignored, so local settings (and any future API keys or credentials) never get committed. Start from `.env_example`, and add new variables there with a safe default.

| Variable        | Default | Meaning |
|-----------------|---------|---------|
| `BACKEND`       | `cpp`   | `cpp`, `cflib` or `sim` |
| `ROS_DISTRO`    | `jazzy` | `jazzy` or `humble`, see [ROS 2 Humble](#ros-2-humble) |
| `ROS_DOMAIN_ID` | `0`     | must match the host |
| `RVIZ`          | `False` | start RViz (see below) |
| `TELEOP`        | `False` | start `teleop` + `joy_node`. Off by default because `joy_node` reads `/dev/input` and can fight with cfclient on the host |
| `TELEOP_CF`     | empty   | drone driven by the manual teleop modes (`cmd_rpy`, `cmd_vel_world`), e.g. `cf_0`. Not needed for `high_level` |
| `MOCAP`         | `True`  | start `motion_capture_tracking` (ignored in sim) |

The Crazyradio is passed through as `/dev/bus/usb`, with a cgroup rule so it can be replugged while the container runs.

### Simulation

Stop the hardware service first, and always name the `sim` service:

```bash
docker compose down
docker compose --profile sim up sim     # add -d to run in the background
```

`docker compose --profile sim up` without a service name also starts `swarm`. Two `crazyflie_server`s then share the ROS domain: the TF of real and simulated drones get mixed, and `all/takeoff` (from teleop or your scripts) reaches the real drones too.

This forces `BACKEND=sim`. The simulator settings (`sim.backend`, `sim.controller`, ...) come from `config/server.yaml`. Test it with the upstream example:

```bash
docker compose exec sim ros2 run crazyflie_examples hello_world --ros-args -p use_sim_time:=True
```

### RViz

Set `RVIZ=True` in `.env` and allow the container to use your X server:

```bash
xhost +local:
```

## Accessing the topics from the host

The container uses `network_mode: host` and `FASTDDS_BUILTIN_TRANSPORTS=UDPv4`. UDP-only transport turns off Fast DDS shared memory, which does not work between a container running as root and a host running as a regular user.

On the host you need:

- ROS 2 of the same distro as the image (`ROS_DISTRO`), or at least the same RMW (Fast DDS by default)
- the same `ROS_DOMAIN_ID` as in `.env`
- `crazyflie_interfaces` installed, for the custom messages and services

```bash
ros2 topic list          # works with plain ROS 2
ros2 topic echo /cf_0/pose
```

Without `crazyflie_interfaces`, `topic list` works but `topic echo` and service calls on Crazyswarm2 types fail. You can get it by building only that package from Crazyswarm2 in a host workspace:

```bash
colcon build --packages-select crazyflie_interfaces
```

Your own controllers (for example a swarm controller written with `crazyflie_py`) can run on the host or in another container. They talk to the server only through topics and services, so they need `crazyflie_interfaces` and `crazyflie_py`, plus the same domain ID.

## ROS 2 Humble

The same files build a Humble image (Ubuntu 22.04). Set the distro in `.env` and rebuild:

```bash
ROS_DISTRO=humble
```
```bash
docker compose build
```

The image is tagged `crazyswarm2:humble` (`crazyswarm2:humble-dev` for the dev target), so Jazzy and Humble images can coexist; the services run whichever `ROS_DISTRO` selects. Everything else (configs, `swarm.launch.py`, `motion_capture_tracking` built from source) is the same.

## Development container

The `crazyswarm2-base` target is the old development image: ROS 2 (`ROS_DISTRO`), the Python venv (`cflib`, `rowan`, firmware bindings) and an empty workspace mounted from `./ros2_ws`.

```bash
docker compose --profile dev up -d dev
docker exec -it crazyswarm2-dev bash
bash ./setup.sh                                     # clones and builds Crazyswarm2 in ~/ros2_ws
ros2 launch ~/swarm.launch.py backend:=sim          # same launch as the service, reads /config
```

`ros2_ws/src/crazyswarm_package` is an example package for your own nodes. To rename it, change the folder name, `setup.cfg`, `setup.py` and `package.xml`.

## Pinning Crazyswarm2

The service image builds the commit in `CRAZYSWARM2_REF` (see `docker/Dockerfile`). To use another commit or tag:

```bash
docker compose build --build-arg CRAZYSWARM2_REF=<commit-or-tag>
```

`motion_capture_tracking` is also built from source, pinned by `MOCAP_TRACKING_REF`, because the apt release 1.0.9 cannot join the Optitrack multicast group outside the upstream lab.
