<p align="center">
  <img src="assets/logo.png" width="160">
</p>

<h1 align="center">Celeste JEPA</h1>

<p align="center">
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat&amp;logo=python&amp;logoColor=white" alt="Python 3.10+"></a>
  <a href="native/bindings.cpp"><img src="https://img.shields.io/badge/C%2B%2B-20-00599C?style=flat&amp;logo=cplusplus&amp;logoColor=white" alt="C++20"></a>
  <a href="https://github.com/CelesteClassic/Cppleste"><img src="https://img.shields.io/badge/Motor-Cppleste-8B5CF6?style=flat&amp;logo=github&amp;logoColor=white" alt="Motor Cppleste"></a>
  <a href="celeste_lab/gym_env.py"><img src="https://img.shields.io/badge/API-Gymnasium-008875?style=flat" alt="Gymnasium opcional"></a>
  <a href="#instalación"><img src="https://img.shields.io/badge/Linux-WSL-D49328?style=flat&amp;logo=linux&amp;logoColor=white" alt="Linux y WSL"></a>
</p>

Entorno de paso discreto para comparar futuros desde un mismo estado de Cppleste. Cada máscara de botones se aplica a un fotograma. La física sigue en C++ y el simulador funciona sin reloj ni pantalla.

## Instalación

Se necesita Linux o WSL, Python 3.10+, Git, `patch` y un compilador C++20. Usa un compilador y un runtime de C++ compatibles con la distribución de Python. El visor usa Tk (`tk` en Arch, `python3-tk` en Debian/Ubuntu) y una sesión gráfica, como WSLg en WSL. La API headless funciona sin Tk.

```bash
git clone https://github.com/lvckss/celeste-jepa.git
cd celeste-jepa
git clone https://github.com/CelesteClassic/Cppleste.git .deps/Cppleste
git -C .deps/Cppleste checkout --detach 2c1b44c2cec93f6c862a3e30b2f47e9e931e6ec7
/usr/bin/python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m unittest discover -s tests -v
```

`CPPLESTE_DIR` permite usar un checkout del mismo commit en otra ruta. Instala con `python -m pip install -e '.[gym,plot]'` si quieres Gymnasium y figuras PNG. pybind11 se usa al compilar. El paquete base carece de dependencias de Python en tiempo de ejecución.

## Simular e intervenir

```python
from celeste_lab import Button as B, Env

env = Env("techo", max_frames=70)
env.advance(bytes([B.RIGHT] * 17 + [B.RIGHT | B.JUMP]))
assert env.frame == 18

saved = env.save()
for wait in (0, 4):
    env.restore(saved)
    env.advance(bytes([B.RIGHT] * wait + [B.RIGHT | B.UP | B.DASH] + [B.RIGHT] * 51))
    print(wait, env.outcome)  # 0 death, 4 goal
```

- `reset()` vuelve a la sala y configuración del constructor. `reset(room=…, initial=…)` permite cambiarlas para el episodio actual. `Env("clasica:0")` a `Env("clasica:30")` carga las habitaciones de Cppleste e incluye la animación de aparición original si no se proporciona un `Initial`.
- `step(mask)` ejecuta un fotograma y devuelve la observación. `tick(mask)` devuelve el resultado del episodio sin construir una observación. `advance(masks)` procesa la secuencia entera en C++ y devuelve el número de pasos ejecutados hasta que se acaba la secuencia o termina el episodio.
- `save()` devuelve un snapshot opaco en memoria. `restore(snapshot)` permite reutilizarlo en la misma instancia o en otra, aunque la instancia original haya desaparecido. Restaura la sala, el horizonte y el estado dinámico. Cada instancia conserva su función de observación y su menú de acciones. Para almacenar experimentos entre procesos, registra la configuración de sala y las máscaras, como hace el formato de replay.
- `state()` da los píxeles de posición y la caja de colisión, velocidades y residuos subpíxel, contactos e hielo, coyote time, búfer de salto, estado del dash, botones previos, freeze, temporizadores y estados de objetos. La rejilla es inmutable y se indexa por `tiles[fila][columna]`. Cada tesela mide 8 px, el origen está arriba a la izquierda y el eje vertical crece hacia abajo. `observation=lambda state: …` transforma este diagnóstico para el agente sin tocar C++. Durante la aparición o después de morir, `player` puede ser `None`.
- Las máscaras originales son 1 izquierda, 2 derecha, 4 arriba, 8 abajo, 16 salto y 32 dash. Se combinan con `|`. `actions=[0, B.RIGHT, B.RIGHT | B.JUMP]` restringe las máscaras aceptadas. Salto y dash detectan el flanco de pulsación según la actualización original, incluido el freeze.
- El episodio acaba al morir, aterrizar en el objetivo, salir por arriba o agotar el horizonte. Las salas sin objetivo usan la salida por arriba como éxito. Con un objetivo se requiere tocar su superficie desde la habitación inicial, velocidad vertical cero y la caja de colisión dentro de su anchura. `Goal(..., full_support=False)` usa solapamiento horizontal parcial.
- `from celeste_lab.gym_env import GymEnv` ofrece la API de Gymnasium. Usa índices del menú fijo, recompensa 1 al alcanzar el objetivo y 0 en los demás pasos. El horizonte devuelve `truncated=True`. Su observación por defecto contiene vectores del jugador y la sala, teselas, objetivo y resultado. Para incluir campos de objetos interactivos en un modelo, pasa tu función `observation` y su `observation_space`.

## Crear una sala

