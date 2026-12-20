# Cuándo se puede corregir un salto

Piloto histórico. Su menú de 49 planes está documentado en el [protocolo original](../../docs/pilot-protocol.es.md). El [protocolo actual](../../docs/protocol.md) define el menú para los experimentos siguientes.

Piloto exploratorio del 15 de diciembre de 2026. Se midió el simulador. El experimento de aprendizaje está pendiente. Las maniobras son programas de botones generados por enumeración y los rescates se calculan a posteriori.

## Reproducir el análisis

Desde este directorio, con Python 3.9 o posterior, sin dependencias externas

```bash
python3 analisis.py
python3 analisis.py datos/borde.csv.gz
```

La primera orden comprueba los recuentos principales. La segunda cambia la condición de llegada. La figura se regenera con `python3 figura.py` si hay matplotlib instalado. Usa las seis trayectorias de `datos/ejemplo.csv`, que corresponden a los identificadores 94546, 94568 y 94569 con y sin retraso.

## Repetir las simulaciones

Se necesita Git, un compilador C++20 y la dependencia externa [Cppleste](https://github.com/CelesteClassic/Cppleste/tree/2c1b44c2cec93f6c862a3e30b2f47e9e931e6ec7). El paquete contiene el adaptador y los resultados. El emulador se obtiene por separado. Probado con GCC 14.2. No enlazar adicionalmente Celeste.cpp, ya se incluye directamente para instanciar una plantilla.

```bash
git clone https://github.com/CelesteClassic/Cppleste.git
git -C Cppleste checkout --detach 2c1b44c2cec93f6c862a3e30b2f47e9e931e6ec7
g++ -std=c++20 -O3 -ICppleste piloto.cpp -o piloto
./piloto > pares.csv
gzip -dc datos/pares.csv.gz | cmp - pares.csv
python3 analisis.py pares.csv
```

Para registrar también los estados anteriores a cada acción, ejecutar `./piloto trazas.csv > pares_con_trazas.csv`. Se generan 13 405 422 filas de transición. Reservar 1 GB de espacio y leer por bloques. En la ejecución de comprobación, las etiquetas terminales de las 238 336 simulaciones coincidieron con la tabla de pares.

La variante de apoyo parcial se reproduce sin modificar el original

```bash
patch -o parcial.cpp piloto.cpp < borde.patch
g++ -std=c++20 -O3 -ICppleste parcial.cpp -o parcial
./parcial > parcial.csv
gzip -dc datos/borde.csv.gz | cmp - parcial.csv
```

## Qué se ha medido

Se prueban 64 geometrías por familia, con un hueco de 1 a 8 bloques y un desnivel de −2 a +5 bloques. Se mantiene pulsada la dirección derecha desde x=16, y=80, con velocidad inicial (1,0). El origen termina en x=40. El destino empieza en x=40+8·gap y su superficie está a y=88−8·rise. El eje vertical crece hacia abajo.

- Cada fila identifica un par por id. Las columnas width, gap, rise y j definen un contexto. width vale 0 cuando el destino llega al borde derecho y 2 cuando mide dos bloques.
- Se pulsa salto un solo fotograma en j (nominal) o j+1 (delayed), con j de 0 a 18. El primer fotograma tiene índice 0. Un botón puede ser ignorado por la física. La intervención cambia la orden, sin garantía de que se ejecute el salto.
- El plan 0 omite el dash. Los planes 1 a 24 lo ordenan a la derecha y 25 a 48 en diagonal ascendente derecha. El instante absoluto es j+offset, con offset de 2 a 25 en ambas ramas. La decisión de corregir puede comenzar justo antes de j+2.
- Fin al morir, al llegar o después de 70 pasos. La llegada exige apoyo, velocidad vertical nula y la base de la caja de colisión completamente dentro del destino durante al menos un paso. La variante parcial permite cualquier solapamiento horizontal con apoyo. No se exige permanencia. Las dos familias difieren en anchura y en la interacción con el borde de la pantalla.
- Cada traza se enlaza por id y delay. t es el instante de la acción, rx y ry son restos subpíxel, grace y buffer son temporizadores, y buttons es una máscara con valores 2 para derecha, 4 para arriba, 16 para salto y 32 para dash, sumados cuando se combinan. terminal y reward describen el resultado de ese paso. El siguiente estado se obtiene de la fila siguiente solo si terminal vale 0. Otros campos recogen el estado del jugador. Para los modelos hay que añadir la geometría y los tiempos restantes a partir de la tabla de pares.
- No usar id, plan, resultados, acciones futuras ni cantidades derivadas del oráculo como variables de estado. No contar los prefijos repetidos como transiciones independientes.

## Lectura del piloto

Cada porcentaje global de control pondera igual cada plan nominal que llega. Los contextos con muchas soluciones pesan más. Las simulaciones de un mismo contexto comparten prefijos y las 49 alternativas incluyen órdenes que pueden llegar después del fin. Por eso se cuentan planes de botones, no trayectorias físicas únicas. Los estados que ya han terminado antes de j+2 cuentan en el resumen y deben separarse en la evaluación del controlador.

| Sobre planes que funcionaban | Hasta el borde | Dos bloques | Dos bloques con apoyo parcial |
|---|---:|---:|---:|
| Planes nominales válidos | 35 444 | 6 690 | 9 905 |
| Mantener la orden tras el retraso | 94,94 % | 77,19 % | 81,40 % |
| Retrasar también el dash un paso | 95,66 % | 81,15 % | 83,94 % |
| Mejor orden constante a posteriori | 97,27 % | 37,70 % | 36,09 % |
| Techo con las 49 opciones | 99,28 % | 96,85 % | 97,54 % |

La regla de retraso satura en el último instante permitido y conserva el plan sin dash. La orden constante se eligió sobre los propios datos para diagnosticar atajos. En una evaluación predictiva debe elegirse en entrenamiento. El techo utiliza el simulador para conocer todos los resultados. Ninguno de esos dos diagnósticos es rendimiento aprendido.

![Trayectorias medidas](../../assets/pilot-trajectories.png)

En este ejemplo, con apoyo completo y salto en 10 funcionan los dashes diagonales en 34 y 35. Con salto en 11 solo funciona el diagonal en 12. Con apoyo parcial el plan de 34 también funciona tras el retraso. La definición de recompensa decide qué se considera un error. En el conjunto de dos bloques, el porcentaje de fallos con alguna solución pasa del 86,17 % al 86,75 % con el criterio parcial. Cambia también el conjunto de planes nominales válidos.

La comparación es exploratoria. Se ha inspeccionado toda la cuadrícula. Reservar estados iniciales y geometrías nuevas para comprobar cualquier hipótesis sobre el aprendizaje.
