"""
Análisis del experimento de ascensor (Nivel 4A) - datos_017.csv
Proyecto: Navegación Inercial - Metro de Quito
Ubicación en el repo: procesamiento/analizar_ascensor.py
"""

from pathlib import Path
import json
import re
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from config_fisica import (
    GRAVEDAD_ESTANDAR_MS2,
    GRAVEDAD_QUITO_MS2,
    SENSIBILIDAD_ACEL_CUENTAS_POR_G,
    SENSIBILIDAD_GIRO_CUENTAS_POR_DPS,
)

RAIZ_REPO = Path(__file__).resolve().parent.parent
RUTA_CSV = RAIZ_REPO / "datos" / "crudos" / "datos_017.csv"
RUTA_CALIB_BMP = RAIZ_REPO / "datos" / "metadatos" / "calib_017.txt"
RUTA_PARAM_ACCEL = RAIZ_REPO / "resultados" / "calibracion" / "parametros_calibracion.json"
RUTA_SALIDA = RAIZ_REPO / "resultados" / "ascensor"

ALTURA_PISO_M = 3.40
PISOS_REF = {
    "-1": -1 * ALTURA_PISO_M,
    "PB": 0.0,
    "1": 1 * ALTURA_PISO_M,
    "2": 2 * ALTURA_PISO_M,
    "3": 3 * ALTURA_PISO_M,
    "4": 4 * ALTURA_PISO_M,
    "5": 5 * ALTURA_PISO_M,
}


def cargar_coeffs_bmp280(ruta_txt: Path) -> dict[str, int]:
    texto = ruta_txt.read_text(encoding="utf-8-sig")
    regs: dict[int, int] = {}
    for linea in texto.splitlines():
        m = re.fullmatch(r"\s*0x([0-9a-fA-F]{2})\s*,\s*0x([0-9a-fA-F]{2})\s*", linea)
        if m:
            regs[int(m.group(1), 16)] = int(m.group(2), 16)

    def u16(addr: int) -> int:
        return int.from_bytes(bytes([regs[addr], regs[addr + 1]]), "little", signed=False)

    def s16(addr: int) -> int:
        return int.from_bytes(bytes([regs[addr], regs[addr + 1]]), "little", signed=True)

    return {
        "T1": u16(0x88), "T2": s16(0x8A), "T3": s16(0x8C),
        "P1": u16(0x8E), "P2": s16(0x90), "P3": s16(0x92),
        "P4": s16(0x94), "P5": s16(0x96), "P6": s16(0x98),
        "P7": s16(0x9A), "P8": s16(0x9C), "P9": s16(0x9E),
    }


