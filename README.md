# Bordos Tres Culturas

## Perfiles

![Margen izquierda](resultados/perfil_margen_Izquierda.png)

![Margen derecha](resultados/perfil_margen_Derecha.png)

## Bordos

![Mapa de bordos](resultados/mapa_bordos.png)

## Árboles y edificios

![Árboles y edificios](resultados/mapa_obstaculos.png)

## Temporada por mes

![Temporada por mes](resultados/temporada_por_mes.png)

## Bordo libre por tramo

![Bordo libre por tramo](resultados/bordo_libre_por_tramo.png)

## Tablas

- [Puntos bajos](resultados/puntos_bajos.csv): tramos con bordo libre < 1 m sobre el NAME
- [Resumen por margen](resultados/resumen_por_margen.csv)
- [Temporada por mes](resultados/temporada_por_mes.csv)
- [Bordo libre por tramo](resultados/bordo_libre_por_tramo.csv)

## Datum

Las cotas del MDT (IMTA) y los niveles de la presa (Endhó) usan bancos de nivel distintos:

| Referencia | Endhó | IMTA | INEGI |
|---|---|---|---|
| Cresta del vertedor | 2018.00 | | 2022.04 |
| Banco IMTA | | 2026.44 | 2033.97 |

Se usa **Endhó = IMTA + 3.49**: el banco IMTA marca 2026.44 en el MDE y 2033.97 en INEGI (diferencia 7.53), y INEGI = Endhó + 4.04.

Se revisó también una liga de 4.77 con el espejo de agua del MDE (2013.67) contra la presa en los días del vuelo (2018.44), pero no se confirmó: no sabemos de qué fuente y fecha es esa superficie del agua, y la comparación contra el modelo de INEGI no la apoya. Queda pendiente confirmar con puntos GPS en terreno desnudo.

Equivalencias (Endhó → MDE): cresta 2018.00 → 2014.51; nivel máximo registrado 2019.38 → 2015.89; NAME 2020.00 → 2016.51; NAME + 1 m 2021.00 → 2017.51.

## Revisión del banco de nivel IMTA

![Banco de nivel IMTA en el MDE](resultados/banco_imta_mde_v2.png)

Punto azul: coincide, hay una diferencia de .11. 
Punto rojo (supervisión): está 2.6 m al sur y el MDE baja a 2025.40 por el canal 
Con ese punto sería 4.53 en vez de 3.49.

## Tirante

![Tirante](resultados/tirante_relleno/tirante.png)

Tirante = nivel de la presa − topografía IMTA (NAMO 2014.51, nivel máximo 2015.89 y NAME 2016.51 en el MDE). El IMTA no pudo medir el fondo en los primeros ~1,020 m aguas arriba. De los 310 a los 1,020 m el DEM solo tiene el espejo de agua (plano en 2013.67); ese tramo se rellenó con la forma del fondo medido aguas abajo (1,040 a 1,200 m), con una profundidad que crece poco a poco: casi nada en los 300 m, donde el MDE ya trae fondo, hasta 1.5 m bajo el agua en los 1,030 m, igual que el fondo medido. Así el fondo baja de 2013.47 a 2012.18 en el MDE (2016.96 a 2015.67 Endhó), sin escalones y sin tocar el MDE original. Los primeros 300 m se dejan como vienen en el MDE: ahí el fondo sube hasta unos 2018.6 Endhó (arriba del NAMO y abajo del NAME), y tenemos la teoría de que ese punto alto es el que regresa el agua hacia el centro de Tula en las crecidas. También se rellenaron 42 hoyos chicos del lecho (hasta 60 m² y al menos 3 m abajo del lecho que los rodea), que parecen errores al juntar la batimetría con la nube de puntos.

![Perfil a lo largo del río](resultados/perfil_longitudinal.png)

![Relleno del cauce](resultados/relleno/relleno_control.png)

## Archivos

| Archivo | Contenido |
|---|---|
| `datos/bordos.gpkg` | Eje por margen |
| `resultados/bordo_analisis.gpkg` | Bordo por cota, puntos bajos, bordos y obstáculos |
| `estilos/` | Estilos QGIS para el MDT y las capas |
| `gee_obstaculos.py` | Dosel (Meta), NDVI 2025 (Sentinel-2) y edificios (Open Buildings) desde Earth Engine |
| `bordo_analisis.py` | Perfil, frecuencias y puntos bajos; excluye árboles y edificios |
| `temporada_por_mes.py` | Tabla y figura mes × cota |
| `bordo_libre_por_tramo.py` | Bordo libre sobre el NAME del punto más bajo de cada tramo de 100 m |
| `mapa.py` | Mapa del bordo por cota |
| `mapa_obstaculos.py` | Mapa de árboles y edificios sobre y cerca del bordo |
| `tirante.py` | Tirante para NAMO, nivel máximo y NAME (GeoTIFF de 1 m en `resultados/tirante/`, no se suben) |
| `rellenar_cauce.py` | Fondo del cauce donde no hay batimetría y hoyos del lecho (parches en `resultados/relleno/`) |
| `perfil_longitudinal.py` | Perfil a lo largo del río: bordos, fondo, agua del vuelo y tramo sin batimetría |
| `banco_imta.py` | Mapa del banco de nivel IMTA en el MDE: punto medido vs punto de Ariel |

## Uso

```
pip install -r requirements.txt
python temporada_por_mes.py niveles_endho.xlsx resultados
python gee_obstaculos.py datos/bordos.gpkg bordo datos <proyecto_gee>
python bordo_analisis.py MDT_27102025.tif niveles_endho.xlsx datos/bordos.gpkg bordo resultados datos/satelite.tif
python bordo_libre_por_tramo.py niveles_endho.xlsx resultados
python mapa.py MDT_27102025.tif resultados/bordo_analisis.gpkg resultados/mapa_bordos.png
python mapa_obstaculos.py MDT_27102025.tif resultados resultados/mapa_obstaculos.png
python banco_imta.py MDT_27102025.tif resultados/bordo_analisis.gpkg resultados/banco_imta_mde_v2.png
python rellenar_cauce.py MDT_27102025.tif resultados/bordo_analisis.gpkg resultados/relleno
python tirante.py MDT_27102025.tif resultados/bordo_analisis.gpkg resultados/tirante_relleno resultados/relleno/relleno_parche.tif resultados/relleno/relleno_hoyos.tif
python perfil_longitudinal.py MDT_27102025.tif resultados resultados/perfil_longitudinal.png
```

MDT: `MDT_27102025.tif` (EPSG:32614), modelo de elevación del IMTA. Niveles: registro diario de la presa Endhó 1995–2025.



