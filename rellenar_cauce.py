"""Rellena el fondo del cauce donde el MDE no tiene batimetría (del inicio de los bordos a S1).

El IMTA no pudo medir el fondo en los primeros ~1000 m aguas arriba: ahí el MDE tiene el espejo de agua
(plano en 2013.67 entre S0 y S1) o valores que no son fondo (antes de S0).

1. Eje del cauce: punto medio entre los dos bordos, cada 2 m (s = distancia desde aguas arriba).
2. Cauce sin batimetría: celdas en 2013.67 ± 0.06 entre S0 y S1, y antes de S0 las celdas del fondo del cauce.
3. Sección de referencia: forma del fondo medido aguas abajo (REF_DN), como profundidad bajo el espejo
   y con el ancho normalizado (-1 = orilla izq., +1 = orilla der.).
4. Fondo: esa misma profundidad bajo el espejo del vuelo en todo el tramo, escalada al ancho de cada sección.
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
S_INI = 300.0                     # m: inicio del relleno. 0–300 m se deja como el MDE original (posible punto alto que regresa el agua hacia Tula en crecidas)
REF = 40.0                        # m de margen alrededor de la ventana de trabajo
REF_DN = (1040.0, 1200.0)         # m: fondo medido aguas abajo que da la forma del cauce
SOBRE_FONDO = 1.0                 # m sobre el fondo de cada sección para delimitar el cauce antes de S0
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
    sel = (s_all >= S_INI) & (s_all < REF_DN[1] + 20)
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

    # antes del tramo plano: el fondo del cauce en cada sección (hasta SOBRE_FONDO m sobre su punto más bajo)
    sb2 = np.round(s / PASO).astype(int)
    ini = (np.abs(n) < 20) & (s >= S_INI) & (s < S0 + 10) & np.isfinite(z)
    claves = np.unique(sb2[ini])
    p2 = dict(zip(claves, ndi.labeled_comprehension(z[ini], sb2[ini], claves, lambda v: np.percentile(v, 2), float, np.nan)))
    cauce_ini = np.zeros(z.shape, bool)
    cauce_ini[ini] = z[ini] < np.array([p2[k] for k in sb2[ini]]) + SOBRE_FONDO
    cauce_ini = ndi.binary_fill_holes(ndi.binary_closing(cauce_ini, iterations=4)) & (np.abs(n) < 20)
    lab, k = ndi.label(cauce_ini)
    tam = ndi.sum(cauce_ini, lab, range(1, k + 1))
    plano |= np.isin(lab, 1 + np.where(tam > 2000)[0])

    # forma de referencia: secciones con batimetría medida aguas abajo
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
    f_dn, n_dn = ref(*REF_DN)

    # ancho del espejo en cada estación del tramo plano
    sb = np.round(s / PASO).astype(int)
    idx = np.where(plano)
    lo = ndi.minimum(n[idx], sb[idx], np.unique(sb[idx])); hi = ndi.maximum(n[idx], sb[idx], np.unique(sb[idx]))
    lo = dict(zip(np.unique(sb[idx]), lo)); hi = dict(zip(np.unique(sb[idx]), hi))
    a = np.array([lo[k] for k in sb[idx]]); b = np.array([hi[k] for k in sb[idx]])
    eta = np.clip(2 * (n[idx] - a) / np.maximum(b - a, 1) - 1, -1, 1)
    # profundidad máxima que pasa en línea recta del fondo real justo antes de S0 al fondo medido justo después de S1
    def fondo_en(sa, sb_):
        m = (np.abs(n) < 15) & (s >= sa) & (s < sb_) & np.isfinite(z)
        k_ = np.round(s[m] / PASO).astype(int); u = np.unique(k_)
        return float(np.median(ndi.labeled_comprehension(z[m], k_, u, lambda v: np.percentile(v, 2), float, np.nan)))
    d_up = max(PLANO - fondo_en(S0 - 60, S0 - 10), 0.2)
    d_dn = max(PLANO - fondo_en(S1 + 10, S1 + 90), 0.2)
    t_ = np.clip((s[idx] - S0) / (S1 - S0), 0, 1)
    d = np.interp(eta, ETA, f_dn) / f_dn.max() * (d_up + t_ * (d_dn - d_up))
    print(f"profundidad máxima: {d_up:.2f} m en {S0:.0f} m -> {d_dn:.2f} m en {S1:.0f} m")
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

    # control: perfil longitudinal (mínimo por estación) antes y después, y 3 secciones;
    # incluye el parche de hoyos si ya existe (rellenar_hoyos corre antes)
    if os.path.exists(f"{out}/relleno_hoyos.tif"):
        from rasterio.warp import reproject, Resampling
        ho = np.full(z.shape, np.nan, "float32")
        with rasterio.open(f"{out}/relleno_hoyos.tif") as r:
            reproject(rasterio.band(r, 1), ho, src_nodata=r.nodata, dst_transform=T, dst_crs=perfil["crs"],
                      dst_nodata=np.nan, resampling=Resampling.nearest)
        zn = np.where(np.isfinite(ho) & (ho > 1900), ho, zn)
    st = np.arange(0.0, S1 + 150, PASO)
    zmin0, zmin1 = [], []
    for sc in st:
        m = dentro & (np.abs(s - sc) < PASO / 2) & np.isfinite(z)
        zmin0.append(np.nanpercentile(z[m], 2) if m.any() else np.nan)
        zmin1.append(np.nanpercentile(zn[m], 2) if m.any() else np.nan)
    fig, ax = plt.subplots(2, 1, figsize=(13, 9))
    ax[0].plot(st, zmin0, color="#999", lw=1, label="MDE original")
    ax[0].plot(st, zmin1, color="#1f6fb2", lw=1.6, label="Con fondo interpolado y hoyos rellenados")
    ax[0].axhline(PLANO, ls="--", color="#555", lw=.8); ax[0].axvspan(S_INI, S1, color="#1f6fb2", alpha=.07)
    ax[0].set_title("Perfil del fondo a lo largo del cauce (MDE IMTA)"); ax[0].set_xlabel("m desde aguas arriba")
    ax[0].set_ylabel("msnm (MDE)"); ax[0].legend(); ax[0].grid(alpha=.3)
    for sc, col in zip((150.0, (S0 + S1) / 2, S1 - 120), ("#7a4fb0", "#1f6fb2", "#2e7d4f")):
        m = dentro & (np.abs(s - sc) < 0.3) & np.isfinite(z); o = np.argsort(n[m])
        ax[1].plot(n[m][o], z[m][o], color=col, lw=.8, ls=":")
        ax[1].plot(n[m][o], zn[m][o], color=col, lw=1.6, label=f"Sección a {sc:.0f} m")
    ax[1].axhline(PLANO, ls="--", color="#555", lw=.8)
    ax[1].set_title("Secciones dentro del tramo (punteado = original)"); ax[1].set_xlabel("m desde el eje")
    ax[1].set_ylabel("msnm (MDE)"); ax[1].legend(); ax[1].grid(alpha=.3)
    fig.tight_layout(); fig.savefig(f"{out}/relleno_control.png", dpi=120)

    print(f"secciones de referencia aguas abajo: {n_dn}, prof. máx. {f_dn.max():.2f} m")
    print(f"celdas rellenadas: {plano.sum():,} ({plano.sum() * abs(T.a * T.e):,.0f} m²)")
    dd = (z - zn)[plano]
    print(f"cuánto bajó el fondo: mediana {np.median(dd):.2f} m, máx {dd.max():.2f} m")


HOYO_PROF = 2.0       # m bajo el cierre morfológico para ser candidato
HOYO_FONDO = 3.0      # m bajo el lecho que lo rodea (cuartil bajo del anillo) para rellenarlo
LECHO_MAX = 2015.0    # msnm MDE: si la orilla del hoyo está más alta, no es lecho (talud, puente)
HOYO_AREA = 60.0      # m², los hoyos más grandes se dejan (podrían ser pozas reales)
HOYO_RADIO = 5.0      # m, radio del cierre morfológico que da la altura de la orilla
RES_HOYOS = 0.5       # m, resolución del parche de hoyos


def rellenar_hoyos(mdt, gpkg, out):
    """Hoyos chicos y hondos del MDE dentro del cauce (errores al juntar batimetría y nube de puntos):
    se reemplazan por la altura de su orilla (cierre morfológico)."""
    from rasterio.enums import Resampling
    from rasterio.features import rasterize
    from skimage.morphology import disk
    eje = eje_entre_bordos(gpkg)
    corr = eje.buffer(35)
    x0, y0, x1, y1 = corr.bounds
    with rasterio.open(mdt) as r:
        w = from_bounds(x0, y0, x1, y1, r.transform)
        f = RES_HOYOS / r.res[0]
        h, wd = int(w.height / f), int(w.width / f)
        z = r.read(1, window=w, out_shape=(h, wd), resampling=Resampling.average).astype("float32")
        T = r.window_transform(w) * r.transform.scale(w.width / wd, w.height / h)
        perfil = r.profile
    z[z < 1900] = np.nan
    dentro = rasterize([(corr, 1)], out_shape=z.shape, transform=T).astype(bool) & np.isfinite(z)
    zf = np.where(np.isfinite(z), z, np.nanmax(z))
    tapa = ndi.grey_closing(zf, footprint=disk(int(HOYO_RADIO / RES_HOYOS)))
    cand = dentro & (tapa - zf > HOYO_PROF)
    lab, k = ndi.label(cand)
    area = ndi.sum(cand, lab, range(1, k + 1)) * RES_HOYOS ** 2
    zn = np.full(z.shape, np.nan, "float32")
    hoyos = np.zeros(z.shape, bool); grandes = 0
    for i in np.where(area <= HOYO_AREA)[0] + 1:
        sl = ndi.find_objects((lab == i).astype(int))[0]
        sl = tuple(slice(max(a.start - 6, 0), a.stop + 6) for a in sl)
        m = lab[sl] == i
        anillo = ndi.binary_dilation(m, iterations=4) & ~m & np.isfinite(z[sl])
        fondo = np.nanpercentile(z[sl][anillo], 25)                    # lado del lecho, no el del talud
        if fondo - np.nanmin(z[sl][m]) < HOYO_FONDO or fondo > LECHO_MAX:
            continue      # no es anómalo frente al lecho, o está pegado al talud o bajo el puente
        mm = ndi.binary_dilation(m, iterations=2) & dentro[sl]
        zn[sl][mm] = np.maximum(zf[sl][mm], fondo)
        hoyos[sl] |= mm
    grandes = int((area > HOYO_AREA).sum())
    perfil.update(width=wd, height=h, transform=T, dtype="float32", nodata=-9999, compress="deflate",
                  tiled=True, blockxsize=256, blockysize=256, count=1)
    with rasterio.open(f"{out}/relleno_hoyos.tif", "w", **perfil) as dst:
        dst.write(np.where(np.isfinite(zn), zn, -9999).astype("float32"), 1)
    lab2, k2 = ndi.label(hoyos)
    prof = [(zn - zf)[lab2 == i].max() for i in range(1, k2 + 1)]
    print(f"hoyos rellenados: {k2}, área total {hoyos.sum() * RES_HOYOS ** 2:.0f} m², "
          f"el más hondo {max(prof):.1f} m, grandes que se dejaron: {grandes}")


if __name__ == "__main__":
    rellenar_hoyos(*sys.argv[1:4])
    main(*sys.argv[1:4])
