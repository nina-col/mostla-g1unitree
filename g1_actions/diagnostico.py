"""Diagnóstico de conexión con el G1 y sus manos."""

from contextlib import ExitStack

from .common import check_rpc, initialize, loco_client
from .mano import HAND_SIDES, hand_state, read_joints


def check_robot(args):
    """Comprueba recepción DDS y consulta locomoción sin ordenar movimiento."""
    from unitree_sdk2py.core.channel import ChannelSubscriber
    from unitree_sdk2py.idl.unitree_hg.msg.dds_ import LowState_

    initialize(args.interface)
    with ExitStack() as stack:
        state = ChannelSubscriber("rt/lowstate", LowState_)
        state.Init()
        stack.callback(state.Close)
        if state.Read(3) is None:
            raise RuntimeError("Sin mensajes en rt/lowstate")
        print("rt/lowstate recibido")
        client = loco_client()
        code, mode = client.GetFsmId()
        check_rpc(code, "Consulta del modo")
        print(f"Modo G1: {mode}")
        for side in HAND_SIDES:
            with hand_state(side, args.low_frequency) as reader:
                print(f"{side}: {read_joints(reader, 3)}")
