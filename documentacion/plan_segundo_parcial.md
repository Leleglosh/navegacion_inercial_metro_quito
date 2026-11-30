# Plan de trabajo — segundo parcial

**Proyecto:** navegación inercial con ESP32, GY-91 y microSD

## Punto de partida

Durante el primer parcial se logró registrar mediciones crudas con marcas de tiempo y pulsador; convertirlas a unidades físicas; realizar un experimento de reposo de una hora y seis orientaciones del acelerómetro; estimar sesgo y escala, y comparar el crecimiento del error de integración antes y después de calibrar mediante Taylor e interpolación lineal.

**Limitaciones comprobadas:** interrupciones temporales (máximo de 839,587 ms en el reposo 009); deriva significativa al integrar incluso después de calibrar; orientación y montaje todavía provisionales. El análisis de reposo es escalar e ilustrativo, no una trayectoria tridimensional reconstruida.

## Actividades previstas

1. **Robustecer el montaje:** diseñar una caja/base que inmovilice GY-91 y módulos, proteja conexiones y deje libre la abertura del BMP280; documentar fotos y esquema eléctrico.
2. **Mejorar adquisición:** estudiar escritura por bloques/búfer, tiempos de operaciones en microSD y manejo de pausas; repetir pruebas de frecuencia y registrar las condiciones de cada cambio.
3. **Calibrar y estimar orientación:** refinar sesgo y escala del acelerómetro, caracterizar giroscopio, integrar las velocidades angulares y estimar la orientación para compensar la gravedad correctamente.
4. **Procesar recorridos reales:** identificar tramos y paradas del ascensor; utilizar la altura independiente medida por el equipo como referencia; cuantificar error absoluto y relativo. Revisar calidad de las marcas de eventos.
5. **Corregir deriva:** evaluar ZUPT en los instantes de reposo identificados y comparar los errores con/sin corrección. Explorar complementariedad con cambios de presión del BMP280.
6. **Validar y comparar:** medir resultados en recorridos repetidos; analizar incertidumbre, deriva, estabilidad a diferentes orientaciones y efectos de muestreo irregular; presentar tablas y gráficas reproducibles.
7. **Documentar:** mantener scripts, CSV originales, coeficientes, metadatos, gráficas, bitácora y registro de uso de IA con comprobaciones realizadas por el equipo.

## Criterios para evaluar mejoras

- Menor cantidad de intervalos omitidos y disminución del intervalo máximo de adquisición.
- Repetibilidad y corrección física de las lecturas en reposo y seis caras.
- Error de altura/posición frente a referencias medidas, reportando las condiciones del experimento.
- Reproducibilidad: otro integrante debe poder ejecutar los scripts con las instrucciones del repositorio.