```python
from celeste_lab import Env, Goal, Initial, Room, pit_room

room = pit_room(gap=5, rise=1, target_width=3, origin_row=11, roof=(8, 2, 8),
                initial=Initial(16, 80, vx=1, grace=6))
env = Env(room, max_frames=90)

rows = ["." * 16 for _ in range(16)]
rows[10] = "..p............."
rows[11] = "#####....#######"
rows[15] = ".....^^^^......."
env.reset(room=Room.ascii(rows, goal=Goal(72, 128, 88)))
```

`pit_room` mide las anchuras, el hueco y el desnivel en teselas. `rise` positivo eleva la llegada. El techo se indica con columna, anchura y fila de pinchos. `Initial` y `Goal` usan píxeles. En el mapa ASCII `#` es un bloque, `.` es aire y `p` fija la posición inicial. `^v<>` son pinchos, `b` es un globo, `c` es un suelo que cae, `s` un muelle y `l/r` son plataformas móviles. El resto de símbolos está en `levels.TILE_IDS`. Los escenarios incluidos son `foso`, `elevada` y `techo`.

## Jugar, grabar y comparar

```bash
python -m celeste_lab.viewer --scenario techo --record replay.json
python -m celeste_lab.viewer --replay replay.json --paused
python -m celeste_lab.experiment --scenario techo --view
python -m celeste_lab.experiment --plot
python -m celeste_lab.benchmark
```

Las flechas controlan la dirección. **Z** salta, **X** hace dash, **Espacio** pausa, **N** avanza un fotograma, **R** reinicia e **I** muestra u oculta el estado interno. **G** guarda la sala y las máscaras desde el inicio. **P** reproduce el fichero configurado. El visor muestra cajas de colisión y geometría esquemática. En la comparación puedes seleccionar varias ramas y avanzar sus fotogramas en sincronía. `experiment.compare(env, snapshot, programs)` acepta un diccionario de secuencias para construir comparaciones propias.

El experimento guarda en `resultados/` una tabla de planes y otra de trayectorias por sala. Con `--plot` añade una figura PNG. Parte del fotograma 18 tras pulsar tarde el salto. Prueba ocho direcciones y el dash sin dirección explícita, con esperas de 0 a 20 fotogramas, más un control que sigue hacia la derecha y muere en las tres salas. Tras ordenar el dash se vuelve a mantener derecha. El recuento incluye solo dashes ejecutados con llegada. El CSV deja `fotograma_dash` vacío para las órdenes posteriores al terminal. Cppleste aplica el dash antes de retirar al jugador si ambos eventos ocurren en el mismo paso. Esos dashes cuentan como ejecutados y fallidos.

| Sala | Rescates entre 117 dashes ejecutados | Esperas válidas para ↑ | Esperas válidas para ↗ |
| --- | ---: | --- | --- |
| Foso | 14 | 0–6 | 0–6 |
| Elevada | 9 | 0–4 | 0–3 |
| Techo | 5 | 5–6 | 4–6 |

Los recuentos se refieren a este menú y al horizonte de 70 fotogramas. El gráfico marca con rombos el estado en que se da la orden y con cruces la última posición visible antes de morir.

## Decisiones de integración y validación

- `PICO8::step()` llama a `_update()` y `_draw()`. En Cppleste, `_draw()` modifica la dinámica de los límites horizontales, el cofre y el orbe. La visualización de Tk lee el estado por separado. De `CelesteUtils.h` se reutilizan la carga de sala y la colocación inicial del jugador. De celeste-rl se tomó como referencia el avance sincronizado y la verificación por trazas. La llamada directa a C++ evita un proceso externo por entorno. [Cppleste](https://github.com/CelesteClassic/Cppleste/tree/2c1b44c2cec93f6c862a3e30b2f47e9e931e6ec7) · [celeste-rl](https://github.com/shihaab453/celeste-rl)
- Los clones polimórficos conservan los campos particulares y el orden de los objetos. El adaptador vuelve a enlazar sus referencias a la máquina y al cartucho de destino al restaurarlos. También conserva los botones, la configuración inmutable del mapa y de las banderas, las variables del cartucho, los contadores de episodio y el terminal. Cppleste elimina las llamadas aleatorias del cartucho que usa este proyecto. `Searcheline::State` conserva solo un subconjunto del estado, y su transición salta pausas y pone a cero freeze y reinicio. [Celeste.h](https://github.com/CelesteClassic/Cppleste/blob/2c1b44c2cec93f6c862a3e30b2f47e9e931e6ec7/Carts/Celeste.h) · [Searcheline.h](https://github.com/CelesteClassic/Cppleste/blob/2c1b44c2cec93f6c862a3e30b2f47e9e931e6ec7/Searcheline.h)
- La compilación aplica sobre una copia de Cppleste un parche que inicializa tres temporizadores y acota el avance del iterador al cambiar de habitación. Las pruebas comparan trayectorias repetidas, incluidas las pulsaciones durante freeze, las plataformas, los temporizadores del cofre y una restauración en otra instancia. Las seis trayectorias de `Piloto_Celeste/datos/ejemplo.csv` coinciden con la precisión del fichero. También se recompiló el piloto original y su tabla completa coincidió byte a byte.
- En el i7-10510U de verificación, con Python 3.14.10 y GCC 16.2.1, la mediana de cinco ejecuciones fue **5,00 M fotogramas/s** por lotes, **1,79 M/s** con un `tick()` por fotograma y **116 mil/s** solicitando la observación estructurada en cada paso. Guardar y liberar un snapshot del foso costó **0,96 µs** y restaurarlo **0,38 µs**. En la habitación clásica 12, con cinco objetos interactivos, se midieron **1,14 µs** y **0,59 µs** respectivamente. Las tasas incluyen restaurar al comienzo de cada episodio de 44 fotogramas. El benchmark es de un hilo.
