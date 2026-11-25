"""Guarda la pose actual y envía destinos por nombre a Nav2."""

import argparse
import json
import math
from pathlib import Path
import sys
from time import monotonic

from action_msgs.msg import GoalStatus
from nav2_msgs.action import NavigateToPose
import rclpy
from rclpy.action import ActionClient
from rclpy.node import Node
from rclpy.signals import SignalHandlerOptions
from rclpy.time import Time
from tf2_ros import Buffer, TransformException, TransformListener


def save(node, path, name, destinations):
    """Guarda la pose actual en coordenadas del mapa cuando TF está al día."""
    buffer = Buffer()
    listener = TransformListener(buffer, node)
    deadline = monotonic() + 5
    while rclpy.ok() and monotonic() < deadline:
        rclpy.spin_once(node, timeout_sec=0.1)
        try:
            stamped = buffer.lookup_transform("map", "base_link", Time())
        except TransformException:
            continue
        age = (node.get_clock().now() - Time.from_msg(stamped.header.stamp)).nanoseconds / 1e9
        if not -0.5 <= age <= 0.5:
            continue
        transform = stamped.transform
        q = transform.rotation
        yaw = math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y**2 + q.z**2))
        destinations[name] = [transform.translation.x, transform.translation.y, yaw]
        path.write_text(json.dumps(destinations, indent=2, allow_nan=False) + "\n")
        print(f"Guardado {name}: {destinations[name]}")
        return
    raise RuntimeError("No hay una transformación reciente de map a base_link")


def navigate(node, pose):
    """Envía un destino a Nav2 mediante su acción NavigateToPose."""
    if not isinstance(pose, list) or len(pose) != 3:
        raise ValueError("El destino debe contener x, y y orientación en radianes")
    x, y, yaw = pose
    if not all(type(n) in (int, float) and math.isfinite(n) for n in pose):
        raise ValueError("El destino contiene coordenadas inválidas")
    client = ActionClient(node, NavigateToPose, "/navigate_to_pose")
    if not client.wait_for_server(timeout_sec=5):
        raise RuntimeError("Nav2 no está publicando la acción /navigate_to_pose")
    goal = NavigateToPose.Goal()
    goal.pose.header.frame_id = "map"
    goal.pose.header.stamp = node.get_clock().now().to_msg()
    goal.pose.pose.position.x = float(x)
    goal.pose.pose.position.y = float(y)
    goal.pose.pose.orientation.z = math.sin(yaw / 2)
    goal.pose.pose.orientation.w = math.cos(yaw / 2)
    future = client.send_goal_async(goal)
    rclpy.spin_until_future_complete(node, future)
    handle = future.result()
    if handle is None or not handle.accepted:
        raise RuntimeError("Nav2 rechazó el destino")
    result = handle.get_result_async()
    try:
        rclpy.spin_until_future_complete(node, result)
        if result.result() is None or result.result().status != GoalStatus.STATUS_SUCCEEDED:
            raise RuntimeError("Nav2 no completó el recorrido")
    finally:
        if rclpy.ok() and not result.done():
            rclpy.spin_until_future_complete(node, handle.cancel_goal_async(), timeout_sec=1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["guardar", "ir"])
    parser.add_argument("name")
    parser.add_argument("--file", type=Path, default=Path("destinos.json"))
    args = parser.parse_args()
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    node = Node("g1_destinos")
    try:
        destinations = json.loads(args.file.read_text()) if args.file.exists() else {}
        if args.action == "guardar":
            save(node, args.file, args.name, destinations)
        elif args.name not in destinations:
            raise ValueError(f"Destino desconocido: {args.name}")
        else:
            navigate(node, destinations[args.name])
    except KeyboardInterrupt:
        return 130
    except (ValueError, RuntimeError, OSError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
