"""Arranque de mapeo o navegación para ROS 2 Humble."""

from pathlib import Path
import sys

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, IncludeLaunchDescription, OpaqueFunction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


HERE = Path(__file__).resolve().parent


def include(package, filename, **arguments):
    path = Path(get_package_share_directory(package)) / "launch" / filename
    return IncludeLaunchDescription(
        PythonLaunchDescriptionSource(str(path)), launch_arguments=arguments.items()
    )


def setup(context):
    def arg(name):
        return LaunchConfiguration(name).perform(context)

    mode = arg("mode")
    execute = arg("execute")
    if mode not in ("map", "navigate") or execute not in ("true", "false"):
        raise ValueError("Usa mode:=map o navigate y execute:=true o false")
    if execute == "true" and mode != "navigate":
        raise ValueError("En modo map, usa el mando del G1")
    map_file = arg("map")
    if mode == "navigate" and not Path(map_file).is_file():
        raise ValueError("Indica el mapa guardado con map:=/ruta/mapa.yaml")
    min_height = float(arg("min_height"))
    max_height = float(arg("max_height"))
    if not -3 <= min_height < max_height <= 3:
        raise ValueError("Las alturas deben estar en metros respecto del origen del escaneo")

    bridge = ExecuteProcess(
        cmd=[
            sys.executable, str(HERE / "g1_bridge.py"), "--ros-args",
            "-p", f"interface:={arg('interface')}",
            "-p", f"execute:={execute}",
            "-p", f"odom_topic:={arg('odom_topic')}",
        ],
        output="screen",
    )
    scan = Node(
        package="pointcloud_to_laserscan",
        executable="pointcloud_to_laserscan_node",
        name="g1_cloud_to_scan",
        remappings=[("cloud_in", arg("cloud_topic")), ("scan", "/scan")],
        parameters=[{
            "target_frame": arg("scan_frame"),
            "min_height": min_height,
            "max_height": max_height,
            "range_min": 0.25,
            "range_max": 8.0,
            "scan_time": 0.1,
            "queue_size": 4,
            "transform_tolerance": 0.1,
        }],
    )
    if mode == "map":
        stack = include(
            "slam_toolbox", "online_async_launch.py",
            slam_params_file=str(HERE / "slam.yaml"),
        )
    else:
        stack = include(
            "nav2_bringup", "bringup_launch.py", map=str(Path(map_file).resolve()),
            slam="False", use_composition="False", autostart="True",
            params_file=str(HERE / "nav2.yaml"),
        )
        monitor = include(
            "nav2_collision_monitor", "collision_monitor_node.launch.py",
            use_sim_time="False", params_file=str(HERE / "nav2.yaml"),
        )
        return [bridge, scan, stack, monitor]
    return [bridge, scan, stack]


def generate_launch_description():
    # Los argumentos de abajo se ajustan en el comando ros2 launch.
    return LaunchDescription([
        DeclareLaunchArgument("interface"),
        DeclareLaunchArgument("mode", default_value="map"),
        DeclareLaunchArgument("map", default_value=""),
        DeclareLaunchArgument("execute", default_value="false"),
        DeclareLaunchArgument("cloud_topic", default_value="/utlidar/cloud_livox_mid360"),
        DeclareLaunchArgument("odom_topic", default_value="rt/odommodestate"),
        DeclareLaunchArgument("scan_frame", default_value="g1_laser_level"),
        DeclareLaunchArgument("min_height", default_value="-1.30"),
        DeclareLaunchArgument("max_height", default_value="0.15"),
        OpaqueFunction(function=setup),
    ])
