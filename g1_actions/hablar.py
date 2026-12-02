"""Síntesis de voz en el altavoz integrado del Unitree G1."""

from .common import check_rpc, initialize


def speak(args):
    """Envía texto al servicio de audio del G1 mediante Unitree SDK2."""
    from unitree_sdk2py.g1.audio.g1_audio_client import AudioClient

    text = " ".join(args.text).strip()
    if not text:
        raise ValueError("Escribe el texto que debe pronunciar el G1")

    initialize(args.interface)
    client = AudioClient()
    client.SetTimeout(10.0)
    client.Init()

    # El cliente Python oficial actualiza tts_index con += self.tts_index,
    # lo que deja el índice en cero si se usa tal cual. Sembrarlo evita ese caso.
    client.tts_index = 1
    check_rpc(client.TtsMaker(text, args.speaker), "Síntesis de voz del G1")
    print("Solicitud de voz aceptada por el G1")
