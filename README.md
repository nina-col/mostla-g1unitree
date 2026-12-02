# Unitree G1 EDU · visión, manos y marcha

Este prototipo usa Unitree SDK2 para la marcha y las manos **Dex3-1**, TeleImager para una captura de la cámara de cabeza y YOLO para detectar objetos. Las manos se usan con los dedos fijos. El programa puede leer su estado y clasificar objetos por visión. La rutina de marcha es independiente y sigue tiempos programados en un espacio despejado.

## Instalación

En una computadora Ubuntu con Python 3.10 o posterior, conectada al G1 por Ethernet, instala las dependencias en un entorno Python. El SDK2 debe poder importar sus bibliotecas Cyclone DDS del sistema; sigue también la instalación indicada por el [SDK oficial](https://github.com/unitreerobotics/unitree_sdk2_python).

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install 'git+https://github.com/unitreerobotics/unitree_sdk2_python.git'
python -m pip install ultralytics 'teleimager>=2.1,<3'
```

Activa el entorno en cada terminal antes de ejecutar los comandos. Para visión en vivo, configura y arranca el [servidor TeleImager](https://github.com/unitreerobotics/teleimager) en el equipo que recibe la cámara. Debe anunciar `head_camera` con `enable_color_zmq: true` y ser accesible desde esta computadora. La aplicación descubre el puerto de color desde la configuración del servidor; `--camera-port` permite forzar el puerto si hace falta. El cliente requiere libjpeg-turbo 3.0 o posterior. La primera ejecución puede descargar los pesos YOLO `yolo26n.pt`; también se puede indicar un archivo local con `--model`.

## Prueba en el robot

Haz estos pasos desde una computadora Linux conectada al puerto Ethernet del G1. No ejecutes pruebas de marcha en esta secuencia: diagnóstico, voz y cámara no envían órdenes de movimiento.

1. **Identifica la interfaz conectada al robot y su dirección.** Sustituye `enp2s0` por el nombre real que aparece en `ip -br addr`. Configura una IPv4 libre en la misma subred indicada para tu G1 (Unitree suele mostrar `192.168.123.99/24` como ejemplo de PC; confirma la red de tu unidad).

   ```bash
   ip -br addr
   ip route
   ```

2. **Comprueba el enlace de red y el CLI.** Activa el entorno Python donde instalaste SDK2 y las dependencias. La opción de ayuda no necesita conexión al robot.

   ```bash
   source .venv/bin/activate  # omite o ajusta si no usas este entorno
   python g1.py --help
   ping -c 3 IP_DEL_ROBOT
   ```

3. **Comprueba DDS sin mover el robot.** Usa el modo seguro/estacionario que indique Unitree. Esta consulta no manda velocidades.

   ```bash
   python g1.py diagnostico --interface enp2s0
   ```

   Debe recibir `rt/lowstate`, consultar el modo de locomoción y leer ambos estados de mano. Si el cuerpo responde pero las manos no, prueba `--low-frequency`. Si no hay respuesta DDS, verifica interfaz, IPv4, dominio DDS 0 y que el G1 está encendido y en la red correcta. Las manos pueden no estar disponibles si la unidad no tiene Dex3-1.

4. **Prueba el altavoz integrado.** Empieza con una frase corta, con el G1 quieto y volumen moderado:

   ```bash
   python g1.py hablar --interface enp2s0 "Hola, soy el robot G1"
   ```

   El mensaje `Solicitud de voz aceptada` significa que el servicio RPC aceptó la petición. Confirma que el altavoz se oye. El índice `--speaker` del SDK oficial ofrece `0` (chino) y `1` (inglés); no ofrece selección de voz en español. El texto español puede pronunciarse con acento/soporte limitado según firmware. La función actual es texto a voz: no graba preguntas ni genera conversación.

5. **Prueba visión primero con una imagen local.** Esto comprueba YOLO y el formato de salida sin depender de la cámara ni de DDS:

   ```bash
   python g1.py vision --image mesa.jpg --categories config/categorias.json --output deteccion.jpg
   ```

6. **Prueba la cámara en vivo.** Arranca TeleImager, confirma en su salida que `head_camera` tiene color ZMQ habilitado y ejecuta desde la computadora cliente. `CAMERA_HOST` es la IP del equipo donde corre TeleImager, que puede ser distinta de la IP del robot:

   ```bash
   python g1.py vision --camera-host CAMERA_HOST --categories config/categorias.json --output deteccion.jpg
   ```

   Si la cámara no conecta, revisa que la computadora cliente llega al host, que el puerto de configuración `60000` y el puerto ZMQ de color estén permitidos por la red/firewall, y que el servidor anuncia exactamente `head_camera`. Si conoces el puerto de color, prueba `--camera-port PUERTO`. YOLO requiere internet la primera vez si el peso `yolo26n.pt` no está ya en caché; para redes sin internet, descarga el peso por adelantado y pásalo con `--model /ruta/al/modelo.pt`.

7. **Prueba clasificación** solo después de validar la captura, centrando un objeto incluido en `config/categorias.json` dentro de la imagen:

   ```bash
   python g1.py clasificar --camera-host CAMERA_HOST --roi 160 120 300 240 --categories config/categorias.json
   ```

   Ajusta el ROI a la resolución y ubicación reales del objeto. La clasificación actual informa la bandeja; no mueve manos ni marcha.

## Diagnóstico y visión

Reemplaza `enp2s0` y `192.168.123.164` por los valores de tu instalación.

```bash
python g1.py diagnostico --interface enp2s0
python g1.py vision --image mesa.jpg --categories config/categorias.json --output deteccion.jpg
python g1.py vision --camera-host 192.168.123.164 --categories config/categorias.json --output deteccion.jpg
```

El diagnóstico consulta el servicio de marcha y lee el estado DDS de ambas manos sin enviar órdenes de movimiento. Si falla únicamente el estado de las manos, repite con `--low-frequency`. La visión devuelve un JSON con clase, categoría, confianza y caja en píxeles. `--roi X Y ANCHO ALTO` recorta la imagen a la estación de trabajo. Si se usa, las coordenadas de las cajas son relativas al recorte.

## Voz

El comando `hablar` usa el servicio de síntesis de audio integrado del G1 a través de Unitree SDK2. Requiere que el G1 esté conectado por DDS y que la interfaz indicada sea la Ethernet del robot:

```bash
python g1.py hablar --interface enp2s0 "Hola, soy el robot G1"
```

El SDK oficial ofrece `--speaker 0` para chino y `--speaker 1` para inglés; se usa inglés por defecto. El SDK no ofrece selección de español. El envío confirma que el servicio aceptó la solicitud, pero no detecta por sí solo si el altavoz está audible. Esta acción habla texto suministrado por línea de comandos; no implementa reconocimiento de voz ni conversación.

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
