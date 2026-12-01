# Datos experimentales del proyecto de navegación inercial

Este directorio contiene los registros originales del prototipo ESP32 + GY-91, sus metadatos y los archivos derivados del procesamiento en Python. Los datos se obtuvieron en Quito (Ecuador). La gravedad local adoptada como referencia de análisis es **9,7726 m/s²**; para convertir la unidad nominal `g` del acelerómetro a m/s² se utiliza la **gravedad estándar 9,80665 m/s²**.

## Estructura

```text
datos/
├── README.md                    # Este diccionario y catálogo
├── crudos/                      # Archivos originales del ESP32; no modificar
│   ├── datos_001.csv
│   ├── datos_003.csv
│   ├── datos_004.csv
│   ├── datos_006.csv
│   ├── datos_007.csv
│   ├── datos_009.csv
│   ├── datos_010.csv
│   ├── datos_011.csv
│   ├── datos_012.csv
│   ├── datos_013.csv
│   ├── datos_014.csv
│   └── datos_015.csv
├── metadatos/                   # Archivo calib_XXX.txt de cada sesión y fichas del experimento
│   ├── calib_009.txt
│   └── ...
└── procesados/                  # CSV convertidos; regenerables desde los crudos
    ├── datos_009_fisico.csv
    └── ...
```

> Este árbol enumera los registros **documentados** durante el desarrollo. Pueden existir archivos intermedios con otros números; conservarlos y describirlos si efectivamente están incluidos en el repositorio. Verificar que todas las rutas listadas existan antes de publicar.

## Formato de los registros originales (`datos_XXX.csv`)

Los archivos son texto **CSV**, con encabezado y una fila por lectura escrita en la microSD. Las columnas, según el firmware `adquisicion_esp32.ino`, son:

```csv
seq,t_us,ax_raw,ay_raw,az_raw,gx_raw,gy_raw,gz_raw,p_raw,t_raw,evento,evento_t_us,saltos_tiempo,fallos_i2c
```

| Columna                            | Significado                                                                                                                                                                                | Unidad / codificación                                                   |
| ---------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------ |
| `seq`                            | Número de intento de adquisición, contado desde el inicio de ese registro. Puede mostrar huecos si un intento falla, pero **no enumera todos los períodos programados omitidos**. | Entero, inicia en 1                                                      |
| `t_us`                           | Instante de la muestra según `esp_timer_get_time()` del ESP32.                                                                                                                          | Microsegundos desde el arranque del ESP32, **no fecha/hora civil** |
| `ax_raw`, `ay_raw`, `az_raw` | Lecturas digitales crudas del acelerómetro de tres ejes. Incluyen el efecto de la gravedad.                                                                                               | Enteros con signo de 16 bits (cuentas ADC)                               |
| `gx_raw`, `gy_raw`, `gz_raw` | Lecturas digitales crudas del giroscopio de tres ejes.                                                                                                                                     | Enteros con signo de 16 bits (cuentas ADC)                               |
| `p_raw`                          | Lectura cruda de presión del BMP280, antes de compensar.                                                                                                                                  | Código digital de 20 bits, **no pascales**                        |
| `t_raw`                          | Lectura cruda de temperatura del BMP280, antes de compensar.                                                                                                                               | Código digital de 20 bits, **no °C**                             |
| `evento`                         | Se registra `1` cuando una pulsación válida del botón se asocia a esta fila; de lo contrario `0`.                                                                                   | 0 o 1                                                                    |
| `evento_t_us`                    | Instante estimado del flanco que originó el evento. Cuando no hay evento vale `0`.                                                                                                      | Microsegundos desde arranque                                             |
| `saltos_tiempo`                  | Contador **acumulado** de períodos de muestreo que el programa no llegó a atender según su planificador. **No son muestras borradas de la tarjeta**.                        | Entero acumulado                                                         |
| `fallos_i2c`                     | Contador **acumulado** de intentos con error al consultar los sensores I²C.                                                                                                         | Entero acumulado                                                         |

