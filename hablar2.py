"""Reproduce WAV con el flujo de g1_audio_client_play_wav.py del SDK de Unitree."""

import argparse
from pathlib import Path
import sys
import time
from uuid import uuid4
import wave

from g1_actions.common import check_rpc, initialize


APP_NAME = "mostla_g1_wav"
SAMPLE_RATE = 16000
FRAMES_PER_CHUNK = 3 * SAMPLE_RATE
CHUNK_INTERVAL = 1.0  # Cadencia de envío de wav.py en el ejemplo oficial.


def reproducir(client, ruta):
    with wave.open(str(ruta), "rb") as audio:
        formato = (audio.getnchannels(), audio.getsampwidth(), audio.getframerate())
        if formato != (1, 2, SAMPLE_RATE):
            raise ValueError(f"{ruta}: se requiere WAV PCM mono de 16 bits a 16000 Hz")
        pendientes = audio.getnframes()
        if pendientes == 0:
            raise ValueError(f"{ruta}: el WAV está vacío")

        stream_id = uuid4().hex
        iniciado = False
        fin_audio = 0.0
        try:
            while pendientes:
                frames = min(pendientes, FRAMES_PER_CHUNK)
                pcm = audio.readframes(frames)
                if len(pcm) != frames * 2:
                    raise ValueError(f"{ruta}: el WAV está incompleto")
                iniciado = True
                code, _ = client.PlayStream(APP_NAME, stream_id, pcm)
                check_rpc(code, f"Envío de {ruta} al G1")
                # El SDK puede aceptar nuevos bloques mientras reproduce los anteriores.
                fin_audio = max(fin_audio, time.monotonic()) + frames / SAMPLE_RATE
                pendientes -= frames
                if pendientes:
                    time.sleep(CHUNK_INTERVAL)
            # Espera el audio acumulado antes de cerrar, incluso en frases cortas.
            time.sleep(max(0.0, fin_audio - time.monotonic()))
        finally:
            if iniciado:
                client.PlayStop(APP_NAME)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interface", required=True, help="Interfaz Ethernet del G1, por ejemplo eno2")
    parser.add_argument("archivos", nargs="+", type=Path, help="WAV PCM mono de 16 bits a 16000 Hz")
    args = parser.parse_args()

    try:
        from unitree_sdk2py.g1.audio.g1_audio_client import AudioClient

        initialize(args.interface)
        client = AudioClient()
        client.SetTimeout(10.0)
        client.Init()
        for ruta in args.archivos:
            print(f"Enviando {ruta} a la bocina del G1...")
            reproducir(client, ruta)
        print("El SDK aceptó todos los bloques de audio.")
    except KeyboardInterrupt:
        return 130
    except (ImportError, OSError, EOFError, RuntimeError, ValueError, wave.Error) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
