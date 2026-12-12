# Metodología, procedencia documental y guía de reproducción — TC-48 (1965)

Este documento detalla la procedencia exacta de las fuentes primarias, los supuestos matemáticos y físicos de cada módulo bajo `analysis/`, el registro de conflictos documentales sin ocultar discrepancias, y los pasos para reproducir integralmente las figuras y tablas.

---

## 1. Reproducción limpia

Requisitos: Python 3.13 (probado en Linux con Python 3.13.18), conexión a internet para la primera descarga (~22 MB; cero claves API) y ~500 MB libres para el entorno virtual (~465 MB) y los datos en caché (~22 MB). En Linux estándar puede ejecutarse `.venv/bin/python` directamente; en NixOS, `./scripts/py.sh` añade `/run/current-system/sw/share/nix-ld/lib` a `LD_LIBRARY_PATH` automáticamente.

```sh
python3 -m venv .venv
./scripts/py.sh -m pip install -r requirements.txt
./scripts/py.sh -m analysis.run
./scripts/py.sh -m pytest -v analysis/
```

- Para reutilizar un directorio de caché ya descargado: `TC48_CACHE=/ruta/al/cache ./scripts/py.sh -m analysis.run`.
- **Verificación de integridad (*fail-closed* por defecto):** `analysis/run.py` valida la existencia, unicidad de claves y cobertura 1:1 de [results/sources.sha256](results/sources.sha256) **antes** de realizar descargas de red (manifiestos ausentes, vacíos, duplicados o truncados abortan de inmediato incluso bajo `--allow-upstream-drift`). Luego valida los **11** archivos descargados mediante hashes SHA-256 **canónicos** (`canonical_sha256` en `analysis/fetch.py` omite únicamente el campo volátil `"generationtime_ms"` del JSON ERA5 y hashea los arreglos numéricos exactos `(latitude, longitude, z)` del NetCDF3 ETOPO 2022 para evitar falsas fallas por sellos de tiempo del servidor ERDDAP). Si una fuente pública actualiza sus registros en el futuro, la ejecución se detiene con `UpstreamDriftError`; pueden usarse `--allow-upstream-drift` (advertir sin abortar únicamente ante `UpstreamDriftError` con manifiesto completo válido) o `--update-manifest` (regenerar el manifiesto deliberadamente).
- **Tiempo de ejecución verificado:** ~13 s con caché caliente (24 pruebas `pytest`, incluyendo renderizado de las 6 láminas, ejecución de `export_web_bundle` en directorio temporal y validación estricta de los archivos KML XML y GeoJSON publicados en `docs/data/`, en ~18 s).
- **Atlas web interactivo (`docs/`):** [analysis/web_export.py](analysis/web_export.py) exporta automáticamente `docs/data/tc48_web.json` (~180 KB), las 7 capas RGBA `docs/data/overlay_S1..S7.png` (remuestreadas `3×` a `483 × 243` px) y los polígonos prioritarios descargables `docs/data/tc48-priority-corridors-P1-P3.kml` y `.geojson` directamente desde los arreglos verificados del pipeline; todos los KPIs, tablas, capas del mapa, gráficos SVG e inspector de profundidad (`0,02°` ≈ 2,2 km GMRT/ETOPO) leen ese JSON en vivo (mientras la prosa narrativa resume la corrida de referencia). El frontend estático ([docs/index.html](docs/index.html), [docs/styles.css](docs/styles.css), [docs/app.js](docs/app.js)) usa Leaflet 1.9.4 + SVG nativo sin paso de compilación y puede servirse en GitHub Pages (`docs/`) o localmente con `python3 -m http.server --directory docs 8000`.

---

## 2. Fuentes primarias y datos públicos verificados

