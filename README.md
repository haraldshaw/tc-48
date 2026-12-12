# Avión TC-48 (1965) · Reconstrucción forense geoespacial, aerodinámica y oceanográfica

El 3 de noviembre de 1965, el Douglas C-54G Skymaster **TC-48** (c/n 35983) de la Fuerza Aérea Argentina desapareció entre la Base Aérea de Howard (Panamá) y San Salvador (El Salvador) con **68 personas a bordo** (54 cadetes, 5 oficiales y 9 tripulantes). Sesenta años después —tras cuatro campañas de sonar lateral en el Caribe (2015–2018) y más de 34 expediciones terrestres en la Cordillera de Talamanca— el fuselaje sigue sin aparecer.

Este repositorio reconstruye el siniestro desde documentos primarios de 1965–1966 y **11 conjuntos geofísicos públicos** verificados por SHA-256 canónico (clima horario ERA5 y vientos/ascenso en altura NCEP/NCAR de noviembre de 1965, modelo geomagnético IGRF-14 vía `ppigrf`, **38** derivadores satelitales reales de NOAA AOML y batimetría GMRT GridServer a ~245 m). **No afirmamos haber hallado el fuselaje** ni invalidamos las búsquedas en tierra; demostramos cuantitativamente por qué las búsquedas previas dejaron sin cubrir entre el **88,1% y el 99,9%** de la probabilidad posterior marítima, y acotamos tres corredores prioritarios no barridos que concentran el **87,7%** de dicha probabilidad.

> **Atlas interactivo (mapa capa por capa, animador de boyas 2017, selector S1–S7 y exportación KML/GeoJSON):** [docs/index.html](docs/index.html) (publicable vía GitHub Pages en `https://haraldshaw.github.io/tc-48/`).

---

## 1. El error de 70,5 km en `MIKE 5` y el eje real de los restos

Durante décadas, gran parte de la literatura secundaria situó el punto de reporte **`MIKE 5`** en `09°40'N, 81°30'W` (coordenada originada en *Revista Panorama*, enero de 1968). Las cartas aeronáuticas originales **USAF/USN FLIP de 1962 y 1965** y la bitácora del destructor *USS John R. Pierce* (5/11/1965) fijan el `MIKE 5` real en **`09°16'N, 081°00'W`** (antiguo `Tango 3`), **38,07 MN (70,5 km) al sudeste** de la coordenada errónea.

![Comparación geodésica entre Mike 5 real de las cartas FLIP 1965 y el Mike 5 erróneo de 1968, con los avistamientos de restos del 7 de noviembre.](figures/01-mike5-airway-audit.png)

Al proyectar sobre el elipsoide WGS-84 con la declinación geomagnética **IGRF-14 del 3/11/1965** (`+2,82°E` en Howard a `+4,28°E` en Puerto Limón):

- **Taboga VORTAC → `M-5` real:** **`90,04 MN` a `285,5°M`** (la carta FLIP imprime `90 MN` a `286°M`).
- **`M-5` real → Puerto Limón (`TIKY 380 kHz`):** **`126,75 MN` a `285,3°M`** (la carta FLIP imprime `127 MN` a `285°M`).
- **Alineación con restos del 7/11/1965:** los dos avistamientos aéreos más occidentales del Reporte JT —`A1` (`09°45'N, 82°20'W`, restos blancos brillantes sobre `1.299 m` de profundidad) y `A0` (`09°31'N, 81°50'W`, sobre `2.251 m`)— caen a apenas **`+1,46 MN` (2,7 km)** y **`−2,07 MN` (3,8 km)** del eje exacto de **`MIKE ROUTE`**. Con el `M-5` erróneo de 1968, el desvío de `A0` se dispara a `−12,57 MN` y el ascenso del T-43 (34 min) exigiría `214,2 kt` imposibles para un C-54G ([tabla completa](results/mike5_comparison.csv)).
- **Verificación cartográfica independiente:** al georreferenciar con 16 puntos de control físicos (RMS `113,2 m`, LOO-CV `154,4 m`) los mapas satelitales publicados por la Fundación TC48, la línea verde trazada desde el aeropuerto de Puerto Limón (`108,55°T`) intersecta el VORTAC de Isla Taboga con un error de apenas **`0,26 km` a lo largo de `401,47 km`** ([polígonos y trazas](data/expedition_polygons.json)).

