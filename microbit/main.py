from microbit import (
    Image,
    Sound,
    accelerometer,
    audio,
    button_a,
    button_b,
    display,
    pin_logo,
    running_time,
    sleep,
)
import music

FAROLAS_ON = Image(
    "99999:"
    "99999:"
    "99999:"
    "99999:"
    "99999"
)

MELODIA_CIERRE = [
    "C5:2",
    "C5:2",
    "C5:2",
    "C5:5",
    "Ab4:5",
    "Bb4:5",
    "C5:3",
    "Bb4:2",
    "C5:8",
]

umbral_luz = 15
HISTERESIS_LUZ = 10
LECTURAS_CONFIRMACION = 2

INTERVALO_LUZ_MS = 350
INTERVALO_VOLCADO_MS = 100
INTERVALO_TELEMETRIA_MS = 1000
COOLDOWN_VOLCADO_MS = 2000
COOLDOWN_CIERRE_MS = 3200

luces_encendidas = False
modo_silencio = False
conteo_oscuro = 0
conteo_claro = 0

ultimo_luz_ms = 0
ultimo_volcado_check_ms = 0
ultimo_volcado_alerta_ms = 0
ultimo_telemetria_ms = 0
ultimo_cierre_ms = 0
icono_temporal_hasta_ms = 0

ultima_luz = 0
esta_volcado = False


def restaurar_farolas():
    if luces_encendidas:
        display.show(FAROLAS_ON)
    else:
        display.clear()


def mostrar_icono_temporal(icono, duracion_ms, ahora_ms):
    global icono_temporal_hasta_ms
    display.show(icono)
    icono_temporal_hasta_ms = ahora_ms + duracion_ms


def reproducir_tono(frecuencia, duracion_ms):
    if not modo_silencio:
        music.pitch(frecuencia, duracion_ms, wait=False)


music.set_tempo(ticks=4, bpm=175)

display.show(Image.YES)
reproducir_tono(880, 120)
sleep(450)
display.clear()

while True:
    ahora = running_time()

    if button_a.is_pressed() and button_b.is_pressed():
        modo_silencio = not modo_silencio
        button_a.was_pressed()
        button_b.was_pressed()
        display.scroll("MUTE" if modo_silencio else "SND", delay=65)
        if not modo_silencio:
            reproducir_tono(1046, 100)
        restaurar_farolas()
        sleep(250)
        continue

    if button_a.was_pressed():
        umbral_luz = max(5, umbral_luz - 5)
        reproducir_tono(523, 70)
        display.scroll("U:" + str(umbral_luz), delay=65)
        restaurar_farolas()

    if button_b.was_pressed():
        umbral_luz = min(220, umbral_luz + 5)
        reproducir_tono(659, 70)
        display.scroll("U:" + str(umbral_luz), delay=65)
        restaurar_farolas()

    if pin_logo.is_touched() and (ahora - ultimo_cierre_ms) >= COOLDOWN_CIERRE_MS:
        ultimo_cierre_ms = ahora
        mostrar_icono_temporal(Image.HAPPY, 3000, ahora)
        if not modo_silencio:
            music.play(MELODIA_CIERRE, wait=False)

    if icono_temporal_hasta_ms > 0 and ahora >= icono_temporal_hasta_ms:
        icono_temporal_hasta_ms = 0
        restaurar_farolas()

    if (ahora - ultimo_luz_ms) >= INTERVALO_LUZ_MS and icono_temporal_hasta_ms == 0:
        ultimo_luz_ms = ahora
        ultima_luz = display.read_light_level()

        if ultima_luz < umbral_luz:
            conteo_oscuro += 1
            conteo_claro = 0
            if conteo_oscuro >= LECTURAS_CONFIRMACION and not luces_encendidas:
                luces_encendidas = True
                restaurar_farolas()
        elif ultima_luz >= (umbral_luz + HISTERESIS_LUZ):
            conteo_claro += 1
            conteo_oscuro = 0
            if conteo_claro >= LECTURAS_CONFIRMACION and luces_encendidas:
                luces_encendidas = False
                restaurar_farolas()
        else:
            conteo_oscuro = 0
            conteo_claro = 0

    if (ahora - ultimo_volcado_check_ms) >= INTERVALO_VOLCADO_MS:
        ultimo_volcado_check_ms = ahora
        esta_volcado = accelerometer.is_gesture("face down")

        if esta_volcado and (ahora - ultimo_volcado_alerta_ms) >= COOLDOWN_VOLCADO_MS:
            ultimo_volcado_alerta_ms = ahora
            mostrar_icono_temporal(Image.SAD, 900, ahora)
            if not modo_silencio:
                audio.play(Sound.SAD, wait=False)

    if (ahora - ultimo_telemetria_ms) >= INTERVALO_TELEMETRIA_MS:
        ultimo_telemetria_ms = ahora
        print(
            "LUZ:{},UMBRAL:{},FAROLAS:{},VOLCADO:{}".format(
                ultima_luz,
                umbral_luz,
                "ON" if luces_encendidas else "OFF",
                1 if esta_volcado else 0,
            )
        )

    sleep(20)
