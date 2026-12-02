"""Herramientas para un G1 EDU con manos Unitree Dex3-1."""

import argparse
import signal
import sys

from g1_actions.clasificacion import sort_object
from g1_actions.diagnostico import check_robot
from g1_actions.hablar import speak
from g1_actions.mano import HAND_SIDES, inspect_hand
from g1_actions.marcha import walk
from g1_actions.vision import detect


def add_dds(parser):
    parser.add_argument("--interface", required=True, help="Interfaz Ethernet del G1")


def add_hand(parser):
    parser.add_argument("--side", choices=HAND_SIDES, default="right")
    parser.add_argument("--low-frequency", action="store_true", help="Usa rt/lf/dex3/.../state")


def add_vision(parser):
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--image")
    source.add_argument("--camera-host")
    parser.add_argument("--camera-port", type=int,
                        help="Puerto ZMQ de color; si se omite, se descubre en TeleImager")
    parser.add_argument("--model", default="yolo26n.pt")
    parser.add_argument("--confidence", type=float, default=0.55)
    parser.add_argument("--categories")
    parser.add_argument("--roi", nargs=4, type=int, metavar=("X", "Y", "ANCHO", "ALTO"))
    parser.add_argument("--output", help="Guarda la imagen anotada")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    probe = commands.add_parser("diagnostico")
    add_dds(probe)
    add_hand(probe)
    probe.set_defaults(run=check_robot)

    route = commands.add_parser("ruta")
    route.add_argument("route")
    route.add_argument("--interface")
    route.add_argument("--execute", action="store_true")
    route.set_defaults(run=walk)

    hand = commands.add_parser("mano")
    add_dds(hand)
    add_hand(hand)
    hand.set_defaults(run=inspect_hand)

    vision = commands.add_parser("vision")
    add_vision(vision)
    vision.set_defaults(run=detect)

    sorting = commands.add_parser("clasificar")
    add_vision(sorting)
    sorting.set_defaults(run=sort_object)

    speech = commands.add_parser("hablar", help="Pronuncia texto con el altavoz del G1")
    add_dds(speech)
    speech.add_argument("--speaker", type=int, choices=(0, 1), default=1,
                        help="Voz SDK: 0 chino, 1 inglés (predeterminada)")
    speech.add_argument("text", nargs="+", help="Texto que pronunciará el G1")
    speech.set_defaults(run=speak)

    args = parser.parse_args()
    if getattr(args, "execute", False) and not args.interface:
        parser.error("--execute requiere --interface")

    def interrupt(signum, frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, interrupt)
    try:
        args.run(args)
    except KeyboardInterrupt:
        return 130
    except (ImportError, ValueError, TypeError, KeyError, RuntimeError, OSError, EOFError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