---

## 2. 76 minutos en Zulú: fin del corrimiento horario y la barrera de Talamanca

Cuatro registros primarios independientes de 1965–1966 (`Orden OC65-58A`, `C.E. 39.226`, télex DETRESFA `031430 MBLBZR` y Albrook RCC `03/0755/rc`) confirman el despegue del TC-48 desde Howard AFB a las **`11:49Z` (`06:49` hora Panamá EST `+5R` = `05:49` hora Costa Rica CST `+6S`)**, 41 minutos después de la salida del sol (`11:08Z`). La aparente brecha de 1 hora con la declaración firmada del capitán **Álvaro Protti Fernández** (LACSA 616, salida de El Coco `12:30Z` = `06:30` CR; último contacto a ciegas `13:05Z` = `07:05` CR) proviene de haber etiquetado horarios de Costa Rica (`UTC−6`) como hora local de Panamá (`UTC−5`).

![Cronología unificada en Zulú y perfil de descenso forzado del C-54G con 2 motores inoperativos frente al relieve ETOPO 2022 de Talamanca.](figures/02-timeline-vhf-kinematics.png)

Los documentos técnicos aportan dos restricciones mecánicas clave:
1. La `Orden OC65-58A` (p. 3) deja constancia de que el TC-48 **no había cumplido los boletines obligatorios contra incendios** (`B.S. 33, 47, 55, 60, 66, 67, 68`), incluido el blindaje Micarta de conductos de comando tras el mamparo cortafuegos (diferidos hasta febrero de 1966). En un C-54G, los cables del motor #4 atraviesan la barquilla del motor interno #3 (que reportó incendio a las `12:36Z` en `5619 kHz`).
2. Según el manual USAF/USN **`AN 01-40NU-1`** y el antecedente NTSB del DC-4 Carvair a `69.710 lb`, un C-54G con **dos motores fuera** a peso estimado de emergencia (`~67.000–70.150 lb` con combustible declarado `07:30`, sin sistema de vaciado rápido) sufre un descenso forzado de **`~155–220 fpm`**. En 12.000 simulaciones Monte Carlo con vientos reales NCEP/ERA5 del 3/11/1965 ([resultados por rama](results/flight_branch_outcomes.csv)), la rama bimotor impacta en el mar en el **`77,95%`** de los vuelos, alcanza relieve total `≥400 m` solo en el **`2,45%`** (estribaciones costeras y panameñas) y penetra Talamanca interior (`≤83,10°W, ≥400 m`) apenas en el **`0,28%`** —frente al **`21,13%`** total `≥400 m` (**`14,65%`** Talamanca interior) si conservó 3 motores sanos.

---

## 3. Tormenta real de 1965 y los 3 derivadores inéditos de NOAA (2017)

Los reánalisis históricos confirman las condiciones severas descritas por las tripulaciones: entre **`46,4` y `61,5 mm`** de lluvia el 3 de noviembre sobre el corredor Cahuita–Bocas (`99–100%` de nubosidad), ascenso convectivo sostenido (`ω₅₀₀ = −0,133 a −0,136 Pa/s`) y vientos en altura a `850–700 hPa` de **`15,4–17,5 kt` desde el ENE (`063°–068°T`)** (`17,2–18,2 kt` frente a Limón), empujando hacia la costa a una aeronave bajo instrumentos con falla de radiofaro ([resumen meteorológico](results/weather_nov3_1965.csv)).

