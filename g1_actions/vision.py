"""Captura de imágenes y detección de objetos."""

import json
import time

from .common import bounded, read_json


def camera_image(args):
    """Lee una foto o conecta al host y puerto de color de TeleImager."""
    import cv2

    if args.image:
        frame = cv2.imread(args.image)
        if frame is None:
            raise ValueError(f"No se pudo leer la imagen {args.image}")
        return frame

    from teleimager.client import TeleImageClient

    color_port = args.camera_port
    if color_port is None:
        cameras, _ = TeleImageClient.scan(server_host=args.camera_host)
        config = cameras.get("head_camera")
        if not config or not config.get("enable_color_zmq"):
            raise RuntimeError(
                "TeleImager no anuncia head_camera con enable_color_zmq activo; "
                "revisa la configuración del servidor"
            )
        color_port = config.get("color_zmq_port")
        if not isinstance(color_port, int):
            raise RuntimeError("TeleImager no publicó un color_zmq_port válido para head_camera")

    camera = TeleImageClient(
        "head_camera",
        server_host=args.camera_host,
        color_port=color_port,
        request_bgr=True,
    )
    try:
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            frame = camera.get_frame().bgr
            if frame is not None:
                return frame
            time.sleep(0.05)
        raise RuntimeError("Sin imagen de la cámara en 5 segundos")
    finally:
        camera.close()


def detect(args):
    """Aplica detección, recorte y traducción de clases a categorías."""
    from ultralytics import YOLO

    confidence = bounded(args.confidence, 0.01, 1)
    categories = read_json(args.categories) if args.categories else {}
    if not isinstance(categories, dict) or not all(isinstance(v, str) for v in categories.values()):
        raise ValueError("Las categorías deben ser un objeto JSON de clase a categoría")
    frame = camera_image(args)
    if args.roi:
        x, y, width, height = args.roi
        image_height, image_width = frame.shape[:2]
        if min(x, y) < 0 or min(width, height) <= 0 or x + width > image_width or y + height > image_height:
            raise ValueError("La región indicada está fuera de la imagen")
        frame = frame[y:y + height, x:x + width]

    result = YOLO(args.model).predict(frame, conf=confidence, verbose=False)[0]
    if result.boxes is None:
        raise ValueError("Se requiere un modelo YOLO de detección de objetos")
    detections = []
    for box in result.boxes:
        label = result.names[int(box.cls.item())]
        detections.append({
            "clase": label,
            "categoria": categories.get(label, "sin categoría"),
            "confianza": round(box.conf.item(), 3),
            "caja_xyxy": [round(n) for n in box.xyxy[0].tolist()],
        })
    if args.output:
        import cv2

        if not cv2.imwrite(args.output, result.plot()):
            raise RuntimeError(f"No se pudo guardar {args.output}")
    print(json.dumps(detections, ensure_ascii=False, indent=2))
    return detections
