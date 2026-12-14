"""Crazyswarm2 launch for the docker service.

Based on crazyflie/launch/launch.py from upstream, but every config file
(including server.yaml) is a launch argument, defaulting to /config/.
"""
import os

import yaml
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.conditions import IfCondition, LaunchConfigurationEquals
from launch.substitutions import LaunchConfiguration, PythonExpression
from launch_ros.actions import Node

CONFIG_DIR = '/config'


def parse_yaml(context):
    crazyflies_yaml = LaunchConfiguration('crazyflies_yaml_file').perform(context)
    with open(crazyflies_yaml, 'r') as file:
        crazyflies = yaml.safe_load(file)
    fileversion = crazyflies.get('fileversion', 1)

    server_yaml = LaunchConfiguration('server_yaml_file').perform(context)
    with open(server_yaml, 'r') as ymlfile:
        server_yaml_content = yaml.safe_load(ymlfile)

    server_params = [crazyflies] + [server_yaml_content['/crazyflie_server']['ros__parameters']]

    urdf = os.path.join(
        get_package_share_directory('crazyflie'),
        'urdf',
        'crazyflie_description.urdf')
    with open(urdf, 'r') as f:
        server_params[1]['robot_description'] = f.read()

    motion_capture_yaml = LaunchConfiguration('motion_capture_yaml_file').perform(context)
    with open(motion_capture_yaml, 'r') as ymlfile:
        motion_capture_content = yaml.safe_load(ymlfile)

    motion_capture_params = motion_capture_content['/motion_capture_tracking']['ros__parameters']
    motion_capture_params['rigid_bodies'] = dict()
    for key, value in crazyflies['robots'].items():
        type = crazyflies['robot_types'][value['type']]
        if value['enabled'] and \
            ((fileversion == 1 and type['motion_capture']['enabled']) or
             ((fileversion >= 2 and type['motion_capture']['tracking'] == 'librigidbodytracker'))):
            motion_capture_params['rigid_bodies'][key] = {
                'initial_position': value['initial_position'],
                'marker': type['motion_capture']['marker'],
                'dynamics': type['motion_capture']['dynamics'],
            }

    server_params[1]['poses_qos_deadline'] = \
        motion_capture_params['topics']['poses']['qos']['deadline']

    return [
        Node(
            package='motion_capture_tracking',
            executable='motion_capture_tracking_node',
            condition=IfCondition(PythonExpression([
                "'", LaunchConfiguration('backend'), "' != 'sim' and '",
                LaunchConfiguration('mocap'), "' == 'True'"])),
            name='motion_capture_tracking',
            output='screen',
            parameters=[motion_capture_params],
        ),
        Node(
            package='crazyflie',
            executable='crazyflie_server.py',
            condition=LaunchConfigurationEquals('backend', 'cflib'),
            name='crazyflie_server',
            output='screen',
            parameters=server_params,
        ),
        Node(
            package='crazyflie',
            executable='crazyflie_server',
            condition=LaunchConfigurationEquals('backend', 'cpp'),
            name='crazyflie_server',
            output='screen',
            parameters=server_params,
        ),
        Node(
            package='crazyflie_sim',
            executable='crazyflie_server',
            condition=LaunchConfigurationEquals('backend', 'sim'),
            name='crazyflie_server',
            output='screen',
            emulate_tty=True,
            parameters=server_params,
        ),
    ]


def teleop(context):
    remappings = [
        ('emergency', 'all/emergency'),
        ('arm', 'all/arm'),
        ('takeoff', 'all/takeoff'),
        ('land', 'all/land'),
    ]
    # manual flight modes (cmd_rpy, cmd_vel_world) need a single target drone
    cf = LaunchConfiguration('teleop_cf').perform(context).strip('/')
    if cf:
        remappings += [
            ('cmd_vel_legacy', cf + '/cmd_vel_legacy'),
            ('cmd_full_state', cf + '/cmd_full_state'),
            ('notify_setpoints_stop', cf + '/notify_setpoints_stop'),
        ]
    return [
        Node(
            package='crazyflie',
            executable='teleop',
            name='teleop',
            remappings=remappings,
            parameters=[LaunchConfiguration('teleop_yaml_file').perform(context)],
        ),
        Node(
            package='joy',
            executable='joy_node',
            name='joy_node',
        ),
    ]


def generate_launch_description():
    use_sim_time = PythonExpression(["'", LaunchConfiguration('backend'), "' == 'sim'"])
    return LaunchDescription([
        DeclareLaunchArgument('crazyflies_yaml_file',
                              default_value=os.path.join(CONFIG_DIR, 'crazyflies.yaml')),
        DeclareLaunchArgument('server_yaml_file',
                              default_value=os.path.join(CONFIG_DIR, 'server.yaml')),
        DeclareLaunchArgument('motion_capture_yaml_file',
                              default_value=os.path.join(CONFIG_DIR, 'motion_capture.yaml')),
        DeclareLaunchArgument('teleop_yaml_file',
                              default_value=os.path.join(CONFIG_DIR, 'teleop.yaml')),
        DeclareLaunchArgument('rviz_config_file',
                              default_value=os.path.join(CONFIG_DIR, 'config.rviz')),
        DeclareLaunchArgument('backend', default_value='cpp',
                              description='cpp, cflib or sim'),
        DeclareLaunchArgument('rviz', default_value='False'),
        DeclareLaunchArgument('gui', default_value='False'),
        DeclareLaunchArgument('teleop', default_value='False'),
        DeclareLaunchArgument('teleop_cf', default_value='',
                              description='drone controlled in manual teleop modes, e.g. cf_0'),
        DeclareLaunchArgument('mocap', default_value='True'),
        OpaqueFunction(function=parse_yaml),
        OpaqueFunction(function=teleop,
                       condition=LaunchConfigurationEquals('teleop', 'True')),
        Node(
            condition=LaunchConfigurationEquals('rviz', 'True'),
            package='rviz2',
            executable='rviz2',
            name='rviz2',
            arguments=['-d', LaunchConfiguration('rviz_config_file')],
            parameters=[{'use_sim_time': use_sim_time}],
        ),
        Node(
            condition=LaunchConfigurationEquals('gui', 'True'),
            package='crazyflie',
            executable='gui.py',
            name='gui',
            parameters=[{'use_sim_time': use_sim_time}],
        ),
    ])