**Tiempo relativo:** para graficar desde cero, calcular `t_s = (t_us - t_us[0]) / 1_000_000`. Al integrar, usar los intervalos reales entre marcas de tiempo, que no son perfectamente uniformes.

**Condiciones de adquisición:** durante las pruebas finales se programó un período objetivo de **9.500 µs** (~105,26 Hz), IMU con acelerómetro **±2g**, giroscopio **±250°/s**, comunicación I²C **400 kHz** y SD por SPI **4 MHz**. Las pruebas iniciales 001, 003 y 004 tienen configuraciones diferentes: ver bitácora y el archivo `calib_XXX.txt` de cada sesión.

## Archivos de configuración (`metadatos/calib_XXX.txt`)

Cada archivo `calib_XXX.txt` se generó junto al CSV con el **mismo número**. Guarda la identificación/configuración de los chips y los **coeficientes de fábrica del BMP280** leídos de sus registros internos. Es indispensable para compensar correctamente `p_raw` y `t_raw` en Python. **No es la calibración experimental del acelerómetro de seis caras**; esa calibración está en `resultados/calibracion/parametros_calibracion.json`.

Si se prepara una ficha JSON adicional `metadatos/datos_XXX.json`, anotar fecha, responsables, lugar, orientación, duración programada, objetivo, condiciones del montaje, alimentación, eventos, observaciones y archivos asociados. No inventar campos no registrados.

## Catálogo de registros y finalidad

| Archivo           | Experimento / propósito                                                  | Evidencia conocida                                   |
| ----------------- | ------------------------------------------------------------------------- | ---------------------------------------------------- |
| `datos_001.csv` | Primera prueba integrada de adquisición, SD y pulsador                   | 60 s; 5.720 muestras; 95,33 Hz; 4 eventos            |
| `datos_003.csv` | Prueba aumentando la velocidad I²C                                       | 60 s; 5.708 muestras; 95,13 Hz                       |
| `datos_004.csv` | Prueba con I²C a 400 kHz y SPI a 4 MHz                                   | 60 s; 5.970 muestras; 99,50 Hz                       |
| `datos_006.csv` | Prueba de adquisición con configuración ~105 Hz, movimientos y pulsador | 60 s; 6.265 muestras; 104,41 Hz; 3 eventos           |
| `datos_007.csv` | Prueba corta de montaje estabilizado antes del reposo                     | ~60 s; sensor fijo, eje Z principalmente positivo    |
| `datos_009.csv` | **Reposo continuo de una hora**                                     | 376.070 muestras; 3.599,996 s; 104,464 Hz; 0 eventos |
| `datos_010.csv` | Calibración seis caras: **−Z**                                    | Aproximadamente 60 s                                 |
| `datos_011.csv` | Calibración seis caras: **+Z**                                     | Aproximadamente 60 s                                 |
| `datos_012.csv` | Calibración seis caras: **−X**                                    | Aproximadamente 60 s                                 |
| `datos_013.csv` | Calibración seis caras: **+X**                                     | Aproximadamente 60 s                                 |
| `datos_014.csv` | Calibración seis caras: **−Y**                                    | Aproximadamente 60 s                                 |
| `datos_015.csv` | Calibración seis caras: **+Y**                                     | Aproximadamente 60 s                                 |

**Registro 009 (medición independiente):** El CSV original pesa **24.705.789 bytes**. En él se observaron **3.847 intervalos >15 ms** y un intervalo máximo de **839,587 ms**; por tanto la frecuencia promedio no implica muestreo sin interrupciones.

Los registros originales no han sido sustituidos por versiones filtradas o corregidas. Los datos de ascensor, cuando el grupo termine su procesamiento, se añadirán con identificador, pisos recorridos, altura de referencia y protocolo de eventos.

## Conversión a unidades físicas

Con sensibilidad nominal del MPU y rangos usados:

