# Cooper - Carrito Evasor de Obstáculos - RAS

![ROS 2 Jazzy](https://img.shields.io/badge/ROS%202-Jazzy-22314E)
![PlatformIO](https://img.shields.io/badge/PlatformIO-ESP32-FF7F00)
![Python](https://img.shields.io/badge/Python-3-3776AB)
![micro:bit v2.21](https://img.shields.io/badge/BBC%20micro%3Abit-v2.21-00ED00)

## Descripción

**Cooper** es un robot diferencial evasor de obstáculos basado en la **Opción A (*Differential Drive Robot with Ultrasonic Sensor*)** del proyecto Junior 1 de RAS.  
Utiliza una **ESP32** programada con **PlatformIO** conectada por **Wi-Fi (sockets TCP)** a nodos de **ROS 2 Jazzy**, con control de motores DC mediante un puente H **L298N** y detección frontal de obstáculos usando un sensor ultrasónico **HC-SR04**.

### Funcionalidades principales
- **Control manual por ROS 2 (`/robot_cmd`):** comandos `forward`, `backward`, `left`, `right`, `stop`, además de ajuste en vivo de velocidad (`speed:<80-255>`) y umbral (`threshold:<5-150>`).
- **Parada automática independiente en la ESP32:** monitorea el HC-SR04 cada `60 ms` de forma no bloqueante (`millis()`), filtra ruido con 2 lecturas consecutivas + histéresis, detiene los motores al detectar obstáculo (`≤ 20 cm`) y bloquea nuevos `forward` mientras permite retroceder o girar.
- **Modo de evasión autónoma opcional (`/cooper/autonomous`):** máquina de estados en ROS 2 (`obstacle_avoider`) que se activa o desactiva en vivo mediante `std_srvs/srv/SetBool`.
- **Parada de emergencia (`/robot/stop`):** servicio `std_srvs/srv/Trigger` con nodo cliente `stop_client`.
- **Reconexión automática TCP:** `wifi_bridge` se reconecta automáticamente si la ESP32 se reinicia o se enciende después de ROS 2.
- **Alarma clásica de reversa (`reverse_alarm`):** nodo desacoplado suscrito a `/robot_cmd` que reproduce el clásico pitido de reversa (`pip, pip, pip`) desde el computador al retroceder (`backward` / tecla `S`).
- **Módulo independiente (`BBC micro:bit v2.21`):** farolas automáticas `5×5` por sensor de luz, detector de volcamiento (acelerómetro) y fanfarria de victoria táctil en el logo dorado para cerrar la presentación.

---

## Hardware y Conexiones

### Componentes
- **ESP32 DevKit** + placa de expansión (`S / V / G`, jumper en `5V`)
- **Driver Puente H L298N** (con jumpers `ENA` y `ENB` instalados)
- **2× Motores DC amarillos (TT)** en configuración diferencial
- **Sensor ultrasónico HC-SR04**
- **Regulador Step-Down LM2596** calibrado a `5.0 V` + baterías `3×18650` con **GND común**
- **BBC micro:bit v2.21** + portapilas independiente `2×AAA` (`3 V`) para el módulo frontal de farolas, volcamiento y fanfarria

### Diagrama de cableado

![Diagrama de Conexiones](media/wiring_diagram.png)

### Tabla de pines (`firmware/src/main.cpp`)

| Componente | Pin | Color de cable | GPIO ESP32 | Función |
| :--- | :--- | :--- | :---: | :--- |
| **L298N** | `IN1` | Amarillo | `D18` (GPIO 18) | Motor derecho (`OUT1/OUT2`) |
| **L298N** | `IN2` | Naranja | `D19` (GPIO 19) | Motor derecho (`OUT1/OUT2`) |
| **L298N** | `IN3` | Rojo | `D21` (GPIO 21) | Motor izquierdo (`OUT3/OUT4`) |
| **L298N** | `IN4` | Café | `D22` (GPIO 22) | Motor izquierdo (`OUT3/OUT4`) |
| **L298N** | `ENA` / `ENB` | — | Jumpers colocados | Habilitados (PWM en `IN1–IN4`) |
| **HC-SR04** | `TRIG` | Morado | `D26` (GPIO 26) | Pulso de disparo (`10 µs`) |
| **HC-SR04** | `ECHO` | Azul | `D27` (GPIO 27) | Lectura de eco |
| **ESP32** | `LED_PIN` | — | `GPIO 2` | Fijo: despejado · Parpadeo: obstáculo |

> **Precaución:** desconecta las baterías (o el cable `5 V` del LM2596) antes de conectar el cable USB de la ESP32 al computador.

---

## Estructura del Repositorio

```text
Cooper-Proyecto-RAS/
├── README.md
├── .gitignore
├── firmware/
│   ├── platformio.ini
│   ├── include/
│   │   └── secrets.h.example
│   └── src/
│       └── main.cpp
├── ros2_ws/
│   └── src/
│       └── cooper_pkg/
│           ├── package.xml
│           ├── setup.py
│           ├── setup.cfg
│           ├── resource/
│           │   └── cooper_pkg
│           ├── launch/
│           │   └── cooper.launch.py
│           └── cooper_pkg/
│               ├── __init__.py
│               ├── wifi_transmitter.py
│               ├── wifi_receiver.py
│               ├── wifi_bridge.py
│               ├── stop_client.py
│               ├── teleop_keyboard.py
│               ├── obstacle_avoider.py
│               └── reverse_alarm.py
├── microbit/
│   ├── README.md
│   └── main.py
└── media/
    └── wiring_diagram.png
```

---

## Prerrequisitos de Software

- **Ubuntu 24.04** con **ROS 2 Jazzy** (`/opt/ros/jazzy`)
- **PlatformIO** (extensión de VS Code o CLI `pio`)
- **Pygame** (`pip install pygame`) para la ventana de control `WASD` en tiempo real *(opcional; si no está instalado usa modo terminal)*
- Red **Wi-Fi 2.4 GHz** compartida entre el computador y la ESP32

---

## Configuración Inicial y Firmware (PlatformIO)

1. Clona el repositorio:
   ```bash
   git clone https://github.com/BrocoByte/Proyecto-RAS-Javeriana.git
   cd Proyecto-RAS-Javeriana
   ```
2. Crea `firmware/include/secrets.h` a partir de la plantilla (está ignorado en `.gitignore`):
   ```bash
   cp firmware/include/secrets.h.example firmware/include/secrets.h
   ```
   Edita `firmware/include/secrets.h` con tu `ssid` y `password` (red 2.4 GHz).
3. Compila y sube el firmware:
   ```bash
   cd firmware
   pio run --target upload
   ```
4. Abre el monitor serie (`115200` baudios) para consultar la IP de la ESP32:
   ```bash
   pio device monitor
   ```

---

## Compilar y Ejecutar los Nodos de ROS 2

### 1. Compilar el workspace
```bash
source /opt/ros/jazzy/setup.bash
cd ros2_ws
colcon build --symlink-install
source install/setup.bash
```

### 2. Iniciar Cooper con el Launch File
```bash
ros2 launch cooper_pkg cooper.launch.py esp32_ip:=192.168.0.22 esp32_port:=8080
```
Esto inicia `wifi_bridge` (velocidad PWM uniforme `base_speed:=165` para las 4 direcciones), `obstacle_avoider` (inicia **desactivado** en estado `IDLE` por seguridad) y `reverse_alarm` (pitido clásico `pip, pip, pip` al retroceder, desactivable con `reverse_alarm:=false`).

### 3. Control manual y cambio rápido a modo autónomo (`teleop_keyboard`)
En otra terminal:
```bash
source /opt/ros/jazzy/setup.bash
source ros2_ws/install/setup.bash
ros2 run cooper_pkg teleop_keyboard
```
Se abre una ventana sencilla de `pygame` con respuesta inmediata al presionar y soltar cada tecla:
- **`W` / `S` / `A` / `D`** (o flechas): avanzar, retroceder y girar a la misma velocidad PWM; al soltar frena al instante.
- **`M` / `Tab`** (o clic en el botón **`AUTO`**): activa o desactiva el modo de evasión autónoma (`/cooper/autonomous`).
- **`Espacio` o `X`**: `stop` inmediato (también desactiva el modo autónomo).
- **`+` / `-`**: sube o baja la velocidad PWM (`80–255`) por igual en todas las direcciones.
- **`Q` / `Esc`**: detiene el robot y cierra la ventana.

### 4. Activar / desactivar evasión autónoma y servicios
En modo automático, `obstacle_avoider` ejecuta una máquina de estados finita no bloqueante: `IDLE` → `FORWARD` → `STOPPING` (pausa breve de protección) → `BACKING_UP` → `TURNING` (alterna giro si detecta una esquina cerrada).

Primero carga el entorno de ROS 2 (`source /opt/ros/jazzy/setup.bash`):

- **Activar modo autónomo:**
  ```bash
  ros2 service call /cooper/autonomous std_srvs/srv/SetBool "{data: true}"
  ```
- **Desactivar modo autónomo (envía `stop`):**
  ```bash
  ros2 service call /cooper/autonomous std_srvs/srv/SetBool "{data: false}"
  ```
- **Parada de emergencia por servicio o mediante el nodo cliente:**
  ```bash
  ros2 service call /robot/stop std_srvs/srv/Trigger "{}"
  ros2 run cooper_pkg stop_client
  ```
- **Monitorear telemetría y estado de la máquina de estados:**
  ```bash
  ros2 topic echo /ultrasonic_distance
  ros2 topic echo /robot_status
  ros2 topic echo /cooper/autonomous_state
  ```

### 5. Inicializar cada nodo por separado (`ros2 run`)
Si prefieres arrancar los nodos individualmente en terminales distintas (tras hacer `source /opt/ros/jazzy/setup.bash` y `source ros2_ws/install/setup.bash`):

- **Puente bidireccional Wi-Fi TCP (ROS 2 ↔ ESP32):**
  ```bash
  ros2 run cooper_pkg wifi_bridge --ros-args -p esp32_ip:=192.168.0.22 -p esp32_port:=8080
  ```
- **Control manual fluido por teclado (`WASD`):**
  ```bash
  ros2 run cooper_pkg teleop_keyboard
  ```
- **Evasión autónoma de obstáculos (arranca en `IDLE`):**
  ```bash
  ros2 run cooper_pkg obstacle_avoider --ros-args -p obstacle_distance_cm:=25.0 -p clear_distance_cm:=35.0
  ```
- **Alarma clásica de reversa (`pip, pip, pip` al pulsar `S`):**
  ```bash
  ros2 run cooper_pkg reverse_alarm
  ```
- **Cliente de parada de emergencia (`/robot/stop`):**
  ```bash
  ros2 run cooper_pkg stop_client
  ```
- **Nodos base unidireccionales (pruebas de diapositivas):**
  ```bash
  ros2 run cooper_pkg wifi_transmitter --ros-args -p esp32_ip:=192.168.0.22 -p esp32_port:=8080
  ros2 run cooper_pkg wifi_receiver --ros-args -p esp32_ip:=192.168.0.22 -p esp32_port:=8080
  ```

---

## Arquitectura ROS 2

| Tipo | Nombre | Interfaz | Descripción |
| :--- | :--- | :--- | :--- |
| **Topic (Sub)** | `/robot_cmd` | `std_msgs/msg/String` | Comandos hacia la ESP32 (`forward`, `backward`, `left`, `right`, `stop`, `speed:<n>`, `threshold:<n>`) |
| **Topic (Pub)** | `/ultrasonic_distance` | `std_msgs/msg/Float32` | Distancia frontal medida por el HC-SR04 (cm) |
| **Topic (Pub)** | `/robot_status` | `std_msgs/msg/String` | Telemetría completa (`DIST:<cm>,STATE:<estado>,OBS:<0\|1>`) |
| **Topic (Pub)** | `/cooper/autonomous_state` | `std_msgs/msg/String` | Estado actual de la máquina de estados (`IDLE`, `FORWARD`, `STOPPING`, `BACKING_UP`, `TURNING`) |
| **Service** | `/robot/stop` | `std_srvs/srv/Trigger` | Parada de emergencia inmediata |
| **Service** | `/cooper/autonomous` | `std_srvs/srv/SetBool` | Activa o desactiva la evasión autónoma en `obstacle_avoider` |

---

## Módulo Independiente (BBC micro:bit v2.21)

El código MicroPython está en [`microbit/main.py`](microbit/main.py) con su guía completa en [`microbit/README.md`](microbit/README.md):
- **Luz ambiental:** enciende los 25 LEDs (`5×5`) al máximo cuando no hay luz (`luz < 15`, ajustable con `A`/`B` en pasos de `5`).
- **Acelerómetro:** alerta sonora y visual si Cooper queda volcado boca abajo.
- **Logo táctil dorado:** reproduce una fanfarria de victoria estilo videojuego con carita feliz para despedir la presentación (silenciable con `A + B`).

---

## Demo Video

[Ver video de demostración en Google Drive](https://drive.google.com/file/d/1y5-6-sH5QZeeYTjI_VAoNWSd4H6zpMoC/view?usp=sharing)
