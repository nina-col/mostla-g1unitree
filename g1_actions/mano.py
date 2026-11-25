"""Lectura de las manos Dex3-1 con el accionamiento desactivado."""

from contextlib import contextmanager
import json
import math

from .common import initialize


HAND_SIDES = ("left", "right")

# Límites de las posturas conservadas para reactivar el control más adelante.
# LIMITS = {
#     "left": [(-1.05, 1.05), (-0.724, 1.05), (0, 1.75),
#              (-1.57, 0), (-1.75, 0), (-1.57, 0), (-1.75, 0)],
#     "right": [(-1.05, 1.05), (-1.05, 0.742), (-1.75, 0),
#               (0, 1.57), (0, 1.75), (0, 1.57), (0, 1.75)],
# }


@contextmanager
def hand_state(side, low_frequency):
    """Selecciona rt o rt/lf según el canal de estado que use el firmware."""
    from unitree_sdk2py.core.channel import ChannelSubscriber
    from unitree_sdk2py.idl.unitree_hg.msg.dds_ import HandState_

    prefix = "rt/lf" if low_frequency else "rt"
    reader = ChannelSubscriber(f"{prefix}/dex3/{side}/state", HandState_)
    reader.Init()
    try:
        yield reader
    finally:
        reader.Close()


def read_joints(reader, timeout):
    state = reader.Read(timeout)
    if state is None or len(state.motor_state) < 7:
        raise RuntimeError("Sin estado válido de la mano Dex3-1")
    joints = [motor.q for motor in state.motor_state[:7]]
    if not all(math.isfinite(q) for q in joints):
        raise RuntimeError("Estado articular inválido")
    return joints


# Control de dedos desactivado temporalmente. Se conserva el código de
# agarre por postura para una futura calibración de las manos.
# @contextmanager
# def hand_publisher(side):
#     """Publica consignas Dex3 y solicita desactivar el control al cerrar."""
#     from unitree_sdk2py.core.channel import ChannelPublisher
#     from unitree_sdk2py.idl.default import unitree_hg_msg_dds__HandCmd_
#     from unitree_sdk2py.idl.unitree_hg.msg.dds_ import HandCmd_
#
#     publisher = ChannelPublisher(f"rt/dex3/{side}/cmd", HandCmd_)
#     publisher.Init()
#
#     def send(joints, active=True):
#         message = unitree_hg_msg_dds__HandCmd_()
#         for i, (motor, position) in enumerate(zip(message.motor_cmd, joints)):
#             motor.mode = i | (0x10 if active else 0x90)
#             motor.q = position
#             motor.dq = 0.0
#             motor.tau = 0.0
#             motor.kp = 0.5 if active else 0.0
#             motor.kd = 0.1 if active else 0.0
#         if not publisher.Write(message, 0.2):
#             raise RuntimeError(f"Falló el envío DDS a la mano {side}")
#
#     try:
#         yield send
#     finally:
#         try:
#             send([0.0] * 7, active=False)
#         finally:
#             publisher.Close()
#
#
# def move_hand(reader, send, side, target, hold):
#     """Interpola desde la posición medida y exige realimentación durante el movimiento."""
#     start = read_joints(reader, 1)
#     for position, (lower, upper) in zip(start, LIMITS[side]):
#         bounded(position, lower - 0.03, upper + 0.03)
#     duration = max(0.5, max(abs(a - b) for a, b in zip(start, target)) / 0.35)
#     if duration > 6:
#         raise RuntimeError("La postura inicial está demasiado lejos de la postura indicada")
#     began = time.monotonic()
#     while (elapsed := time.monotonic() - began) < duration + hold:
#         read_joints(reader, 0.3)
#         fraction = min(elapsed / duration, 1)
#         send([a + (b - a) * fraction for a, b in zip(start, target)])
#         time.sleep(0.02)
#
#
# def load_pose(path, side):
#     values = read_json(path)
#     if not isinstance(values, list) or len(values) != 7:
#         raise ValueError("La postura debe contener siete posiciones articulares en radianes")
#     return [bounded(q, *limits) for q, limits in zip(values, LIMITS[side])]


def inspect_hand(args):
    """Lee las articulaciones de la mano sin enviar consignas."""
    initialize(args.interface)
    with hand_state(args.side, args.low_frequency) as reader:
        print(json.dumps(read_joints(reader, 3)))