![Lluvia y viento horario ERA5 del 3 al 9 de noviembre de 1965 junto con 38 derivadores reales de NOAA AOML y los 3 derivadores lanzados el 31/10/2017.](figures/03-1965-weather-and-drifters.png)

En la base pública de **NOAA AOML Global Drifter Program** (`drifter_hourly_qc` y `drifter_6hour_qc`, **38** derivadores en el Caribe sudoccidental: **35** históricos `1998–2020` más los **3** de 2017, totalizando **`3.877`** observaciones de velocidad válidas asimiladas — [resumen del dataset](results/drifter_dataset_summary.csv)) localizamos las trayectorias satelitales completas de los **tres derivadores con pollera de 10 m** lanzados el **31 de octubre de 2017** para el experimento de la Fundación TC48 ([tabla comparativa](results/drifter_benchmark.csv)):

| ID NOAA GDP | Lanzamiento (31/10/2017) | Posición exacta a 125 h (5,2 d) | Distancia al punto Pereyra (a 125 h) | Destino final observado |
|---|---|---|---|---|
| `300234064016400` | `9.66°N, 82.52°W` (Sixaola) | `8.84°N, 81.09°W` | `39,0 MN` SO | Cruza `80.55°W` en **179 h (7,5 d)** y `80.18°W` en **204 h (8,5 d)** |
| `300234064016420` | `9.77°N, 82.65°W` (Pto. Viejo) | `8.93°N, 81.61°W` | `64,8 MN` O | Atrapado en remolino del Golfo de los Mosquitos (`8.98°N, 81.66°W`) |
| `300234064906870` | `9.87°N, 82.82°W` (Cahuita) | `8.82°N, 81.42°W` | `56,4 MN` O | Frena/encalla en `8.81°N, 81.37°W` (133 h) |

En contraste, la bitácora manuscrita original del ***USS Dodge County* (LST-722)** registra el 8 de noviembre de 1965 (a solo **5,1–5,3 días** del siniestro): un salvavidas amarillo *"Prefectura Nacional Marítima 18 Sept 1964, Nº 19079"* en **`09°21.5'N, 80°10.8'W`** (`14:45Z`), una camisa militar argentina en **`09°12.3'N, 80°33.0'W`** (`19:10Z`) y la blusa, pasaporte oficial `#13.176` y certificado de vacunación del cadete **Julio Mario Pereyra** en **`09°12.5'N, 80°33.0'W`** (`19:20Z`). Los datos históricos de NOAA (`drifter_6hour_qc`) muestran dos factores físicos convergentes: (1) el núcleo rápido de la Contracorriente Panamá–Colombia (`9.2°–9.7°N`, mediana anual `0,591 m/s`) corre sobre el talud profundo, no sobre la plataforma somera ni dentro del embahiamiento lento del Golfo de los Mosquitos (`8.5°–9.2°N`, mediana anual `0,184 m/s`; oct–dic `0,260 m/s`), y (2) los flotadores superficiales experimentan mayor empuje directo del viento (*leeway* USCG `1,8%–3,6%` para chalecos) que una boya con pollera de 10 m: en el recuadro costero `[8.5°–10.5°N, 83.5°–79.5°W]` en oct–dic, los derivadores con pollera confirmada (`n = 371`, `11` boyas) registran mediana `ve = +0,410 m/s` (`0,80 kt`), los de estado de pollera incierto según el centinela NOAA `1970-01-01` (`n = 56`, `2` boyas) `+0,500 m/s` (`0,97 kt`), y la muestra reducida de fijaciones sin pollera confirmada (`n = 27`, `3` boyas, dominada por `24` fijaciones de la boya `145555`) alcanza `+0,771 m/s` (`1,50 kt`, `+87,9%`).

---

## 4. Inversión lagrangiana y validación directa (3 al 8 de noviembre de 1965)

