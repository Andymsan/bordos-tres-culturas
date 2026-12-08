"""Rellena el fondo del cauce donde el MDE solo tiene el espejo de agua (plano en 2013.67).

1. Eje del cauce: punto medio entre los dos bordos, cada 2 m (s = distancia desde aguas arriba).
2. Tramo plano: celdas del cauce en 2013.67 ± 0.06 entre s = S0 y S1.
3. Secciones de referencia: forma del fondo con batimetría justo antes (S0) y después (S1),
   en profundidad bajo el espejo y con el ancho normalizado (-1 = orilla izq., +1 = orilla der.).
4. Fondo interpolado: mezcla lineal de las dos formas según s, escalada al ancho de cada sección.
5. Salida: parche del MDE a resolución original y figura de control.

Uso: python rellenar_cauce.py MDT_27102025.tif resultados/bordo_analisis.gpkg resultados
"""
import sys, os
import numpy as np, geopandas as gpd, rasterio
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from rasterio.windows import from_bounds
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from shapely.geometry import LineString

PLANO, TOL = 2013.67, 0.06        # msnm MDE
S0, S1 = 300.0, 1030.0            # m a lo largo del eje: inicio y fin del tramo plano
REF = 40.0                        # m de cauce con batimetría que se promedian a cada lado
PASO = 2.0                        # m entre estaciones del eje
ORILLA = 3.0                      # m desde la orilla del espejo en que la profundidad sube de 0 a la interpolada
ETA = np.linspace(-1, 1, 81)      # ancho normalizado


def eje_entre_bordos(gpkg):
    L = {r.margen: r.geometry for r in gpd.read_file(gpkg, layer="bordo").itertuples()}
    izq, der = L["Izquierda"], L["Derecha"]
    pts = []
    for d in np.arange(0, izq.length, PASO):
        p = izq.interpolate(d); q = der.interpolate(der.project(p))
        pts.append(((p.x + q.x) / 2, (p.y + q.y) / 2))
    e = LineString(pts).simplify(1.0)
    return LineString([e.interpolate(d).coords[0] for d in np.arange(0, e.length, 0.5)])


def coords_cauce(eje, X, Y):
    """s (m a lo largo del eje) y n (m a la derecha del eje, positivo hacia la margen derecha)."""
    E = np.array(eje.coords); T = np.gradient(E, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]
    _, i = cKDTree(E).query(np.c_[X, Y])
    dx, dy = X - E[i, 0], Y - E[i, 1]
    s = i * 0.5 + dx * T[i, 0] + dy * T[i, 1]
    n = dx * T[i, 1] - dy * T[i, 0]
    return s, n


def forma(zs, ns):
    """Profundidad bajo el espejo en función del ancho normalizado, para una sección con batimetría."""
    moj = zs < PLANO
    if moj.sum() < 10:
        return None
    lab, k = ndi.label(moj)
    c = lab == np.argmax(np.bincount(lab[lab > 0])) if k else moj
    a, b = ns[c].min(), ns[c].max()
    if b - a < 5:
        return None
    eta = 2 * (ns - a) / (b - a) - 1
    d = np.clip(PLANO - zs, 0, None)
    d[~c] = 0
    return np.interp(ETA, eta, d, left=0, right=0)


