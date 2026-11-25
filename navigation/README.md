# Navegación del G1 EDU

El flujo usa ROS 2 Humble en Ubuntu 22.04. Trae dos modos. `map` habilita SLAM Toolbox mientras conduces con el mando. `navigate` carga el mapa, localiza con AMCL y permite probar Nav2 en RViz. Los dos modos arrancan con la salida de marcha por SDK deshabilitada.

## Dónde configurar tu conexión

| Dato | Dónde configurarlo |
| --- | --- |
| Interfaz Ethernet y dirección del PC | En Ubuntu asigna una IPv4 libre en la subred indicada para tu robot. Unitree muestra `192.168.123.99/24` como ejemplo. Identifica la interfaz con `ip -br link` y confirma la dirección con `ip -br addr`. |
| Interfaz del SDK Unitree | Pasa el nombre de la interfaz a `--interface` en `g1.py` y a `interface:=` en el launch. Ambos deben apuntar al puerto Ethernet conectado al robot. |
| Interfaz de ROS 2 | Configura `CYCLONEDDS_URI` en la terminal de ROS 2. Usa aquí la misma interfaz y el dominio DDS del enlace. |
| IP y puerto de cámara | Pasa `--camera-host` y `--camera-port` a `g1.py vision` o `clasificar`. Copia la IP del equipo que sirve TeleImager y su `color_zmq_port`. |
| LiDAR, odometría y banda de alturas | Usa `cloud_topic:=`, `odom_topic:=`, `scan_frame:=`, `min_height:=` y `max_height:=` en el launch. Los valores iniciales están en `g1_nav.launch.py`. |
| Transformaciones del LiDAR | Agrega la geometría medida al URDF o al lanzamiento de TF de tu robot. Usa el `header.frame_id` que realmente publica la nube. |
| Tamaño y distancias de parada | Ajusta `robot_radius` en ambos mapas de costos y `stop_zone` y `slow_zone` en `nav2.yaml` después de medir el robot. |