### 2.1 Datos archivísticos tabulados en `data/`
- [data/archive_timeline.csv](data/archive_timeline.csv) *(consumido por `analysis/figures.py`)*: Cronología unificada en UTC (Zulú), Panamá EST (`+5R`) y Costa Rica CST (`+6S`) construida a partir de la Orden `N° OC65-58 A` (16/12/1965), `C.E. 39.226` (5/5/1966), `Orden OP66-36 A` (16/11/1966), télex de Balboa `031153 MBLBYS` / `031430 MBLBZR`, logs Albrook RCC Misión #78 (`03/0755/rc`, `03/1105/rc`), declaración firmada del capitán Álvaro Protti Fernández (31/8/1966) y acta del jefe de Bomberos de Puerto Limón (6/9/1966).
- [data/sar_recoveries_1965.csv](data/sar_recoveries_1965.csv) *(consumido por `analysis/kinematics.py`, `analysis/drift.py` y `analysis/figures.py`)*: 17 registros geolocalizados de avistamientos y recuperaciones del 5 al 9 de noviembre de 1965 (bitácora manuscrita original del *USS Dodge County* LST-722, páginas 11–14; tablas `OBJETOS AVISTADOS` y `OBJETOS RETIRADOS` del Reporte JT; archivo GSAF #1394).
- [data/waypoints_1965.csv](data/waypoints_1965.csv) *(consumido por `analysis/kinematics.py`)*: Coordenadas WGS-84 verificadas de aeródromos, radioayudas de 1965 (`M-5` `09°16'N 81°00'W` de cartas FLIP 1962/1965, `TBG`, `TIKY 380 kHz`, `MRLM`, `MPBO`, `MROC`, `MSSS`) y puntos costeros/orográficos.
- [data/expedition_polygons.json](data/expedition_polygons.json) *(consumido por `analysis/coverage.py`)*: Polígonos georreferenciados de las 4 expediciones de sonar (2015–2018) y trazas verde/magenta de los mapas publicados por la Fundación TC48, calibrados con 16 puntos de control físicos OSM mediante homografía proyectiva en plano tangente ENU (`RMS = 113,2 m`, `LOO-CV = 154,4 m`).
- [data/witnesses_1965.csv](data/witnesses_1965.csv) *(catálogo archivístico de referencia, no utilizado como verosimilitud numérica en la grilla bayesiana marítima)*: 10 núcleos testimoniales de Costa Rica y Panamá con auditoría explícita de desfasaje horario respecto del lanzamiento SAR USAF (`15:30Z` = `09:30` CR).

**Referencias documentales externas no descargadas en tiempo de ejecución** (consultadas para transcripción manual y georreferenciación):
- Bitácora manuscrita del *USS Dodge County* LST-722 (`https://tc48.org/wp-content/uploads/2018/09/bitacora-USS-Dodge-County.pdf`, pp. 11–14).
- Declaración firmada del capitán Álvaro Protti Fernández (`https://tc48.org/wp-content/uploads/2021/03/TC48_Foundation_lacsa.jpg`, 31/8/1966).
- Mapa de las Expediciones 1–4 de la Fundación TC48 (`https://tc48.org/wp-content/uploads/2021/05/tc48org-Expedition-4-Map.jpg`).
- Coeficientes geomagnéticos **IGRF-14**: provistos internamente por el paquete Python `ppigrf` (`IGRF14.shc`), evaluados en `1965-11-03 12:36Z`.

### 2.2 Los 11 conjuntos geofísicos descargados por `analysis/fetch.py`
Todos los archivos en `cache/` son consumidos activamente por el pipeline:
1. **Open-Meteo ERA5 (`era5_1965_grid.json`):** reánalisis horario real del 3 al 10 de noviembre de 1965 en 12 estaciones a lo largo del corredor Limón–Cahuita–Sixaola–Bocas–Escudo–`M-5`–Coclé–Lagarto–Colón–Howard (`wind_speed_10m`, `wind_direction_10m`, `wind_speed_100m`, `precipitation`, `cloud_cover`, `pressure_msl`).
2. **NOAA PSL NCEP/NCAR Reanalysis 1 (`ncep_r1_uwnd_1965.ascii`, `ncep_r1_vwnd_1965.ascii`, `ncep_r1_omega_1965.ascii`):** vientos 6-horarios en altura (`1000–500 hPa`) del **3 al 10 de noviembre de 1965** (`32` pasos) y velocidad vertical `omega` (`500 hPa`) del **3 al 4 de noviembre de 1965** (`8` pasos 6-horarios cubriendo el evento convectivo del siniestro).
3. **NOAA AOML Global Drifter Program (`aoml_drifter_6hour_qc.csv`, `aoml_drifter_tc48_2017_hourly.csv`, `aoml_drifter_monthly_oct_dec.csv`):** **38** derivadores caribeños (`35` históricos `1998–2020` + los `3` derivadores lanzados el `31/10/2017` `300234064016400`, `300234064016420`, `300234064906870`, totalizando `3.877` observaciones válidas de velocidad) y climatología mensual `0,25°`. El estado de pollera (`classify_drogue_status`) respeta explícitamente el esquema NOAA ERDDAP (`_FillValue` = pollera sujeta; centinela `1970-01-01T00:00:00Z` = estado incierto desde el inicio, nunca clasificado como «sin pollera»).
4. **Relieve, batimetría y costas (`etopo2022_15s.nc`, `gmrt_tc48_med.tif`, `ne_10m_land.geojson`, `ncei_multibeam_sw_carib.geojson`):** NOAA ETOPO 2022 15 arc-seg (`~464 m`), Lamont-Doherty GMRT GridServer (`~245 m` med-res GeoTIFF), líneas de costa Natural Earth 10 m y tránsitos multihaz NOAA NCEI.

---

## 3. Arquitectura de los modelos físicos y estadísticos

### 3.1 Geodesia, declinación y horizontes radio/radar (`analysis/geomag.py`, `analysis/kinematics.py`)
- Todas las distancias y acimuts de referencia (`mike5_comparison.csv`, corte radar, líneas de costa y áreas de polígonos) se calculan sobre el elipsoide **WGS-84** (`pyproj.Geod`). Los pasos discretos locales usan aproximación esférica/plano tangente: `analysis/kinematics.py` emplea `60 MN/°` (`111.120 m/°`, `Δlat = Δy_MN / 60`, `Δlon = Δx_MN / (60 cos φ)`) con `dt = 1 min`, y `analysis/drift.py` emplea `111.195 m/°` (`Δlat = Δy / 111.195`, `Δlon = Δx / (111.195 cos φ)`) con `dt = 30 min`, con error relativo `<0,6%` isotrópico (`<0,1%` a lo largo del eje WNW–ESE de `MIKE ROUTE`) sobre `<250 km` en `9°–10°N`.
- El horizonte radar (FAA Semaphore Hill, `870 ft` ASL, **`99,52 MN`** al punto `110 MN` de Taboga, **`19,96 MN`** al NO de `M-5` real) y el horizonte VHF (LACSA 616 a `9.500 ft` vs. TC-48 a `1.500 ft`) se evalúan con refracción estándar `k = 4/3` (`d_MN ≈ 1,23 · (√h₁ + √h₂)`), obteniendo `2.652 ft` geométricos y `5.291 ft` con inclinación de haz `0,25°`.
- La simulación aerodinámica ejecuta **12.000 trayectorias** (`4.000` por rama, paso `1 min`, semilla fija `19651103`) desde las `12:36Z` integrando vientos reales `850 hPa` → superficie ERA5, declinación IGRF-14, deriva sin corrección de viento ante falla de ADF, y verificación de colisión contra ETOPO 2022 ([results/flight_branch_outcomes.csv](results/flight_branch_outcomes.csv)):
  - **Rama 0 (`Early_Albrook`):** pérdida estructural/incendio rápido a `3–22 min` de `12:36Z` (`99,65%` impacto marítimo; `0,00%` relieve `≥400 m`).
  - **Rama 1 (`TwoEng_Protti`):** pérdida secundaria del motor #4 vía mamparo sin `B.S. 55` (`TAS 134 ± 9 kt`, descenso forzado `188 ± 32 fpm` calibrado a `AN 01-40NU-1` y NTSB Carvair `HI-168` a `69.710 lb`): `77,95%` mar, `17,95%` llanura `<400 m`, **`2,45%` todo relieve `≥400 m`**, **`0,28%` Talamanca interior (`≤83,10°W, ≥400 m`)**, `1,65%` llegada a Limón.
  - **Rama 2 (`ThreeEng_Protti`):** solo motor #3 en bandera (`TAS 158 ± 12 kt`, capaz de sostener altitud hasta falla tardía o impacto en tormenta): `36,85%` mar, `25,38%` llanura `<400 m`, **`21,13%` todo relieve `≥400 m`**, **`14,65%` Talamanca interior**, `16,65%` llegada a Limón.

### 3.2 Modelo oceánico y deriva lagrangiana (`analysis/drift.py`)
- El campo medio de corrientes en noviembre (`0,125°`, `29 × 37` nodos exactos en `[8.25°–11.75°N, 83.75°–79.25°W]`) asimila mediante interpolación óptima gaussiana (`σ = 0,28°`, peso `2,5×` para oct–dic) las **`3.877`** observaciones reales de velocidad de `drifter_6hour_qc` sobre la climatología mensual AOML (evitando la sobreestimación de la grilla `0,25°` dentro del embahiamiento lento del Golfo de los Mosquitos). No se aplica encogimiento arbitrario del prior ni amplificación artificial de corrientes profundas (`shelf_factor ≤ 1,00` en todo el dominio, atenuando progresivamente la capa límite únicamente sobre plataforma somera `<200 m`). Las consultas fuera de la grilla se sujetan al borde más cercano (*nearest-edge clamping*) en `OceanCurrentField.uv()` para evitar extrapolación lineal no acotada.
- La turbulencia de mesoescala se modela como proceso **Ornstein–Uhlenbeck AR(1)** (`T_L = 24 h`) con desviaciones estándar empíricas (`σ_u = 0,252 m/s`, `σ_v = 0,179 m/s`, acotadas por seguridad a `[0,16, 0,28]` y `[0,15, 0,26] m/s`) medidas directamente de los residuos de todos los derivadores reales de oct–dic con `lat ≤ 10,6°N` en el dominio caribeño descargado (`[8.2°–10.6°N, 83.8°–79.2°W]`). En [results/drifter_benchmark.csv](results/drifter_benchmark.csv), `drogued_at_125h` se informa exclusivamente para los 3 derivadores de 2017 y `drogue_status_transit` (`drogued`, `undrogued`, `uncertain`) para los 21 tránsitos evaluados.
- El efecto del viento superficial real ERA5 (`1965-11-03..08`) incorpora *leeway* USCG para chalecos salvavidas (`1,8%–3,6%`, divergencia `±18°`) y uniformes semisumergidos (`0,8%–2,0%`), contrastado contra un control de derivador con pollera de `10 m` (`0,0%–0,3%`).
- **Condición de contorno costero y bordes del dominio:**
  - En **integración inversa** (`9.600` trayectorias superficiales + `1.600` control con pollera, desde los 6 anclajes fechados leídos directamente de [data/sar_recoveries_1965.csv](data/sar_recoveries_1965.csv)), `0/9.600` partículas abandonan el dominio. Cuando un paso toca tierra (`ETOPO ≥ 0`), se aplica deslizamiento tangencial por componente (`lat` o `lon`) y, en esquinas cóncavas, un desplazamiento mínimo hacia mar abierto (`~0,008°`) en lugar de congelar la partícula; esto reduce el contacto prolongado (`≥50%` de los pasos) al **`1,6%`** (media `6,8%`).
  - En **validación directa**, las partículas que tocan costa quedan marcadas como **encalladas (`stranded`)**, y las estadísticas de posición mediana y distancia a los hallazgos del 8 de noviembre (`floating_median_nov8_lat/lon`, `floating_dist_to_*_km` en [results/drift_forward_validation.csv](results/drift_forward_validation.csv)) se calculan **exclusivamente sobre la fracción que permanece a flote**, evitando promedios bimodales distorsionados. En las zonas de control orientales (`Corridor B`/`C`), una fracción de partículas rápidas que sobrepasan Colón por `>70 MN` cruza el borde oriental de la grilla ETOPO (`79,0°W`), permaneciendo con velocidad sujetada al borde del campo de corrientes sin afectar la métrica `<25 MN` del *USS Dodge County* ni el posterior bayesiano.

### 3.3 Fusión bayesiana y auditoría de cobertura (`analysis/coverage.py`, `analysis/synthesis.py`)
- Grilla operativa `0,02° × 0,02°` (`~2,2 × 2,2 km`, `81 × 161` celdas exactas en `[8.70°–10.30°N, 83.60°–80.40°W]`).
- La cobertura combinada de las Expediciones 1–4 (`ALL_EXP_1_4`) se integra directamente mediante submuestreo `3×3` por celda sobre la **unión geodésica** (`union_poly`) de polígonos (eliminando cualquier posibilidad de doble conteo por solapamiento, incluido el de `6,0 ha` / `5,99 ha` entre Exp. 1A y 1B, y garantizando consistencia exacta `<0,05%` entre [results/sonar_coverage_audit.csv](results/sonar_coverage_audit.csv) y [results/model_sensitivity.csv](results/model_sensitivity.csv)).
- Las cuatro cajas prioritarias `P1–P4` en [results/priority_search_boxes.csv](results/priority_search_boxes.csv) son **estrictamente disjuntas** (`lon` semiabierto, intersección interior `0,0`) y excluyen la fracción ya barrida (`unscanned_frac = 1 - scanned_frac`).

---

## 4. Conflictos documentales y limitaciones conocidas

1. **Tensión horaria en `M-5` (`12:27Z` vs. `12:36Z`):** `03/0755/rc` (vía Torre David) reporta paso por `M-5` a las `12:27Z`, mientras `031430 MBLBZR` y `OC65-58A` citan `12:36Z pasando M5`. La mezcla inicial modela ambos casos (`65%` / `35%`).
2. **Tensión cinemática en la llamada de `13:05Z`:** desde Bocas del Toro (`MPBO`) hasta Puerto Limón (`MRLM`) hay **`58,7 MN`**; un `ETA 13:20Z` (`15 min`) implicaría `234,8 kt`, físicamente imposible para un C-54G averiado. Esto sugiere error de estima del navegante bajo estrés IFR, una posición real ya al NO de Bocas del Toro (coherente con `A1` a `42,6 MN` de Limón), o imprecisión de reloj en la declaración de Protti escrita 10 meses después.
3. **Ausencia de corrientes diarias reales de noviembre de 1965:** el reánalisis ERA5/NCEP sí provee vientos reales de 1965, pero no existen mediciones satelitales altimétricas ni derivadores oceánicos de 1965; el campo de corrientes proviene de estadísticas empíricas NOAA (`1998–2020`, `38` derivadores, `3.877` obs.) más variabilidad turbulenta de mesoescala.
4. **Profundidad de detección vs. batimetría GMRT:** la grilla GMRT GridServer tiene ~245 m de resolución y no puede detectar una aeronave; sirve únicamente para perfilar taludes, cañones y el límite operativo de 200 m.
5. **Alcance y modelo de amenaza:** repositorio de análisis científico reproducible sobre datos públicos de solo lectura; no procesa credenciales ni ejecuta código no confiable.
