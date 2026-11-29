# Módulo de Farolas, Volcamiento y Fanfarria — BBC micro:bit v2.21

Este módulo es **eléctricamente independiente** del sistema ROS 2 + ESP32: se alimenta con su propio portapilas (`2×AAA`, 3 V) montado en el frente de **Cooper** y ejecuta sus funciones en paralelo con temporización no bloqueante (`running_time()`).

---

## Funciones activas

| Sensor / Elemento | Función en Cooper | Detalle técnico |
| :--- | :--- | :--- |
| **Sensor de luz** (`display.read_light_level()`) | **Farolas automáticas `5×5`** | Apagada con luz; cuando **no hay luz** (`luz < umbral_luz`, defecto `15`) durante 2 lecturas seguidas (~0.7 s), enciende los 25 LEDs al brillo máximo (`9`) y apaga al volver la luz (`≥ umbral + 10`). |
| **Acelerómetro** (`accelerometer`) | **Detector de volcamiento** | Si Cooper queda boca abajo (`face down`), muestra carita triste (`Image.SAD`) y reproduce una alerta sonora cada `2 s`. |
| **Logo táctil + Parlante v2** (`pin_logo`, `music`) | **Fanfarria de cierre** | Al tocar el logo dorado, reproduce una fanfarria de victoria estilo videojuego (~2.9 s) mostrando una carita feliz (`Image.HAPPY`) para despedir la presentación y luego restaura las farolas. |

---

## Controles físicos en la micro:bit v2.21

| Control | Acción |
| :--- | :--- |
| **Botón A** | Baja el umbral de luz en `-5` |
| **Botón B** | Sube el umbral de luz en `+5` |
| **Botones A + B** | Activa / desactiva el modo silencio (`MUTE` / `SND`) del parlante |
| **Logo táctil dorado** | Reproduce la fanfarria de victoria (~2.9 s) con carita feliz para cerrar la presentación |

---

## Cómo cargar `main.py` en la BBC micro:bit v2.21

1. Conecta la **BBC micro:bit v2.21** al computador con un cable **Micro-USB de datos** *(desconectando antes su portapilas `2×AAA`)*.
2. Abre en Chrome/Edge el editor oficial **MicroPython v2**: https://python.microbit.org/v/3
3. Copia todo el contenido de [`main.py`](main.py) y pégalo en el editor.
4. Haz clic en **Send to micro:bit** (WebUSB) o en **Save** y copia el archivo `.hex` descargado a la unidad `MICROBIT`.
5. Desconecta el USB, conecta el portapilas `2×AAA` y verifica el icono `✓` + pitido de inicio.