Fuente para la red Ethernet y Cyclone DDS. [Unitree ROS 2](https://github.com/unitreerobotics/unitree_ros2#connect-to-unitree-robot)

Configura primero la IP en Ubuntu con la red del G1 confirmada. Luego sustituye `enp2s0` por tu interfaz en este bloque y úsalo en cada terminal ROS de esta prueba:

```bash
source /opt/ros/humble/setup.bash
export G1_IFACE=enp2s0
export ROS_DOMAIN_ID=0 RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
export CYCLONEDDS_URI="<CycloneDDS><Domain><General><Interfaces><NetworkInterface name=\"$G1_IFACE\" /></Interfaces></General></Domain></CycloneDDS>"

ip -br addr show dev "$G1_IFACE"
python3 g1.py diagnostico --interface "$G1_IFACE"
ros2 daemon stop
ros2 topic list -t
```

`diagnostico` comprueba el enlace DDS con el cuerpo, el servicio de locomoción y ambas manos. Si el cuerpo responde y las manos no, repite con `--low-frequency`. Si el SDK responde pero ROS 2 no ve la nube, revisa la configuración de Cyclone DDS de la terminal y confirma que el firmware o el driver publica el tópico. Si ROS 2 ve la nube pero falta `/scan`, comprueba primero su marco, la cadena TF y los relojes. Si solo falla la visión, comprueba que TeleImager está sirviendo la cámara en el host y puerto indicados.

## Preparar el LiDAR y la odometría

Instala el [SDK2 Python](../README.md) en el mismo entorno de Python que carga ROS 2. Instala los paquetes ROS y activa el entorno en cada terminal:

```bash
sudo apt install ros-humble-nav2-collision-monitor ros-humble-nav2-bringup ros-humble-navigation2 ros-humble-slam-toolbox \
  ros-humble-pointcloud-to-laserscan ros-humble-rmw-cyclonedds-cpp ros-humble-rviz2
source /opt/ros/humble/setup.bash
export ROS_DOMAIN_ID=0 RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
ros2 topic list -t
ros2 topic hz /utlidar/cloud_livox_mid360
```

Esa nube es el valor inicial de `cloud_topic`. El launch acepta otro tópico `sensor_msgs/msg/PointCloud2`. Configura Cyclone DDS para descubrir por Ethernet el tópico del robot o publica una nube ROS equivalente con el driver de tu LiDAR. Revisa el tipo, la frecuencia, el `header.frame_id` y que el reloj de la nube sea compatible con el del host. Usa `interface:=` para la interfaz del SDK y `odom_topic:=` si el firmware publica `SportModeState_` con otro nombre.

Antes de arrancar el escaneo, aporta a TF las extrínsecas de tu montaje. El puente publica `odom → base_link` como pose plana, con origen en el suelo bajo el robot. Comprueba en RViz que el avance, el giro y los ejes siguen esa convención. Desde `base_link` debe existir una cadena al marco real de la nube y al marco `g1_laser_level`. Este último comparte el origen físico del LiDAR y tiene X hacia delante y Z hacia arriba en la postura de referencia. Publícalos mediante el modelo del robot o mediante `tf2_ros static_transform_publisher` con las medidas de tu montaje. Si el sensor cambia de orientación respecto de la base al caminar, usa transformaciones dinámicas sincronizadas o estabiliza la nube antes de proyectarla. Evita publicar dos padres para el mismo marco.

`min_height` y `max_height` son metros relativos al marco nivelado. Ajusta la banda para excluir el suelo y conservar obstáculos bajos. Los valores iniciales, el radio del robot y las zonas del monitor son valores de puesta en marcha. Mide la cobertura, la envolvente durante un giro y la distancia de parada. Si el LiDAR deja partes de la ruta fuera de cobertura, instala un sensor que cubra esa zona antes de habilitar el movimiento autónomo.

## Mapa

Desde la raíz del repositorio, sustituye `enp2s0` por tu interfaz:

```bash
ros2 launch ./navigation/g1_nav.launch.py interface:=enp2s0 mode:=map
```

En otra terminal abre `rviz2`, fija `map` como marco fijo y añade las vistas TF, LaserScan `/scan` y Map `/map`. Comprueba primero que `/odom` y `/scan` tienen datos. Recorre la habitación despacio con el mando y comprueba que las paredes se superponen al volver al inicio. Si el mapa se desplaza o el piso aparece como pared, corrige extrínsecas, tiempos y compensación de balanceo antes de guardar. Guarda el mapa cuando el recorrido de vuelta sea consistente:

```bash
ros2 run nav2_map_server map_saver_cli -f "$PWD/habitacion"
```

Esto crea `habitacion.yaml` y la imagen de ocupación asociada. Conserva ambos archivos juntos.

## Localización, destinos y evasión

Detén el launch de mapeo y arranca Nav2:

```bash
ros2 launch ./navigation/g1_nav.launch.py interface:=enp2s0 mode:=navigate map:="$PWD/habitacion.yaml"
```

En RViz indica la pose inicial con **2D Pose Estimate**. Comprueba que el escaneo coincide con el mapa y que AMCL sigue al robot cuando lo conduces con el mando. Con el robot en una ubicación confirmada, guarda su pose con un nombre. Repite para cada ubicación con el mismo mapa:

```bash
python3 navigation/destinos.py guardar inicio --file habitacion-destinos.json
python3 navigation/destinos.py guardar mesa --file habitacion-destinos.json
python3 navigation/destinos.py guardar bandejas --file habitacion-destinos.json
```

Los mapas de obstáculos de Nav2 reciben `/scan`. En Humble, el suavizador recibe `/cmd_vel_nav` y publica en `/cmd_vel`. Las maniobras de recuperación también entran por `/cmd_vel`. El launch arranca Collision Monitor por separado para filtrar ese tópico y publicar en `/g1/nav_vel`. Comprueba con `ros2 topic info -v /g1/nav_vel` que **Collision Monitor** es el único publicador. El puente recibe solamente esa salida y comprueba que hay escaneo válido, odometría y localización recientes. Si falta alguno de esos datos o dejan de llegar órdenes, pide velocidad cero. Nav2 puede recalcular la ruta y Collision Monitor puede reducir la velocidad o pedir parada si detecta puntos dentro de sus zonas. Ambos dependen de los datos que recibe el LiDAR.

Valida en RViz la ruta y las zonas `/g1/slow_zone` y `/g1/stop_zone` con el accionamiento deshabilitado. Después ajusta las distancias en `nav2.yaml` según las mediciones de tu G1. Para una prueba física, despeja el trayecto, pon el robot en modo marcha, mantén el mando de parada a mano y reinicia el launch anterior añadiendo `execute:=true`. Vuelve a indicar la pose inicial si es necesario. Envía un destino cercano:

```bash
python3 navigation/destinos.py ir mesa --file habitacion-destinos.json
```

Usa un controlador de marcha a la vez. Termina la navegación y verifica que el robot está detenido antes de presentar un objeto para clasificarlo con la cámara.
