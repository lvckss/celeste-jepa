# Protocolo histórico del piloto

Esta propuesta documenta el diseño original asociado al [piloto](../experiments/pilot/README.md). Para el menú y las reglas de evaluación de los experimentos siguientes, consulta el [protocolo actual](protocol.md).

## Pregunta y contraste principal

¿Mejora el control tras un retraso si el modelo predictivo dedica más entrenamiento a situaciones en las que quedan pocas correcciones viables? Comparar contra priorizar según la frecuencia con que el retraso rompe planes. La ponderación emplea información del simulador y de la recompensa solo durante el entrenamiento. Es una hipótesis sobre una tarea y un repertorio de acciones concretos.

## Datos

1. Separar las geometrías antes de generar trayectorias. La cuadrícula del piloto sirve para desarrollo. Una manera de obtener geometrías nuevas es variar también la anchura del destino entre 1, 2 y 3 bloques, así como la altura del origen para admitir nuevos desniveles. Variar la posición inicial, velocidad y resto subpíxel dentro de cada geometría. Agrupar por geometría relativa, incluidas las versiones trasladadas y todas las ramas temporales. Revisar solo en desarrollo la existencia de soluciones y los efectos del borde. Congelar un manifiesto con las particiones, los presupuestos y la métrica antes de entrenar los modelos finales.
2. En cada contexto c, enumerar las 49 opciones antes y después del retraso. Sean A y B los conjuntos de planes que llegan en cada caso. Conservar los fracasos como datos. Para la prueba primaria usar contextos donde A tiene al menos un éxito y aún hay una decisión posible al comenzar j+2. Contabilizar por separado cuántos se excluyen y por qué.
3. Definir F(c) = |A menos B| / |A| y M(c) = |B|. Si A está vacío, fijar F=0. Prioridad propuesta R(c) = F(c)/M(c) cuando M es positivo, y 0 en otro caso. La razón para probarla es que acertar una de muy pocas opciones exige precisión. Podría perjudicar al agente si solo aprende configuraciones raras. M cuenta programas y depende del menú, de su discretización y del horizonte. Como control, colapsar las órdenes que ocurren tras un terminal o repetir con un menú más grueso.
4. Muestrear un contexto y luego uniformemente una ventana válida de ese contexto. U usa contextos uniformes. F y R usan la mitad de los contextos del lote de forma uniforme y la otra mitad según sus respectivas prioridades normalizadas por la suma. Usar la misma mezcla entre trayectorias nominales y retrasadas en todos los brazos. Medir la concentración de los pesos. Si R mejora, permutar sus pesos entre contextos y repetir para comprobar si basta concentrar el muestreo. Otro control barato es usar solo 1/M donde M>0.

## Modelo y control

- Entrada estructurada, con posición relativa a ambos bordes, ancho, velocidad, resto subpíxel, estado de salto y dash, tiempo de congelación, botones previos y tiempo restante. Empezar con un MLP de dos capas de 128 unidades y un latente de 32 dimensiones. Normalizar con datos de entrenamiento.
- Predictor de transición condicionado por la acción. Desenrollar durante 4 pasos y comparar con las codificaciones de estados reales, enmascarando finales. Regularizar el lote con SIGReg como en LeWM, manteniendo idéntico el lote uniforme usado para regularizar en todos los brazos. Comprobar dispersión y rango efectivo del latente. Los parámetros son puntos de partida, no resultados. Se adapta el principio de predicción conjunta y no se reproduce el modelo visual completo.
- Congelar el encoder y entrenar idéntico controlador en los tres brazos con el mismo conjunto uniforme de transiciones reales. Usar Fitted Q Iteration con horizonte finito y recompensa final 1 al llegar, 0 en caso contrario, sin descuento. Las acciones en cada paso desde j+2 hasta j+25 son esperar, dash horizontal o dash diagonal. Un dash compromete a seguir hacia la derecha hasta el final. Para cada dash el retorno se lee de la rama correspondiente. Esperar usa el máximo del siguiente paso si la transición sigue viva. En el último instante esperar equivale al retorno sin dash. Si se termina antes, usar la recompensa observada. Deduplicar los prefijos de espera compartidos por varias opciones. Ajustar regresiones hacia atrás con el tiempo restante incluido y elegir por argmax en los estados observados. El oráculo exhaustivo permite comprobar los objetivos de Bellman.
- Añadir Q sobre el estado sin comprimir. Si el tiempo da para planificación, aplicar el predictor congelado solo a una espera y comparar el retorno estimado de esperar mediante V del latente predicho frente a los Q de ambos dashes. Repetir con la observación real siguiente al ejecutar una espera. Medir la diferencia con Q directo. Así se comprueba por separado si la dinámica aprendida ayuda. Sin este paso, la afirmación se limita a utilidad de la representación para RL.
- En evaluación, recorrer las decisiones con el estado disponible, sin consultar resultados futuros. Puede reproducirse desde la traza sin dash hasta que el controlador decida usar uno. Leer entonces su resultado una sola vez. Comparar contra mantener el plan nominal, desplazarlo un paso, la mejor opción fija de entrenamiento y el techo de enumeración. Los dos primeros reciben el plan nominal como referencia. Si se añade ese dato a los agentes, hacerlo en todos por igual y nunca revelar el éxito de la rama retrasada.

## Medición y decisiones

La métrica primaria es el éxito tras el retraso, promediado primero sobre planes válidos del contexto, después sobre contextos de cada geometría y finalmente sobre geometrías. Comparar R menos F en puntos porcentuales. U y Q sobre estado sirven de referencia. Registrar rescates entre planes que fallarían, daños entre los que seguirían funcionando y éxito sin perturbación. Separar resultados por número de soluciones. Si el agente ignora el plan nominal, su elección es común a todas las ramas del mismo estado y se evalúa una sola vez por contexto.

Usar las mismas cinco semillas por brazo si el coste medido lo permite, con las mismas inicializaciones emparejadas. Mostrar cada diferencia. Para un intervalo descriptivo, remuestrear geometrías completas y semillas de forma emparejada, cruzando ambos ejes. Las ramas no son réplicas independientes. Si se usa un solo corpus, la inferencia queda condicionada a él.

Si la regla fija o Q sobre estado rozan el techo en validación, probar un presupuesto menor de datos compartido por todos antes de congelar el protocolo. Si la representación colapsa, resolverlo en U antes de comparar. Si faltan horas, retirar el paso de planificación y conservar la comparación del control. Una ventaja solo en rescates que se anula con daños no respalda la hipótesis primaria.

## Lecturas

- [LeWorldModel](https://le-wm.github.io/)
- [The Value Equivalence Principle](https://arxiv.org/abs/2011.03506)
- [Self-Predictive Representations](https://arxiv.org/abs/2007.05929)
- [Criticality and Safety Margins](https://arxiv.org/abs/2409.18289)
- [PROWL](https://arxiv.org/abs/2605.18803)
- [Do Latent World Models Really Select the Right Actions?](https://arxiv.org/abs/2609.05461)
- [AD-WM](https://arxiv.org/abs/2609.30264)
- [AFFECT](https://arxiv.org/abs/2611.25980)
