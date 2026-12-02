# Unitree G1 EDU · visión, manos y marcha

Este prototipo usa Unitree SDK2 para la marcha y las manos **Dex3-1**, TeleImager para una captura de la cámara de cabeza y YOLO para detectar objetos. Las manos se usan con los dedos fijos. El programa puede leer su estado y clasificar objetos por visión. La rutina de marcha es independiente y sigue tiempos programados en un espacio despejado.

## Instalación

En una computadora Ubuntu con Python 3.10 o posterior, conectada al G1 por la red del robot, sigue la configuración de Ethernet y Cyclone DDS del [SDK oficial](https://github.com/unitreerobotics/unitree_sdk2_python). Instala las dependencias en el mismo entorno:

```bash
python -m pip install 'git+https://github.com/unitreerobotics/unitree_sdk2_python.git'
python -m pip install ultralytics 'teleimager>=2.1,<3'
```

Para visión en vivo, configura el [servidor TeleImager](https://github.com/unitreerobotics/teleimager) en la computadora que tiene conectada la cámara del G1. Habilita `enable_color_zmq` para `head_camera` y anota la IP y el puerto de color. El cliente requiere libjpeg-turbo 3.0 o posterior. Con una foto local puedes probar la detección sin el robot. La primera ejecución descarga los pesos de YOLO si no están disponibles localmente. Puedes pasar un archivo de pesos con `--model`.

## Diagnóstico y visión

Reemplaza `enp2s0` y `192.168.123.164` por los valores de tu instalación.

```bash
python g1.py diagnostico --interface enp2s0
python g1.py vision --image mesa.jpg --categories config/categorias.json --output deteccion.jpg
python g1.py vision --camera-host 192.168.123.164 --categories config/categorias.json --output deteccion.jpg
```

El diagnóstico consulta el servicio de marcha y lee el estado DDS de ambas manos sin enviar órdenes de movimiento. Si falla únicamente el estado de las manos, repite con `--low-frequency`. La visión devuelve un JSON con clase, categoría, confianza y caja en píxeles. `--roi X Y ANCHO ALTO` recorta la imagen a la estación de trabajo. Si se usa, las coordenadas de las cajas son relativas al recorte.

## Voz

El comando `hablar` usa el servicio de audio integrado del G1 a través de Unitree SDK2. Requiere que el G1 esté conectado por DDS y que la interfaz indicada sea la Ethernet del robot:

```bash
python g1.py hablar --interface enp2s0 "Hola, soy el robot G1"
```

El SDK oficial ofrece `--speaker 0` para chino y `--speaker 1` para inglés; se usa inglés por defecto. El envío del texto confirma que el servicio aceptó la solicitud, pero no detecta por sí solo si el altavoz está audible.

## Clasificación por visión

Coloca un solo objeto en la región de inspección. Ajusta `--roi` a tu imagen y presenta el objeto al robot. El programa muestra la categoría y la bandeja correspondiente. El control de los dedos está desactivado. El comando `mano` solo lee el estado DDS.

```bash
python g1.py clasificar --camera-host 192.168.123.164 --roi 160 120 300 240 \
  --categories config/categorias.json
```

## Marcha programada

```bash
python g1.py ruta config/ruta.json
python g1.py ruta config/ruta.json --interface enp2s0 --execute
```

La primera orden muestra la ruta. La segunda pide confirmación y envía al servicio de marcha del G1 un avance, un giro y otro avance, con parada entre tramos. Coloca el robot en modo marcha con el mando, despeja todo el recorrido y mantén el mando de parada a mano. La ruta usa tiempos y velocidades, por lo que la posición final puede variar. Carece de mapa, localización y evasión de obstáculos. El código envía órdenes de corta duración e intenta enviar velocidad cero al salir. Mantén la supervisión física durante el movimiento.

## Navegación con mapa

La [guía de navegación](navigation/README.md) explica cómo generar el mapa con SLAM Toolbox, localizar al G1 con AMCL y seguir destinos con Nav2 y Collision Monitor. Este modo usa ROS 2 Humble y requiere una nube LiDAR con TF calibrado.

## Código por acción

Sigue ejecutando los comandos desde `g1.py`. Cada módulo contiene la lógica de una acción:

| Archivo | Qué ajustar ahí |
| --- | --- |
| [diagnostico.py](g1_actions/diagnostico.py) | Comprobaciones de conexión con el cuerpo, locomoción y manos. |
| [mano.py](g1_actions/mano.py) | Lectura de articulaciones y código comentado para un futuro control de dedos. |
| [vision.py](g1_actions/vision.py) | Captura desde TeleImager y detección con YOLO. |
| [clasificacion.py](g1_actions/clasificacion.py) | Criterios para aceptar un objeto e indicar su bandeja. Las categorías se ajustan en `config/categorias.json`. |
| [marcha.py](g1_actions/marcha.py) | Ejecución de tramos temporizados. La rutina se ajusta en `config/ruta.json`. |
| [hablar.py](g1_actions/hablar.py) | Síntesis de voz en el altavoz integrado mediante el servicio de audio del G1. |
| [common.py](g1_actions/common.py) | Conexión compartida con el SDK y validación de parámetros. |
| [navigation/](navigation/README.md) | Mapeo, localización, evasión de obstáculos y destinos por nombre. |
