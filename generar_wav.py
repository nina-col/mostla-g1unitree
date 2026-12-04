"""Genera un WAV en español compatible con el reproductor del Unitree G1."""

import argparse
import asyncio
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import wave


async def generar_wav(texto, salida, voz="es-MX-DaliaNeural"):
    from aiohttp import ClientError
    from edge_tts import Communicate
    from edge_tts.exceptions import EdgeTTSException

    if not texto.strip():
        raise ValueError("Escribe una frase para generar el audio.")
    salida = Path(salida).expanduser().resolve()
    if salida.suffix.lower() != ".wav":
        raise ValueError("El archivo de salida debe terminar en .wav.")
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise RuntimeError("Instala FFmpeg con sudo apt install ffmpeg.")

    with TemporaryDirectory(prefix=".tts-", dir=salida.parent) as carpeta:
        mp3 = Path(carpeta) / "voz.mp3"
        wav = Path(carpeta) / "voz.wav"
        try:
            await asyncio.wait_for(Communicate(texto.strip(), voz).save(str(mp3)), timeout=60)
        except (asyncio.TimeoutError, ClientError, EdgeTTSException) as error:
            raise RuntimeError(f"No se pudo generar la voz: {error or type(error).__name__}") from error

        subprocess.run(
            [ffmpeg, "-nostdin", "-loglevel", "error", "-i", str(mp3),
             "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(wav)],
            check=True,
        )
        with wave.open(str(wav), "rb") as archivo:
            formato = (archivo.getnchannels(), archivo.getsampwidth(), archivo.getframerate())
            if formato != (1, 2, 16000) or not archivo.getnframes():
                raise RuntimeError("FFmpeg no produjo audio PCM mono de 16 bits a 16 kHz.")
        wav.replace(salida)
    return salida


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("texto", help="Frase que se convertirá a voz")
    parser.add_argument("--salida", default="respuesta.wav")
    parser.add_argument("--voz", default="es-MX-DaliaNeural")
    args = parser.parse_args()
    try:
        salida = asyncio.run(generar_wav(args.texto, args.salida, args.voz))
    except ModuleNotFoundError as error:
        print(f"Error: {error}. Instala Edge TTS con python -m pip install edge-tts.", file=sys.stderr)
        return 1
    except (OSError, ValueError, RuntimeError, wave.Error, subprocess.CalledProcessError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(f"Guardado: {salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