Asimilando las **`3.877`** observaciones reales de velocidad de derivadores NOAA AOML sobre la climatología mensual `0,25°` y acoplándolas al viento horario real ERA5 del 3 al 8 de noviembre de 1965 (con *leeway* USCG para chalecos `1,8%–3,6%` y condición de contorno de deslizamiento tangencial costero en la integración inversa):

![Inversión lagrangiana hacia atrás desde los hallazgos del 7–8 de noviembre de 1965 y validación hacia adelante por zona candidata.](figures/04-reverse-drift-inversion.png)

- **Validación hacia adelante ([tabla completa](results/drift_forward_validation.csv), separando estrictamente encallamiento y partículas a flote):** bajo los vientos reales del NNO de noviembre de 1965, las partículas lanzadas desde los polígonos someros barridos (`Exp. 1–4`) **encallan en la costa en un `71,8%–86,2%`**, dejando solo `13,8%–28,3%` a flote y apenas **`5,8%–12,6%`** a `<25 MN` de los puntos del *USS Dodge County*. En contraste, un impacto sobre **`MIKE ROUTE` en aguas profundas cerca de `A1` (`9.75°N, 82.35°W`)** mantiene a flote el `47,5%` (`65,3%` en control con pollera) y obtiene la **mayor tasa de arribo `<25 MN` en ambos regímenes (`14,6%` en chalecos; `20,9%` en pollera 10 m)**, con mediana de las partículas a flote en `9.76°N, 80.11°W` (`45,4 km` del chaleco / `78,1 km` de Pereyra — reflejando la dispersión hacia el este-noreste del flujo rápido sobre el talud). Un origen más al este (`M-5` / corte radar) sobrepasa ampliamente Colón (`79,35°W`, apenas `3,7%` a `<25 MN`).
- **Inversión hacia atrás:** las **`9.600`** trayectorias superficiales desde los 6 anclajes fechados del 7–8/11 (leídos directamente de [data/sar_recoveries_1965.csv](data/sar_recoveries_1965.csv), con deslizamiento tangencial costero; solo `1,6%` con contacto `≥50%` de los pasos, media `6,8%`) convergen con mediana en **`9.53°N, 82.01°W`** (rango intercuartílico **`82.50°W–81.69°W`**), enmarcando exactamente el corredor `A1–A0` de `MIKE ROUTE`.

---

## 5. La trampa de los 200 metros: auditoría batimétrica de las expediciones 2015–2018

Al superponer los cuatro polígonos de sonar lateral de la Fundación TC48 (georreferenciados con RMS `113,2 m`) sobre la batimetría **GMRT GridServer (~245 m)**, emerge el motivo estructural de los resultados negativos:

![Batimetría GMRT a 245 m con los 4 polígonos de sonar de la Fundación TC48, la isobata de 200 m, MIKE ROUTE y los tránsitos multihaz NOAA NCEI.](figures/05-sonar-bathymetry-gaps.png)

| Campaña | Área publicada / georref. | Prof. mediana (GMRT) | % área `<200 m` | Desvío vs. `MIKE ROUTE` | Masa posterior capturada |
|---|---|---|---|---|---|
| Exp. 1 (2015 · Cahuita) | `6.500` / `6.700 ha`† | `21,5 m` | `100,0%` | `−4,92 MN` SO | `1,26%` |
| Exp. 2 (2016 · Sixaola) | `3.500` / `3.063 ha` | `48,2 m` | `99,4%` | `−10,38 MN` SO | `0,90%` |
| Exp. 3 (2017 · Changuinola–Bocas) | `6.000` / `12.819 ha`* | `42,1 m` | `92,6%` | `−11,86 MN` SO | `3,15%` |
| Exp. 4 (2018 · Limón–Cahuita) | `8.074` / `9.743 ha` | `34,3 m` | `100,0%` | `+1,55 MN` NE | `1,14%` |
| **Total 2015–2018** | **`24.074` / `32.324 ha`†** | **`33,0 m`** | **`97,0%`** | — | **`6,45%` (93,55% sin cubrir)** |

