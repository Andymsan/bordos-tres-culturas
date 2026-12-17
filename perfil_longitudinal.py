"""Perfil a lo largo del río: cresta de los bordos, fondo del cauce (original y rellenado), agua del vuelo
y tramo sin batimetría, todo en datum Endhó.

Uso: python perfil_longitudinal.py MDT_27102025.tif resultados resultados/perfil_longitudinal.png
"""
import sys
import numpy as np, pandas as pd, rasterio
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from bordo_analisis import IMTA_A_ENDHO, NAME, CRESTA, mediana_movil, suavizar
from rellenar_cauce import eje_entre_bordos, PLANO, S0, S1

PASO = 5.0          # m entre estaciones del eje
SEMI = 20.0         # m a cada lado del eje
NIVEL_VUELO = 2018.44   # Endhó, promedio 8 al 10 de octubre de 2025
SUAVE = (13, 21)    # estaciones: mediana 60 m + Savitzky-Golay 100 m, igual que la cresta de los bordos
T0, T1 = 310.0, 1020.0  # m del eje donde el MDE está plano en el espejo de agua


def fondo(rutas, eje):
    """Fondo del cauce por estación (percentil 2 de la sección) en cada raster, en datum MDE."""
    E = np.array(eje.coords)
    s_all = np.arange(len(E)) * 0.5
    st = np.arange(0, s_all[-1], PASO)
    pts, idx = [], []
    for k, s in enumerate(st):
        i = int(s / 0.5)
        t = E[min(i + 1, len(E) - 1)] - E[max(i - 1, 0)]
        t = t / (np.hypot(*t) or 1)
        nx, ny = -t[1], t[0]
        for o in np.arange(-SEMI, SEMI + 0.01, 0.5):
            pts.append((E[i, 0] + o * nx, E[i, 1] + o * ny)); idx.append(k)
    idx = np.array(idx)
    z = None
    for ruta in rutas:
        with rasterio.open(ruta) as r:
            v = np.array([p[0] for p in r.sample(pts)], float)
            nd = r.nodata
        v[(v < 1900) | (v == nd)] = np.nan
        z = v if z is None else np.where(np.isfinite(v), v, z)
    return st, np.array([np.nanpercentile(z[idx == k], 2) if np.isfinite(z[idx == k]).any() else np.nan
                         for k in range(len(st))])


def main(mdt, carpeta, png):
    eje = eje_entre_bordos(f"{carpeta}/bordo_analisis.gpkg")
    st, f0 = fondo([mdt], eje)
    _, f1 = fondo([mdt, f"{carpeta}/relleno/relleno_parche.tif", f"{carpeta}/relleno/relleno_hoyos.tif"], eje)
    liso = lambda f: np.array(suavizar(mediana_movil([None if np.isnan(v) else float(v) for v in f], SUAVE[0]), SUAVE[1]), float)
    f0, f1 = liso(f0), liso(f1)
    k = IMTA_A_ENDHO
    bordos = {l: pd.read_csv(f"{carpeta}/perfil_margen_{l}.csv").dropna(subset=["z_bordo"]) for l in ("Izquierda", "Derecha")}

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 12})
    fig, ax = plt.subplots(figsize=(18, 8))
    ax.axvspan(T0, T1, color="#f2b134", alpha=.18, lw=0)
    ax.text((T0 + T1) / 2, 2010.6, f"Sin batimetría de {T0:.0f} a {T1:,.0f} m: el MDE trae el agua plana\n"
            f"(rellenado con el fondo medido aguas abajo). De 0 a {T0:.0f} m se deja el MDE original",
            ha="center", va="bottom", fontsize=12, color="#8a5a00", weight="bold")

    ax.plot(st, f0 + k, color="#9a9a9a", lw=1, label="Fondo del río en el MDE original (suavizado)")
    ax.plot(st, f1 + k, color="#1f6fb2", lw=2, label="Fondo del río con el relleno (suavizado)")
    ax.hlines(PLANO + k, T0, T1, color="#1f9ad6", lw=3)
    ax.annotate(f"Agua del vuelo (8–10 oct 2025)\n{PLANO:.2f} MDE = {NIVEL_VUELO:.2f} Endhó",
                (T0 + 60, PLANO + k), xytext=(0, 14), textcoords="offset points", color="#1f6fb2", fontsize=11, weight="bold")

    colores = {"Izquierda": "#7a4fb0", "Derecha": "#c0392b"}
    desp = {("Izquierda", "bajo"): (40, -48), ("Derecha", "bajo"): (-210, -48),
            ("Izquierda", "alto"): (-120, 26), ("Derecha", "alto"): (60, 26)}
    for lado, p in bordos.items():
        ax.plot(p.dist_m, p.z_bordo, color=colores[lado], lw=2, label=f"Cresta del bordo · margen {lado.lower()}")
        for fn, txt in ((np.argmin, "bajo"), (np.argmax, "alto")):
            i = fn(p.z_bordo.values)
            x, z = p.dist_m.values[i], p.z_bordo.values[i]
            ax.plot(x, z, "o", ms=9, mfc=colores[lado], mec="white", mew=1.5, zorder=5)
            ax.annotate(f"Más {txt}, {lado.lower()}: {z:.2f}\n({z - k:.2f} en el MDE)", (x, z), xytext=desp[(lado, txt)],
                        textcoords="offset points", fontsize=10, color=colores[lado], weight="bold",
                        arrowprops=dict(arrowstyle="-", color=colores[lado], lw=.8))

    for z, txt in ((NAME, "NAME"), (CRESTA, "NAMO (cresta del vertedor)")):
        ax.axhline(z, ls="--", lw=1, color="#555")
        ax.text(5, z + 0.08, f"{txt} · {z:.2f} Endhó ({z - k:.2f} MDE)", fontsize=10, color="#333")

    ax.set_xlim(0, max(st.max(), max(p.dist_m.max() for p in bordos.values())))
    ax.set_ylim(2010.5, 2027.2)
    ax.set_xlabel("Distancia a lo largo del río, desde aguas arriba (m)")
    ax.set_ylabel("Cota (msnm, datum Endhó)")
    sec = ax.secondary_yaxis("right", functions=(lambda v: v - k, lambda v: v + k))
    sec.set_ylabel("Cota en el MDE del IMTA (msnm)")
    ax.set_title(f"Bordos, fondo del río y agua del vuelo · liga Endhó = MDE + {k:.2f} m", fontsize=14)
    ax.grid(alpha=.25)
    ax.legend(loc="upper right", fontsize=10, framealpha=.95)
    fig.tight_layout()
    fig.savefig(png, dpi=130)


if __name__ == "__main__":
    main(*sys.argv[1:4])