- `a_m_s2 = (a_raw / 16384) * 9.80665`, para los ejes X, Y y Z; las aceleraciones son **específicas** e incluyen la contribución de la gravedad.
- `giro_deg_s = giro_raw / 131`, para los ejes X, Y y Z.
- `p_raw` y `t_raw` deben compensarse mediante el procedimiento del **BMP280** usando los coeficientes del `calib_XXX.txt` de la misma sesión; **no** se convierten multiplicando por una constante fija.
- Para calibración experimental se usan seis posiciones y referencia **g_Quito = 9,7726 m/s²**. Los parámetros resultantes **no deben reemplazar el CSV crudo**.

## Cómo reproducir el procesamiento

Desde la **raíz** del repositorio, con Python y las bibliotecas `numpy`, `pandas` y `matplotlib` instaladas:

```bash
python procesamiento/graficar_nivel2.py --csv datos/crudos/datos_009.csv --calib datos/metadatos/calib_009.txt
python procesamiento/analizar_reposo.py --csv datos/procesados/datos_009_fisico.csv
python procesamiento/calibrar_seis_caras.py
python procesamiento/comparar_integracion_calibrada.py
```

Para las seis caras, ejecutar `graficar_nivel2.py` con cada pareja `datos_010.csv`/`calib_010.txt` hasta `datos_015.csv`/`calib_015.txt` **antes** de ejecutar `calibrar_seis_caras.py`. Verificar que se usa la versión actualizada de `procesamiento/config_fisica.py`.

Los resultados se conservan en `resultados/graficas/`, `resultados/reposo/`, `resultados/calibracion/` y `resultados/nivel3/` (según el script). La integración final compara **Taylor e interpolación lineal** antes y después de calibrar; los desplazamientos son **ficticios e ilustrativos**, no una reconstrucción real de trayectoria 3D.

## Limitaciones y trazabilidad

- El sensor del GY-91 respondió con **ID `0x70` (compatible con MPU-6500)**, y el barómetro respondió con **ID `0x58` (BMP280)**; la dirección I²C de cada uno es distinta del registro de identificación.
- Los números del CSV se registran tal como salen de los sensores, sin corrección experimental de sesgo/escala.
- Los contadores `saltos_tiempo` y `fallos_i2c` son acumulados; se debe consultar el último valor para la cuenta final.
- Los archivos CSV pueden presentar pausas por las operaciones de adquisición/escritura. El tiempo debe tratarse como **no uniformemente espaciado** cuando corresponda.
- El montaje provisional puede introducir inclinaciones o vibraciones. Una inclinación por sí misma no explica toda la diferencia de magnitud con la gravedad local.

Para evidencias adicionales, consultar la bitácora y el código del firmware. Actualizar este catálogo cada vez que se incorporen nuevos registros.

### `datos_017.csv` y `calib_017.txt` — Experimento en ascensor (Nivel 4A)
- **Ubicación:** `datos/crudos/datos_017.csv` y `datos/metadatos/calib_017.txt`
- **Condiciones:** Edificio 20 (Facultad de Ingeniería en Sistemas), 26/11/2026 (~16:11), 7 niveles (`-1`, `PB`, `1`, `2`, `3`, `4`, `5`) con separación de $3{,}40\ \mathrm{m}$ (20 gradas de $17\ \mathrm{cm}$ por piso), `PB` como $z = 0{,}00\ \mathrm{m}$ y fin en `-1`; orientación vertical hacia arriba en `-Z` (`+Z` abajo), `X` hacia la puerta, `-Y` derecha y `+Y` izquierda.
- **Métricas de registro:** 98 228 muestras, duración de $942{,}048\ \mathrm{s}$, frecuencia media de $104{,}270\ \mathrm{Hz}$ y 70 eventos del pulsador.
- **Procesamiento y salidas:** generado/analizado con `procesamiento/analizar_ascensor.py` (usando `parametros_calibracion.json` y $g_{\mathrm{Quito}} = 9{,}7726\ \mathrm{m/s^2}$), guardando resultados en `resultados/ascensor/` (`resumen_ascensor.json`, `tramos_ascensor.csv` y gráficas `.png`).