"""Validación y ejecución de rutinas de marcha."""

import time

from .common import bounded, check_rpc, initialize, loco_client, read_json


def walk(args):
    """Valida la ruta completa antes de abrir el enlace de marcha."""
    rows = read_json(args.route)
    if not isinstance(rows, list) or not 1 <= len(rows) <= 12:
        raise ValueError("La ruta debe contener entre 1 y 12 tramos")
    steps = []
    for row in rows:
        vx = bounded(row["vx"], -0.15, 0.15)
        yaw = bounded(row["yaw"], -0.3, 0.3)
        seconds = bounded(row["seconds"], 0.2, 3)
        steps.append((vx, yaw, seconds))
        print(f"Avance {vx:+.2f} m/s, giro {yaw:+.2f} rad/s durante {seconds:.1f} s")
    if not args.execute:
        return
    input("Confirma espacio despejado, mando de parada a mano y G1 en modo marcha. Pulsa Enter: ")
    initialize(args.interface)
    client = loco_client()
    code, mode = client.GetFsmId()
    check_rpc(code, "Consulta del modo")
    print(f"Modo G1: {mode}")
    try:
        for vx, yaw, seconds in steps:
            deadline = time.monotonic() + seconds
            while (remaining := deadline - time.monotonic()) > 0:
                check_rpc(client.SetVelocity(vx, 0, yaw, min(0.35, remaining)), "Marcha")
                time.sleep(min(0.15, max(0, deadline - time.monotonic())))
            check_rpc(client.SetVelocity(0, 0, 0), "Parada entre tramos")
            time.sleep(0.5)
    finally:
        check_rpc(client.SetVelocity(0, 0, 0), "Parada final")
