"""Validación de parámetros y conexión compartida con Unitree SDK2."""

import json
from pathlib import Path


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def bounded(value, lower, upper):
    if type(value) not in (int, float) or not lower <= value <= upper:
        raise ValueError(f"Se esperaba un número entre {lower} y {upper}: {value!r}")
    return float(value)


def initialize(interface):
    """Vincula SDK2 a la interfaz de --interface en el dominio DDS 0."""
    from unitree_sdk2py.core.channel import ChannelFactoryInitialize

    ChannelFactoryInitialize(0, interface)


def check_rpc(code, action):
    if code != 0:
        raise RuntimeError(f"{action}: el SDK devolvió {code}")


def loco_client():
    from unitree_sdk2py.g1.loco.g1_loco_client import LocoClient

    client = LocoClient()
    client.SetTimeout(0.5)
    client.Init()
    return client
