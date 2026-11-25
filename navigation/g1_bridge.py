"""Publica odometría del G1 y aplica la velocidad filtrada por Nav2."""

import math
from pathlib import Path
import sys
from time import monotonic

from geometry_msgs.msg import TransformStamped, Twist
from nav_msgs.msg import Odometry
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rclpy.time import Time
from sensor_msgs.msg import LaserScan
from tf2_ros import Buffer, TransformBroadcaster, TransformException, TransformListener

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from g1_actions.common import check_rpc, initialize, loco_client
from unitree_sdk2py.core.channel import ChannelSubscriber
from unitree_sdk2py.idl.unitree_go.msg.dds_ import SportModeState_


TIMEOUT = 0.35


class G1Bridge(Node):
    def __init__(self):
        super().__init__("g1_bridge")
        self.declare_parameter("interface", "")
        self.declare_parameter("odom_topic", "rt/odommodestate")
        self.declare_parameter("execute", False)
        interface = self.get_parameter("interface").value
        if not interface:
            raise ValueError("Indica la interfaz Ethernet del G1")
        initialize(interface)
        self.client = None
        if self.get_parameter("execute").value:
            self.client = loco_client()
            code, mode = self.client.GetFsmId()
            check_rpc(code, "Consulta del modo")
            self.get_logger().info(f"Control habilitado. Modo G1: {mode}")
        self.odom_pub = self.create_publisher(Odometry, "/odom", 10)
        self.tf_pub = TransformBroadcaster(self)
        self.buffer = Buffer()
        self.listener = TransformListener(self.buffer, self)
        self.create_subscription(Twist, "/g1/nav_vel", self.on_velocity, 1)
        self.create_subscription(LaserScan, "/scan", self.on_scan, qos_profile_sensor_data)
        self.velocity = (0.0, 0.0)
        self.command_time = self.scan_time = self.odom_time = -math.inf
        self.scan = None
        self.last_command = (0.0, 0.0)
        self.fault = False
        self.sample = None
        self.reader = ChannelSubscriber(self.get_parameter("odom_topic").value, SportModeState_)
        self.reader.Init(self.on_odom, 1)
        self.create_timer(0.05, self.update)

    def on_odom(self, state):
        # DDS entrega muestras en otro hilo. El temporizador ROS publica la última.
        self.sample = (monotonic(), state)

    def publish_odom(self, state):
        """Convierte la muestra Unitree en /odom y en TF odom → base_link."""
        x, y, _ = state.position
        yaw = state.imu_state.rpy[2]
        vx, vy, _ = state.velocity
        yaw_rate = state.yaw_speed
        if not all(math.isfinite(n) for n in (x, y, yaw, vx, vy, yaw_rate)):
            return False
        msg = Odometry()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = "odom"
        msg.child_frame_id = "base_link"
        msg.pose.pose.position.x = float(x)
        msg.pose.pose.position.y = float(y)
        msg.pose.pose.orientation.z = math.sin(yaw / 2)
        msg.pose.pose.orientation.w = math.cos(yaw / 2)
        # La configuración usa únicamente odometría planar. Verifica el
        # marco de velocity en el firmware antes de usar velocidad medida.
        msg.twist.twist.linear.x = float(vx)
        msg.twist.twist.linear.y = float(vy)
        msg.twist.twist.angular.z = float(yaw_rate)
        transform = TransformStamped()
        transform.header = msg.header
        transform.child_frame_id = msg.child_frame_id
        transform.transform.translation.x = float(x)
        transform.transform.translation.y = float(y)
        transform.transform.rotation = msg.pose.pose.orientation
        self.odom_pub.publish(msg)
        self.tf_pub.sendTransform(transform)
        return True

    def on_scan(self, scan):
        # Un escaneo vacío no confirma que el LiDAR cubra la habitación.
        stamp = Time.from_msg(scan.header.stamp)
        age = (self.get_clock().now() - stamp).nanoseconds / 1e9
        if 0 <= age < TIMEOUT and any(
            scan.range_min <= value <= scan.range_max and math.isfinite(value)
            for value in scan.ranges
        ):
            self.scan_time = monotonic() - age
            self.scan = (scan.header.frame_id, stamp)
        else:
            self.scan_time = -math.inf

    def on_velocity(self, msg):
        # Esta entrada corresponde a la salida filtrada de Collision Monitor.
        vx, yaw = msg.linear.x, msg.angular.z
        if not all(math.isfinite(n) for n in (vx, yaw)):
            self.command_time = -math.inf
            return
        self.velocity = (max(-0.12, min(0.12, vx)), max(-0.25, min(0.25, yaw)))
        self.command_time = monotonic()

    def update(self):
        """Publica odometría y comprueba los datos antes de renovar la marcha."""
        sample = self.sample
        if sample is not None and sample[0] > self.odom_time:
            if self.publish_odom(sample[1]):
                self.odom_time = sample[0]
            else:
                self.odom_time = -math.inf

        if self.client is None or self.fault:
            return
        now = monotonic()
        ready = now - min(self.odom_time, self.scan_time, self.command_time) < TIMEOUT
        if ready:
            try:
                transform = self.buffer.lookup_transform("map", "odom", Time())
                age = (self.get_clock().now() - Time.from_msg(transform.header.stamp))
                frame, stamp = self.scan
                ready = (
                    -0.5 <= age.nanoseconds / 1e9 <= 0.5
                    and self.buffer.can_transform("odom", frame, stamp)
                )
            except TransformException:
                ready = False
        if not ready:
            self.command_time = -math.inf
        command = self.velocity if ready else (0.0, 0.0)
        if command == self.last_command == (0.0, 0.0):
            return
        try:
            vx, yaw = command
            check_rpc(self.client.SetVelocity(vx, 0.0, yaw, 0.18), "Velocidad Nav2")
            self.last_command = command
        except (OSError, RuntimeError) as error:
            self.fault = True
            self.get_logger().error(f"Control suspendido hasta reiniciar: {error}")
            self.stop()

    def stop(self):
        """Solicita velocidad cero por el SDK durante fallos y cierre."""
        if self.client is not None:
            try:
                check_rpc(self.client.SetVelocity(0.0, 0.0, 0.0, 0.18), "Parada")
            except (OSError, RuntimeError) as error:
                self.get_logger().error(str(error))


def main():
    rclpy.init()
    node = None
    try:
        node = G1Bridge()
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if node is not None:
            node.stop()
            node.reader.Close()
            node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