def compensar_bmp280(
    p_raw: np.ndarray,
    t_raw: np.ndarray,
    d: dict[str, int],
    g_local: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    v1t = (t_raw / 16384.0 - d["T1"] / 1024.0) * d["T2"]
    v2t = ((t_raw / 131072.0 - d["T1"] / 8192.0) ** 2) * d["T3"]
    t_fine = np.trunc(v1t + v2t)
    temp_c = (v1t + v2t) / 5120.0

    v1 = t_fine / 2.0 - 64000.0
    v2 = v1 * v1 * d["P6"] / 32768.0
    v2 = v2 + v1 * d["P5"] * 2.0
    v2 = (v2 / 4.0) + d["P4"] * 65536.0
    v1 = (d["P3"] * v1 * v1 / 524288.0 + d["P2"] * v1) / 524288.0
    v1 = (1.0 + v1 / 32768.0) * d["P1"]
    presion_pa = (1048576.0 - p_raw - v2 / 4096.0) * 6250.0 / v1
    v1 = d["P9"] * presion_pa * presion_pa / 2147483648.0
    v2 = presion_pa * d["P8"] / 32768.0
    presion_pa = presion_pa + (v1 + v2 + d["P7"]) / 16.0

    # Altura barométrica relativa a la muestra inicial (ajuste local para tramos de ascensor)
    p0 = presion_pa[0]
    t0_k = temp_c[0] + 273.15
    lapse = 0.0065
    r_gas = 8.3144598
    m_air = 0.0289644
    exp_baro = (r_gas * lapse) / (g_local * m_air)
    h_baro = (t0_k / lapse) * (1.0 - (presion_pa / p0) ** exp_baro)
    return presion_pa, temp_c, h_baro


def integrar_trapecio_y_euler(
    a: np.ndarray,
    t: np.ndarray,
    v0: float = 0.0,
    z0: float = 0.0,
) -> dict[str, np.ndarray]:
    dt = np.diff(t)
    # 1) Regla del trapecio
    v_trap = np.zeros_like(a)
    z_trap = np.zeros_like(a)
    v_trap[0] = v0
    z_trap[0] = z0
    v_trap[1:] = v0 + np.cumsum(0.5 * (a[:-1] + a[1:]) * dt)
    z_trap[1:] = z0 + np.cumsum(0.5 * (v_trap[:-1] + v_trap[1:]) * dt)

    # 2) Euler explícito / Taylor de 2do orden en posición: z_{k+1} = z_k + v_k*dt + 0.5*a_k*dt^2
    v_euler = np.zeros_like(a)
    z_euler = np.zeros_like(a)
    v_euler[0] = v0
    z_euler[0] = z0
    v_euler[1:] = v0 + np.cumsum(a[:-1] * dt)
    z_euler[1:] = z0 + np.cumsum(v_euler[:-1] * dt + 0.5 * a[:-1] * (dt ** 2))

    return {
        "v_trap": v_trap,
        "z_trap": z_trap,
        "v_euler": v_euler,
        "z_euler": z_euler,
    }


def aplicar_zupt_por_eventos(
    a_neta: np.ndarray,
    t: np.ndarray,
    ev_t: np.ndarray,
    z0: float = 0.0,
) -> dict[str, np.ndarray]:
    """
    Aplica corrección de velocidad cero (ZUPT) en ventanas cortas alrededor de los eventos
    del pulsador cuando la aceleración neta es baja (parada en piso).
    """
    dt = np.diff(t)
    v = np.zeros_like(a_neta)
    z = np.zeros_like(a_neta)
    z[0] = z0

    es_parada = np.zeros(len(t), dtype=bool)
    for te in ev_t:
        ventana = np.abs(t - te) <= 0.8
        if np.any(ventana) and np.median(np.abs(a_neta[ventana])) < 0.35:
            es_parada |= ventana

    for k in range(len(t) - 1):
        if es_parada[k] and es_parada[k + 1]:
            v[k + 1] = 0.0
        else:
            v[k + 1] = v[k] + 0.5 * (a_neta[k] + a_neta[k + 1]) * dt[k]
        z[k + 1] = z[k] + 0.5 * (v[k] + v[k + 1]) * dt[k]

    return {"v_zupt": v, "z_zupt": z, "es_parada": es_parada}


def detectar_cruces_pisos(t: np.ndarray, z: np.ndarray, pisos: dict[str, float]) -> list[dict]:
    cruces = []
    for nombre, h_ref in pisos.items():
        diff = z - h_ref
        for idx in range(len(t) - 1):
            if diff[idx] == 0.0 or (diff[idx] < 0 < diff[idx + 1]) or (diff[idx] > 0 > diff[idx + 1]):
                denom = diff[idx + 1] - diff[idx]
                frac = 0.0 if denom == 0 else (-diff[idx] / denom)
                t_cruce = float(t[idx] + frac * (t[idx + 1] - t[idx]))
                direccion = "subida" if z[idx + 1] > z[idx] else "bajada"
                cruces.append({
                    "piso": nombre,
                    "z_ref_m": h_ref,
                    "t_cruce_s": round(t_cruce, 3),
                    "direccion": direccion,
                })
    cruces.sort(key=lambda item: item["t_cruce_s"])
    return cruces


def detectar_cruces_pisos_limpios(
    t: np.ndarray,
    z: np.ndarray,
    pisos: dict[str, float],
    min_dt_mismo_piso: float = 2.0,
) -> list[dict]:
    cruces_brutos = detectar_cruces_pisos(t, z, pisos)
    cruces_filtrados: list[dict] = []
    ultimo_t_por_piso: dict[str, float] = {}

    for c in cruces_brutos:
        piso = c["piso"]
        tc = c["t_cruce_s"]
        if piso not in ultimo_t_por_piso or (tc - ultimo_t_por_piso[piso]) >= min_dt_mismo_piso:
            cruces_filtrados.append(c)
            ultimo_t_por_piso[piso] = tc

    return cruces_filtrados


def analizar_tramos_por_eventos(
    t: np.ndarray,
    ev_t: np.ndarray,
    z_cal: np.ndarray,
    z_zupt: np.ndarray,
    h_baro: np.ndarray,
    v_zupt: np.ndarray,
    a_up_cal: np.ndarray,
) -> pd.DataFrame:
    bordes = np.concatenate(([float(t[0])], np.sort(ev_t), [float(t[-1])]))
    filas = []
    for idx in range(len(bordes) - 1):
        t0, t1 = float(bordes[idx]), float(bordes[idx + 1])
        dur = t1 - t0
        if dur < 0.05:
            continue
        m = (t >= t0) & (t <= t1)
        if not np.any(m):
            continue
        dz_cal = float(z_cal[m][-1] - z_cal[m][0])
        dz_zupt = float(z_zupt[m][-1] - z_zupt[m][0])
        dz_baro = float(h_baro[m][-1] - h_baro[m][0])
        filas.append({
            "tramo": idx + 1,
            "t_inicio_s": round(t0, 3),
            "t_fin_s": round(t1, 3),
            "duracion_s": round(dur, 3),
            "v_max_abs_ms": round(float(np.max(np.abs(v_zupt[m]))), 3),
            "a_max_abs_ms2": round(float(np.max(np.abs(a_up_cal[m]))), 3),
            "dz_cal_m": round(dz_cal, 3),
            "dz_zupt_m": round(dz_zupt, 3),
            "dz_baro_m": round(dz_baro, 3),
            "dif_zupt_vs_baro_m": round(abs(dz_zupt - dz_baro), 3),
        })
    return pd.DataFrame(filas)


def main() -> None:
    RUTA_SALIDA.mkdir(parents=True, exist_ok=True)
    param_cal = json.loads(RUTA_PARAM_ACCEL.read_text(encoding="utf-8"))
    sesgo = param_cal["sesgo_m_s2"]
    escala = param_cal["escala_adimensional"]

    df = pd.read_csv(RUTA_CSV)
    t_us = df["t_us"].to_numpy(dtype=np.int64)
    t = (t_us - t_us[0]) / 1e6

    # Unidades físicas nominales y calibradas (6 caras)
    ax_nom = df["ax_raw"].to_numpy(dtype=np.float64) * GRAVEDAD_ESTANDAR_MS2 / SENSIBILIDAD_ACEL_CUENTAS_POR_G
    ay_nom = df["ay_raw"].to_numpy(dtype=np.float64) * GRAVEDAD_ESTANDAR_MS2 / SENSIBILIDAD_ACEL_CUENTAS_POR_G
    az_nom = df["az_raw"].to_numpy(dtype=np.float64) * GRAVEDAD_ESTANDAR_MS2 / SENSIBILIDAD_ACEL_CUENTAS_POR_G

    ax_cal = (ax_nom - sesgo["X"]) / escala["X"]
    ay_cal = (ay_nom - sesgo["Y"]) / escala["Y"]
    az_cal = (az_nom - sesgo["Z"]) / escala["Z"]

    gz_dps = df["gz_raw"].to_numpy(dtype=np.float64) / SENSIBILIDAD_GIRO_CUENTAS_POR_DPS

    # Barómetro BMP280
    coeffs = cargar_coeffs_bmp280(RUTA_CALIB_BMP)
    presion_pa, temp_c, h_baro = compensar_bmp280(
        df["p_raw"].to_numpy(dtype=np.float64),
        df["t_raw"].to_numpy(dtype=np.float64),
        coeffs,
        GRAVEDAD_QUITO_MS2,
    )

    # Eje vertical hacia arriba es -Z -> aceleración neta hacia arriba restando g_Quito
    a_up_sin_cal = (-az_nom) - GRAVEDAD_QUITO_MS2
    a_up_cal = (-az_cal) - GRAVEDAD_QUITO_MS2

    # Ajustar offset residual inicial en reposo (primeros 2 s) para comparación limpia
    mask_ini = t <= 2.0
    a_up_cal_cero = a_up_cal - np.mean(a_up_cal[mask_ini])

    sin_cal = integrar_trapecio_y_euler(a_up_sin_cal, t, z0=0.0)
    cal = integrar_trapecio_y_euler(a_up_cal_cero, t, z0=0.0)

    ev_mask = df["evento"] == 1
    ev_t = (df.loc[ev_mask, "evento_t_us"].to_numpy(dtype=np.int64) - t_us[0]) / 1e6
    zupt = aplicar_zupt_por_eventos(a_up_cal_cero, t, ev_t, z0=0.0)

    cruces_trap = detectar_cruces_pisos_limpios(t, cal["z_trap"], PISOS_REF, min_dt_mismo_piso=2.0)
    cruces_zupt = detectar_cruces_pisos_limpios(t, zupt["z_zupt"], PISOS_REF, min_dt_mismo_piso=2.0)
    cruces_baro = detectar_cruces_pisos_limpios(t, h_baro, PISOS_REF, min_dt_mismo_piso=2.0)

    df_tramos = analizar_tramos_por_eventos(
        t, ev_t, cal["z_trap"], zupt["z_zupt"], h_baro, zupt["v_zupt"], a_up_cal_cero
    )
    df_tramos.to_csv(RUTA_SALIDA / "tramos_ascensor.csv", index=False)

    resumen = {
        "archivo": RUTA_CSV.name,
        "muestras": int(len(df)),
        "duracion_s": float(t[-1]),
        "frecuencia_media_hz": float((len(df) - 1) / t[-1]),
        "eventos_boton": int(np.sum(ev_mask)),
        "saturacion_az_raw_min_max": [int(df["az_raw"].min()), int(df["az_raw"].max())],
        "a_up_neta_min_max_m_s2": [float(a_up_cal.min()), float(a_up_cal.max())],
        "gz_max_abs_dps": float(np.max(np.abs(gz_dps))),
        "h_baro_min_max_m": [float(h_baro.min()), float(h_baro.max())],
        "h_baro_final_m": float(h_baro[-1]),
        "z_final_sin_cal_trap_m": float(sin_cal["z_trap"][-1]),
        "z_final_sin_cal_euler_m": float(sin_cal["z_euler"][-1]),
        "z_final_cal_trap_m": float(cal["z_trap"][-1]),
        "z_final_cal_euler_m": float(cal["z_euler"][-1]),
        "z_final_zupt_m": float(zupt["z_zupt"][-1]),
        "error_final_vs_subsuelo_m340_sin_cal_trap": float(abs(sin_cal["z_trap"][-1] - PISOS_REF["-1"])),
        "error_final_vs_subsuelo_m340_cal_trap": float(abs(cal["z_trap"][-1] - PISOS_REF["-1"])),
        "error_final_vs_subsuelo_m340_zupt": float(abs(zupt["z_zupt"][-1] - PISOS_REF["-1"])),
        "error_final_vs_subsuelo_m340_baro": float(abs(h_baro[-1] - PISOS_REF["-1"])),
        "n_tramos_analizados": int(len(df_tramos)),
        "n_cruces_detectados_trap": len(cruces_trap),
        "n_cruces_detectados_zupt": len(cruces_zupt),
        "n_cruces_detectados_baro": len(cruces_baro),
        "primeros_10_cruces_zupt": cruces_zupt[:10],
        "primeros_10_cruces_baro": cruces_baro[:10],
    }

    (RUTA_SALIDA / "resumen_ascensor.json").write_text(json.dumps(resumen, indent=2), encoding="utf-8")

    # Gráfica 1: Altura (Trapecio, ZUPT y Barómetro) con niveles de referencia
    fig, ax = plt.subplots(figsize=(11, 5))
    ax.plot(t, cal["z_trap"], label="Trapecio calibrado", linewidth=1.2)
    ax.plot(t, zupt["z_zupt"], label="Trapecio + ZUPT", linewidth=1.2)
    ax.plot(t, h_baro, label="Altura barométrica (BMP280)", linewidth=1.0, alpha=0.85)
    for nombre, h_ref in PISOS_REF.items():
        ax.axhline(
            h_ref,
            linestyle="--",
            linewidth=0.8,
            alpha=0.6,
            label=f"Piso {nombre} ({h_ref:.1f} m)" if nombre in ("-1", "PB", "5") else None,
        )
    for te in ev_t:
        ax.axvline(te, color="gray", linestyle=":", linewidth=0.6, alpha=0.45)
    ax.set_title("Trayectoria vertical en ascensor — datos_017.csv")
    ax.set_xlabel("Tiempo (s)")
    ax.set_ylabel("Altura relativa z (m)")
    ax.legend(loc="best", fontsize=8)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(RUTA_SALIDA / "ascensor_altura_comparacion.png", dpi=150)
    plt.close(fig)

    # Gráfica 2: Velocidad vertical y aceleración neta
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 6), sharex=True)
    ax1.plot(t, cal["v_trap"], label="Velocidad Trapecio (m/s)", linewidth=1.1)
    ax1.plot(t, zupt["v_zupt"], label="Velocidad ZUPT (m/s)", linewidth=1.1)
    ax1.set_ylabel("Velocidad (m/s)")
    ax1.legend(loc="best", fontsize=8)
    ax1.grid(True, alpha=0.3)

    ax2.plot(t, a_up_cal, label="Aceleración vertical neta calibrada (m/s²)", linewidth=0.8)
    ax2.set_ylabel("Aceleración (m/s²)")
    ax2.set_xlabel("Tiempo (s)")
    ax2.legend(loc="best", fontsize=8)
    ax2.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(RUTA_SALIDA / "ascensor_velocidad_aceleracion.png", dpi=150)
    plt.close(fig)

    # Gráfica 3: Zoom de trayectoria ZUPT vs Barómetro
    fig, ax = plt.subplots(figsize=(11, 5))
    ax.plot(t, zupt["z_zupt"], label="Trapecio + ZUPT", linewidth=1.3)
    ax.plot(t, h_baro, label="Altura barométrica (BMP280)", linewidth=1.2, alpha=0.9)
    for nombre, h_ref in PISOS_REF.items():
        ax.axhline(h_ref, linestyle="--", linewidth=0.8, alpha=0.6, label=f"Piso {nombre} ({h_ref:.1f} m)")
    ax.set_title("Comparación ZUPT vs Barómetro por piso — datos_017.csv")
    ax.set_xlabel("Tiempo (s)")
    ax.set_ylabel("Altura relativa z (m)")
    ax.legend(loc="best", fontsize=8, ncol=2)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(RUTA_SALIDA / "ascensor_zupt_vs_barometro.png", dpi=150)
    plt.close(fig)

    print(json.dumps(resumen, indent=2))


if __name__ == "__main__":
    main()