def main(mdt, gpkg, out):
    eje = eje_entre_bordos(gpkg)
    E = np.array(eje.coords)
    s_all = np.arange(len(E)) * 0.5
    sel = (s_all > S0 - REF - 20) & (s_all < S1 + REF + 20)
    x0, y0 = E[sel].min(0) - 40; x1, y1 = E[sel].max(0) + 40
    with rasterio.open(mdt) as r:
        w = from_bounds(x0, y0, x1, y1, r.transform)
        z = r.read(1, window=w).astype("float32")
        T = r.window_transform(w); perfil = r.profile
    z[z < 1900] = np.nan
    h, wd = z.shape
    cols, rows = np.meshgrid(np.arange(wd), np.arange(h))
    X = T.c + (cols + 0.5) * T.a; Y = T.f + (rows + 0.5) * T.e
    s, n = coords_cauce(eje, X.ravel(), Y.ravel()); s = s.reshape(z.shape); n = n.reshape(z.shape)
    dentro = np.abs(n) < 35

    # tramo plano: celdas en el espejo, limpiadas de huecos
    plano = dentro & (np.abs(z - PLANO) < TOL) & (s > S0 - 10) & (s < S1 + 10)
    plano = ndi.binary_closing(plano, iterations=4) & dentro
    plano = ndi.binary_fill_holes(plano)
    lab, k = ndi.label(plano)
    tam = ndi.sum(plano, lab, range(1, k + 1))
    plano = np.isin(lab, 1 + np.where(tam > 2000)[0])

    # formas de referencia: secciones con batimetría a cada lado
    def ref(sa, sb):
        fs = []
        for sc in np.arange(sa, sb, 2.0):
            m = dentro & (np.abs(s - sc) < 0.3) & np.isfinite(z)
            if m.sum() < 50:
                continue
            o = np.argsort(n[m]); f = forma(z[m][o], n[m][o])
            if f is not None:
                fs.append(f)
        return np.median(fs, axis=0), len(fs)
    f_up, n_up = ref(S0 - REF, S0)
    f_dn, n_dn = ref(S1, S1 + REF)

    # ancho del espejo en cada estación del tramo plano
    sb = np.round(s / PASO).astype(int)
    idx = np.where(plano)
    lo = ndi.minimum(n[idx], sb[idx], np.unique(sb[idx])); hi = ndi.maximum(n[idx], sb[idx], np.unique(sb[idx]))
    lo = dict(zip(np.unique(sb[idx]), lo)); hi = dict(zip(np.unique(sb[idx]), hi))
    a = np.array([lo[k] for k in sb[idx]]); b = np.array([hi[k] for k in sb[idx]])
    eta = np.clip(2 * (n[idx] - a) / np.maximum(b - a, 1) - 1, -1, 1)
    t = np.clip((s[idx] - S0) / (S1 - S0), 0, 1)
    d = (1 - t) * np.interp(eta, ETA, f_up) + t * np.interp(eta, ETA, f_dn)
    # profundidad suavizada dentro del tramo y llevada a 0 en la orilla del espejo (sin escalones)
    D = np.zeros(z.shape, "float32"); D[idx] = d
    pf = plano.astype("float32")
    D = ndi.gaussian_filter(D, 6) / np.maximum(ndi.gaussian_filter(pf, 6), 1e-6)
    borde = ndi.distance_transform_edt(plano) * abs(T.a)          # m hasta la orilla del espejo
    D *= np.clip(borde / ORILLA, 0, 1)
    zn = z.copy()
    zn[plano] = np.minimum(z[plano], PLANO - D[plano])

    os.makedirs(out, exist_ok=True)
    perfil.update(width=wd, height=h, transform=T, dtype="float32", nodata=-9999, compress="deflate",
                  tiled=True, blockxsize=256, blockysize=256, count=1)
    with rasterio.open(f"{out}/relleno_parche.tif", "w", **perfil) as dst:
        dst.write(np.where(np.isfinite(zn), zn, -9999).astype("float32"), 1)
    with rasterio.open(f"{out}/relleno_mascara.tif", "w", **{**perfil, "dtype": "uint8", "nodata": 0}) as dst:
        dst.write(plano.astype("uint8"), 1)

    # control: perfil longitudinal (mínimo por estación) antes y después, y 3 secciones
    st = np.arange(S0 - 150, S1 + 150, PASO)
    zmin0, zmin1 = [], []
    for sc in st:
        m = dentro & (np.abs(s - sc) < PASO / 2) & np.isfinite(z)
        zmin0.append(np.nanpercentile(z[m], 2) if m.any() else np.nan)
        zmin1.append(np.nanpercentile(zn[m], 2) if m.any() else np.nan)
    fig, ax = plt.subplots(2, 1, figsize=(13, 9))
    ax[0].plot(st, zmin0, color="#999", lw=1, label="MDE original")
    ax[0].plot(st, zmin1, color="#1f6fb2", lw=1.6, label="Con fondo interpolado")
    ax[0].axhline(PLANO, ls="--", color="#555", lw=.8); ax[0].axvspan(S0, S1, color="#1f6fb2", alpha=.07)
    ax[0].set_title("Perfil del fondo a lo largo del cauce (MDE IMTA)"); ax[0].set_xlabel("m desde aguas arriba")
    ax[0].set_ylabel("msnm (MDE)"); ax[0].legend(); ax[0].grid(alpha=.3)
    for sc, col in zip((S0 + 120, (S0 + S1) / 2, S1 - 120), ("#7a4fb0", "#1f6fb2", "#2e7d4f")):
        m = dentro & (np.abs(s - sc) < 0.3) & np.isfinite(z); o = np.argsort(n[m])
        ax[1].plot(n[m][o], z[m][o], color=col, lw=.8, ls=":")
        ax[1].plot(n[m][o], zn[m][o], color=col, lw=1.6, label=f"Sección a {sc:.0f} m")
    ax[1].axhline(PLANO, ls="--", color="#555", lw=.8)
    ax[1].set_title("Secciones dentro del tramo (punteado = original)"); ax[1].set_xlabel("m desde el eje")
    ax[1].set_ylabel("msnm (MDE)"); ax[1].legend(); ax[1].grid(alpha=.3)
    fig.tight_layout(); fig.savefig(f"{out}/relleno_control.png", dpi=120)

    print(f"secciones de referencia: aguas arriba {n_up}, aguas abajo {n_dn}")
    print(f"prof. máx. de referencia: arriba {f_up.max():.2f} m, abajo {f_dn.max():.2f} m")
    print(f"celdas rellenadas: {plano.sum():,} ({plano.sum() * abs(T.a * T.e):,.0f} m²)")
    dd = (z - zn)[plano]
    print(f"cuánto bajó el fondo: mediana {np.median(dd):.2f} m, máx {dd.max():.2f} m")


if __name__ == "__main__":
    main(*sys.argv[1:4])