*†Suma de sub-polígonos registrados en JSON (`6.699,7 ha` en Exp. 1; `32.323,5 ha` total); la intersección geodésica exacta entre Exp. 1A y 1B es `6,0 ha` (`5,99 ha`), dando una unión WGS-84 de `6.693,6 ha` para Exp. 1 y `32.317,3 ha` en total — la integración de probabilidad se evalúa directamente sobre la unión geométrica sin doble conteo.*  
*\*El polígono naranja graficado para la Exp. 3 abarca `12.819 ha` (2,14× las `6.000 ha` barridas publicadas), por lo que representa el corredor nominal y sobrestima la cobertura efectiva.* Los tránsitos públicos **NOAA NCEI multihaz** (`EW0304`, `MGL0804`, `EX1104`, `NA060`, etc.) son sonares de casco de gran profundidad (~25–60 m/celda) aptos para batimetría regional, **no** para detectar restos dispersos de un fuselaje de 28,6 m ([auditoría completa](results/sonar_coverage_audit.csv)).

---

## 6. Síntesis bayesiana, corredores prioritarios y sensibilidad Mar vs. Selva

Fusionando aerodinámica C-54G, horizonte VHF de LACSA 616 (`13:05Z`), deriva lagrangiana 1965 y exclusión exacta de áreas ya barridas, tres cajas mutuamente disjuntas concentran el **`87,69%`** de la probabilidad posterior marítima ([coordenadas completas](results/priority_search_boxes.csv)):

![Mapa bayesiano final con cajas prioritarias disjuntas P1–P3, sensibilidad solo-tierra S7 y comparación de escenarios S1–S6.](figures/06-bayesian-priority-targets.png)

| Prioridad | Sector no barrido | Límites WGS-84 (`Lat`, `Lon`) | Pico (`Lat`, `Lon`) | Área libre (`km²`) | Prof. mediana (`m`) | Masa posterior | Densidad (`%/100 km²`) | Equipamiento requerido |
|---|---|---|---|---|---|---|---|---|
| **P1** | Talud/cuenca `MIKE ROUTE` (Sixaola–Bocas / `A1`) | `9.48°–9.96°N`, `82.60°–82.06°W` | `9.70°N, 82.52°W` | `2.861` | `1.343 m` (`91,3% >200 m`) | **`50,59%`** | **`1,77`** | Sonar remolcado profundo / AUV `2.000 m` |
| **P2** | Brecha costera y talud (Limón–Cahuita–Pto. Viejo–Manzanillo) | `9.60°–10.04°N`, `83.00°–82.60°W` | `9.74°N, 82.62°W` | `1.267` | `484 m` (`58,0% >200 m`) | **`21,01%`** | **`1,66`** | AUV `1.400 m` + SSS somero `<200 m` |
| **P3** | Eje `MIKE ROUTE` medio (Bocas–Escudo / `A0`) | `9.24°–9.74°N`, `82.06°–81.50°W` | `9.48°N, 81.92°W` | `3.415` | `1.757 m` (`91,3% >200 m`) | **`16,09%`** | `0,47` | Sonar remolcado profundo / AUV `2.500 m` |
| **P4** | Cuenca `M-5` real / corte radar `110 MN` | `9.02°–9.52°N`, `81.50°–80.94°W` | `9.38°N, 81.50°W` | `3.417` | `885 m` (`94,0% >200 m`) | `0,77%` | `0,02` | Sonar remolcado profundo / AUV `2.500 m` |

