"""Clasificación de un objeto por visión e indicación de su bandeja."""

from .vision import detect


def sort_object(args):
    """Identifica un objeto y muestra la bandeja correspondiente."""
    detections = detect(args)
    if len(detections) != 1 or detections[0]["categoria"] == "sin categoría":
        raise RuntimeError("Coloca un solo objeto con categoría conocida en la región de inspección")
    category = detections[0]["categoria"]
    print(f"Bandeja indicada: {category}")
    # Ciclo de agarre desactivado. Por ahora solo se indica la bandeja.
    # grip = load_pose(args.grip, args.side)
    # opened = load_pose(args.open_pose, args.side)
    # input("Confirma robot estacionario y mano posicionada para tomar el objeto. Pulsa Enter: ")
    # initialize(args.interface)
    # with hand_state(args.side, args.low_frequency) as reader:
    #     read_joints(reader, 3)
    #     input(f"Prepara la bandeja {category}. El agarre se mantiene hasta 5 s tras cerrar. Enter para iniciar: ")
    #     with hand_publisher(args.side) as send:
    #         move_hand(reader, send, args.side, grip, 5)
    #         move_hand(reader, send, args.side, opened, 0.5)