### Sensibilidad y honestidad epistémica ([tabla S1–S7](results/model_sensitivity.csv))
- **Robustez marítima (`S1–S5`):** ya sea en la base conjunta (`S1`: `93,6%` sin cubrir, `79,0% >200 m`), rama bimotor de Protti (`S2`: `92,9%` sin cubrir), trimotor (`S3`: `88,1%`), impacto temprano tipo Albrook (`S4`: `99,9%`) o deriva con pollera sin viento (`S5`: `93,6%`), **el resultado central no cambia**: las búsquedas someras de 2015–2018 dejaron intacto el núcleo profundo (`60,7%–90,4%` a `>200 m`).
- **Hipótesis terrestre (`S7`, si se asigna `0%` de autenticidad a todos los hallazgos del mar):** este estudio **no invalida las búsquedas terrestres** en Talamanca, donde el dosel selvático dificulta enormemente la detección visual o satelital. Restringida a tierra, la probabilidad cae sobre Sixaola–Valle La Estrella–Fila de Matama (elevación media `321 m`). La verosimilitud relativa depende directamente del escenario de motores y de los hallazgos navales: (1) bajo la hipótesis de pérdida secundaria de un segundo motor solo el `0,28%` alcanza Talamanca interior `≤83,10°W` (`2,45%` todo relieve `≥400 m`), mientras que con **3 motores operativos** sube a **`14,65%`** interior (`21,13%` todo `≥400 m`), (2) los testimonios jurados más sólidos de Sixaola y Penshurst (Swaby, Medrano, Alvarado) se agrupan entre **`10:00 y 11:00 a.m.`** (`3,4–4,4 h` después del incendio), superponiéndose con los vuelos SAR a baja altura de los **C-130 y SC-54D Rescuemaster** de la USAF (idéntica célula C-54 plateada), (3) **34+ expediciones terrestres** (incluyendo *Operación Esperanza I–VII* y las verificaciones 2021–2022 de las 7 anomalías SAR de `missing.aero` en Fila de Matama) arrojaron resultado negativo, y (4) sigue documentado el pasaporte oficial `#13.176` de Pereyra en la bitácora del *USS Dodge County*. Lo que aporta este trabajo es complementar esas búsquedas mostrando que los corredores marítimos profundos (`400–1.800 m`) nunca fueron inspeccionados.
- **Limitaciones abiertas:** este estudio **no constituye una detección de restos**. Persisten incertidumbres no resueltas en los archivos primarios (paso por `M-5` a `12:27Z` vs. `12:36Z`, tensión cinemática del `ETA 13:20Z` desde Bocas del Toro en la última llamada de Protti, ausencia de trazas diarias reales de corrientes oceánicas para noviembre de 1965, y la entrada no explicada de restos humanos del 7–8/11 en el Reporte JT). **Confirmar la ubicación final del TC-48 requiere inspección física con AUV/sonar de gran profundidad sobre `P1` y `P2`.**

---

## Reproducción

Probado con Python 3.13 en Linux (requiere ~22 MB de descarga directa desde NOAA, Open-Meteo, GMRT y Natural Earth; **cero API keys**; ~500 MB totales incluyendo `.venv`). Ver detalles completos y licencia MIT en [METHODOLOGY.md](METHODOLOGY.md) y [LICENSE](LICENSE).

```sh
python3 -m venv .venv
./scripts/py.sh -m pip install -r requirements.txt
./scripts/py.sh -m analysis.run
./scripts/py.sh -m pytest -v analysis/
```

El controlador [analysis/run.py](analysis/run.py) descarga los **11** conjuntos públicos en `cache/` (ignorado por git), verifica en modo *fail-closed* sus digests SHA-256 canónicos y cobertura completa contra [results/sources.sha256](results/sources.sha256), regenera las **6** láminas en [figures/](figures/), escribe las **9** tablas cuantitativas en [results/](results/) y exporta el paquete estático del atlas interactivo en [docs/data/](docs/data/) (`tc48_web.json` + `overlay_S1..S7.png`). Para explorar la web localmente: `python3 -m http.server --directory docs 8000`.
