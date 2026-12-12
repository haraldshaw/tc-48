/* Interactive Forensic Atlas — TC-48 (1965)
 * Zero-dependency ES2020 + Leaflet 1.9.4 + custom responsive SVG charts.
 * Reads KPIs, layers, overlays, charts, tables, and cursor-inspector rasters live from ./data/tc48_web.json.
 */
(function () {
  "use strict";

  const I18N = {
    es: {
      page_title: "Avión TC-48 (1965) · Atlas Forense Interactivo",
      nav_map: "Mapa",
      nav_timeline: "Cronología",
      nav_aero: "Descenso",
      nav_sonar: "Trampa 200 m",
      nav_boxes: "Corredores",
      nav_limits: "Límites",
      hero_eyebrow: "FUERZA AÉREA ARGENTINA · DOUGLAS C-54G SKYMASTER · 3 DE NOVIEMBRE DE 1965",
      hero_title: "Por qué 60 años de búsquedas no encontraron el TC-48 — y dónde mirar ahora",
      hero_lead:
        "El 3 de noviembre de 1965, el TC-48 desapareció entre Howard AFB (Panamá) y San Salvador con <strong>68 personas a bordo</strong> (54 cadetes, 5 oficiales y 9 tripulantes). Esta exploración interactiva cruza documentos primarios de 1965–1966 con 11 conjuntos geofísicos públicos verificados por SHA-256: tormenta horaria ERA5/NCEP de 1965, declinación IGRF-14, 38 derivadores satelitales reales de NOAA AOML y batimetría GMRT a ~245 m.",
      honesty_tag: "ALCANCE HONESTAMENTE ACOTADO",
      honesty_body:
        "Este análisis <strong>no es una detección física del avión</strong> ni invalida las búsquedas en tierra. Aporta un mapa abierto y auditable que muestra qué sectores marítimos profundos nunca fueron barridos, construido sobre el archivo y las expediciones que las familias y la Fundación TC-48 hicieron públicos.",
      kpi_m5_label: "Error histórico en MIKE 5",
      kpi_missed_label: "Probabilidad marítima sin sonar",
      kpi_deep_label: "Masa posterior en aguas >200 m",
      kpi_deep_sub: "Sobre el talud y cuenca bajo MIKE ROUTE real",
      kpi_top3_label: "Concentrado en 3 cajas disjuntas",
      kpi_top3_sub: "Corredores prioritarios P1–P3 sin barrido previo",
      map_kicker: "01 · ATLAS INTERACTIVO",
      map_title: "Explorá el corredor Caribe–Talamanca capa por capa",
      btn_kml: "Descargar P1–P3 (.kml)",
      btn_geojson: "Descargar (.geojson)",
      preset_1: "Error MIKE 5",
      preset_2: "Trampa 200 m",
      preset_3: "Boyas 2017 vs. 1965",
      preset_4: "Cajas P1–P3",
      preset_5: "Sensibilidad Selva (S7)",
      scenario_label: "Hipótesis activa (heatmap):",
      play_label: "Reproducir",
      pause_label: "Pausar",
      jump_125: "Saltar a 125 h (5,2 d · Dodge County)",
      tick_0: "0 h (31/10)",
      tick_125: "125 h (5,2 d · hallazgos 1965)",
      tick_179: "179 h (#400 → 80,55°W)",
      tick_235: "235 h",
      tz_utc: "Zulú (UTC)",
      tz_pan: "Panamá (UTC−5)",
      tz_cr: "Costa Rica (UTC−6)",
      layers_title: "Capas y mapa base",
      base_dark: "Oscuro",
      base_ocean: "Océano",
      base_sat: "Satelital",
      hud_hint: "Mové el cursor o tocá el mapa para inspeccionar profundidad (~2,2 km GMRT/ETOPO) y desvío",
      leg_mike_real: "MIKE ROUTE real (FLIP 1965)",
      leg_mike_myth: "Ruta con M-5 mito (1968)",
      leg_iso200: "Isobata 200 m (GMRT)",
      leg_exp: "Sonar 2015–2018 (Exp. 1–4)",
      leg_pbox: "Cajas prioritarias P1–P3",
      leg_debris: "Restos 7–8/11/1965",
      tl_kicker: "02 · CRONOLOGÍA UNIFICADA",
      tl_title: "76 minutos en Zulú: fin del corrimiento de 1 hora",
      tl_sub:
        "Cambiá el huso horario para ver exactamente los mismos registros primarios en UTC (Zulú), Panamá (EST, UTC−5) o Costa Rica (CST, UTC−6). La aparente brecha con la declaración del capitán Álvaro Protti (LACSA 616) desaparece al alinear ambos husos.",
      aero_kicker: "03 · AERODINÁMICA C-54G Y RELIEVE",
      aero_title: "Descenso forzado con 2 motores frente a la pared de Talamanca",
      aero_sub:
        "Las comunicaciones primarias reportan incendio en un motor (#3 en 5619 kHz; #4/derecho en la declaración de Protti). La Orden OC65-58A (p. 3) documenta que no estaban cumplidos los boletines obligatorios contra incendios (B.S. 33, 47, 55, 60, 66–68), por lo que la pérdida secundaria de un segundo motor es una hipótesis técnica plausible — no un hecho confirmado. Por eso el modelo evalúa ambas ramas: con 2 motores fuera (~155–220 fpm) el avión no supera la cordillera; con 3 motores sanos, Talamanca sigue siendo aerodinámicamente alcanzable.",
      profile_chart_title: "Perfil de altitud vs. relieve real ETOPO 2022 (M-5 → Sixaola → Fila Matama → El Coco)",
      profile_hint: "Pasá el cursor o tocá el gráfico para inspeccionar cada milla náutica",
      mc_chart_title: "Monte Carlo C-54G (12.000 vuelos · vientos reales 3/11/1965)",
      mc_note: "Se muestran por separado todo terreno ≥400 m (incluyendo estribaciones costeras) y Talamanca interior (≤83,10°W, ≥400 m).",
      sonar_kicker: "04 · BATIMETRÍA GMRT Y DERIVA 1965",
      sonar_title: "La trampa de los 200 metros y por qué encalla la plataforma somera",
      sonar_sub:
        "El sonar lateral remolcado disponible en 2015–2018 (EdgeTech, techo ~200 m) restringió el 97% del barrido a la plataforma costera (profundidad mediana 33 m). Al mismo tiempo, bajo los vientos reales del NNO de noviembre de 1965, entre el 72% y el 86% de las partículas lanzadas desde esa plataforma encallan en la costa antes de llegar al cinturón del USS Dodge County.",
      hist_title: "Distribución batimétrica del posterior marítimo (0–2.800 m)",
      hist_hint: "Pasá el cursor o tocá una barra para ver el detalle por profundidad",
      drift_val_title: "Validación directa 3–8/11/1965 por zona candidata",
      reg_vest: "Chalecos 1965",
      reg_drog: "Pollera 10 m",
      drift_note: "Encallamiento y posiciones a flote se reportan estrictamente separados (sin promedios bimodales).",
      exp_table_title: "Auditoría batimétrica de las 4 campañas de sonar (Fundación TC-48, 2015–2018)",
      th_campaign: "Campaña",
      th_area: "Área pub. / georref.",
      th_depth: "Prof. mediana (GMRT)",
      th_lt200: "% <200 m",
      th_xt: "Desvío vs. MIKE ROUTE",
      th_cap: "Masa posterior capturada",
      prio_kicker: "05 · PLAN PRIORITARIO Y ROBUSTEZ",
      prio_title: "Corredores disjuntos sin sonar y sensibilidad Mar vs. Selva",
      prio_sub:
        "Hacé click en cualquier corredor para enfocarlo en el mapa. En los cinco escenarios marítimos rivales (S1–S5), entre el 88,1% y el 99,9% de la probabilidad quedó fuera del sonar 2015–2018.",
      sens_title: "Robustez ante hipótesis rivales (S1–S6)",
      land_title: "¿Y la hipótesis terrestre en Talamanca (S7)?",
      land_p1:
        "Este análisis <strong>no invalida las búsquedas terrestres</strong> en Talamanca, donde el dosel selvático y la topografía hacen que hallar restos sea extremadamente difícil. La probabilidad de alcanzar la cordillera depende directamente del escenario de motores y del peso asignado a los hallazgos marítimos:",
      btn_view_s7: "Ver escenario S7 y testigos en el mapa ↑",
      lim_kicker: "06 · TRANSPARENCIA METODOLÓGICA",
      lim_title: "Conflictos abiertos y limitaciones conocidas",
      cred_kicker: "RECONOCIMIENTO Y REPRODUCIBILIDAD",
      cred_title: "Construido sobre 60 años de búsqueda y datos abiertos",
      cred_p1:
        "Este trabajo no habría sido posible sin la perseverancia de las familias de los 68 tripulantes y cadetes del TC-48 y de la <strong>Fundación TC-48</strong> al digitalizar y publicar bitácoras navales, declaraciones y mapas de expediciones, ni sin los equipos de búsqueda terrestre en Costa Rica y Panamá.",
      cred_p2:
        "Todos los cálculos, figuras y este archivo web se regeneran en un solo comando desde 11 conjuntos públicos (Open-Meteo ERA5, NOAA PSL NCEP/NCAR, NOAA AOML GDP, NOAA ETOPO 2022, Lamont-Doherty GMRT, NOAA NCEI Multibeam y Natural Earth) verificados por SHA-256 canónico, sin claves API.",
      link_repo: "Repositorio GitHub ↗",
      link_meth: "Metodología completa ↗",
      link_sha: "Manifiesto SHA-256 ↗",
      colophon:
        "En memoria de las 68 personas a bordo del Douglas C-54G TC-48 (3 de noviembre de 1965) · Licencia MIT · Datos públicos verificados.",
      layers: {
        mike_real: "MIKE ROUTE real (FLIP 1965)",
        mike_myth: "Ruta con M-5 mito (1968)",
        isobaths: "Isobatas GMRT (200 m y 1.000 m)",
        expeditions: "Polígonos sonar 2015–2018",
        recoveries: "Restos y avistamientos 7–8/11",
        plumes: "Plumas inversas 1965 (9.600)",
        drifters: "3 boyas NOAA (31/10/2017)",
        heatmap: "Mapa de probabilidad (S1–S7)",
        priority: "Cajas prioritarias P1–P4",
        witnesses: "Testigos (con alerta SAR)",
      },
      scenarios: {
        S1: { short: "S1 · Base conjunta", desc: "Mezcla (20% Albrook + 55% 2 mot. + 25% 3 mot.) + deriva 1965 + VHF" },
        S2: { short: "S2 · Solo 2 motores", desc: "Hipótesis bimotor (Protti + B.S.55) + deriva chalecos 1965" },
        S3: { short: "S3 · Solo 3 motores", desc: "Hipótesis trimotor (#3 en bandera) + deriva chalecos 1965" },
        S4: { short: "S4 · Albrook temp.", desc: "Pérdida rápida cerca de M-5 / corte radar (sin VHF 13:05Z)" },
        S5: { short: "S5 · Boya 10 m", desc: "Control sin empuje de viento superficial (pollera 10 m)" },
        S6: { short: "S6 · Solo aerodinámica", desc: "Sin condicionamiento de deriva (mar + tierra)" },
        S7: { short: "S7 · Solo tierra (0% mar)", desc: "Sensibilidad terrestre asumiendo 0% de peso en restos del mar" },
      },
      limits: [
        "<strong>No es una detección física:</strong> confirmar la ubicación final requiere inspección submarina con AUV o sonar remolcado profundo (400–2.000 m) sobre P1 y P2.",
        "<strong>Tensión horaria en MIKE 5 (12:27Z vs. 12:36Z):</strong> Torre David (03/0755/rc) reporta paso a las 12:27Z, mientras 031430 MBLBZR y OC65-58A citan 12:36Z pasando M-5; el modelo pondera ambos casos (65%/35%).",
        "<strong>Tensión cinemática en la última llamada (13:05Z):</strong> desde Bocas del Toro hasta Puerto Limón hay 58,7 MN; un ETA 13:20Z (15 min) exigiría 234,8 kt imposibles, sugiriendo error de estima IFR, posición más al NO (cerca de A1) o imprecisión de reloj al redactar la declaración 10 meses después.",
        "<strong>Ausencia de corrientes medidas en noviembre de 1965:</strong> ERA5 y NCEP proveen vientos reales de 1965, pero no hay altimetría ni boyas de 1965; las corrientes derivan de 38 boyas NOAA 1998–2020 (3.877 obs.) + turbulencia de mesoescala, y la muestra confirmada sin pollera en la caja costera es reducida (n = 27, 24 de la boya 145555).",
        "<strong>Restos no explicados en el Reporte JT:</strong> persisten entradas secundarias sin bitácora naval original (como reportes de restos humanos del 7–8/11) y GMRT (~245 m) solo perfila el relieve submarino, nunca objetos individuales.",
      ],
    },
    en: {
      page_title: "TC-48 Aircraft (1965) · Interactive Forensic Atlas",
      nav_map: "Map",
      nav_timeline: "Timeline",
      nav_aero: "Descent",
      nav_sonar: "200 m Trap",
      nav_boxes: "Corridors",
      nav_limits: "Limits",
      hero_eyebrow: "ARGENTINE AIR FORCE · DOUGLAS C-54G SKYMASTER · NOVEMBER 3, 1965",
      hero_title: "Why 60 years of searches missed TC-48 — and where the data point now",
      hero_lead:
        "On November 3, 1965, TC-48 vanished between Howard AFB (Panama) and San Salvador with <strong>68 people aboard</strong> (54 cadets, 5 officers, 9 crew). This interactive monograph combines primary 1965–1966 archives with 11 SHA-256-verified public geophysical datasets: hourly 1965 ERA5/NCEP storm weather, IGRF-14 declination, 38 real NOAA AOML drifters, and ~245 m GMRT bathymetry.",
      honesty_tag: "CANDID SCOPE",
      honesty_body:
        "This study is <strong>not a wreckage detection</strong> and does not dismiss terrestrial searches. It provides an open, auditable map showing which deep-water corridors were never scanned, built directly upon the logs and expedition maps made public by the families and Fundación TC-48.",
      kpi_m5_label: "Historical MIKE 5 error",
      kpi_missed_label: "Maritime probability unscanned",
      kpi_deep_label: "Posterior mass deeper than 200 m",
      kpi_deep_sub: "Along the continental slope beneath real MIKE ROUTE",
      kpi_top3_label: "Captured by 3 disjoint boxes",
      kpi_top3_sub: "Unscanned priority corridors P1–P3",
      map_kicker: "01 · INTERACTIVE ATLAS",
      map_title: "Explore the Caribbean–Talamanca corridor layer by layer",
      btn_kml: "Download P1–P3 (.kml)",
      btn_geojson: "Download (.geojson)",
      preset_1: "MIKE 5 Error",
      preset_2: "200 m Depth Trap",
      preset_3: "2017 Buoys vs. 1965",
      preset_4: "P1–P3 Corridors",
      preset_5: "Jungle Sensitivity (S7)",
      scenario_label: "Active hypothesis (heatmap):",
      play_label: "Play",
      pause_label: "Pause",
      jump_125: "Jump to 125 h (5.2 d · Dodge County)",
      tick_0: "0 h (Oct 31)",
      tick_125: "125 h (5.2 d · 1965 recoveries)",
      tick_179: "179 h (#400 → 80.55°W)",
      tick_235: "235 h",
      tz_utc: "Zulu (UTC)",
      tz_pan: "Panama (UTC−5)",
      tz_cr: "Costa Rica (UTC−6)",
      layers_title: "Layers & basemap",
      base_dark: "Dark",
      base_ocean: "Ocean",
      base_sat: "Satellite",
      hud_hint: "Move cursor or tap map to inspect depth (~2.2 km grid) & airway offset",
      leg_mike_real: "Real MIKE ROUTE (1965 FLIP)",
      leg_mike_myth: "Erroneous 1968 M-5 route",
      leg_iso200: "200 m isobath (GMRT)",
      leg_exp: "2015–2018 sonar (Exp. 1–4)",
      leg_pbox: "Priority boxes P1–P3",
      leg_debris: "Nov 7–8, 1965 debris",
      tl_kicker: "02 · UNIFIED TIMELINE",
      tl_title: "76 minutes in Zulu: resolving the 1-hour timezone shift",
      tl_sub:
        "Switch time zones to view the exact same primary records in UTC (Zulu), Panama (EST, UTC−5), or Costa Rica (CST, UTC−6). The apparent 1-hour gap with Capt. Álvaro Protti's affidavit (LACSA 616) disappears once both zones align.",
      aero_kicker: "03 · C-54G AERODYNAMICS & TERRAIN",
      aero_title: "Two-engine forced descent against the Talamanca wall",
      aero_sub:
        "Primary radio logs report an engine fire (#3 on 5619 kHz; #4/right side in Protti's statement). Order OC65-58A (p. 3) records uncomplied fireproofing Service Bulletins (B.S. 33, 47, 55, 60, 66–68), making secondary loss of a second engine a plausible technical hypothesis — not proven fact. Both branches are modeled: with 2 engines out (~155–220 fpm) the C-54G cannot clear Talamanca; with 3 healthy engines, inland Talamanca remains reachable.",
      profile_chart_title: "Altitude profile vs. ETOPO 2022 relief (M-5 → Sixaola → Fila Matama → El Coco)",
      profile_hint: "Hover or tap the profile to inspect each nautical mile",
      mc_chart_title: "C-54G Monte Carlo (12,000 flights · real Nov 3, 1965 winds)",
      mc_note: "Both total ≥400 m terrain (including coastal foothills) and interior Talamanca (≤83.10°W, ≥400 m) are reported separately.",
      sonar_kicker: "04 · GMRT BATHYMETRY & 1965 DRIFT",
      sonar_title: "The 200-meter trap and why shallow shelf debris beaches",
      sonar_sub:
        "Towed side-scan sonar available in 2015–2018 (EdgeTech ~200 m ceiling) kept 97% of scanning on the shallow shelf (33 m median). Under real Nov 1965 NNW winds, 72%–86% of surface debris released from that shelf strands onshore before reaching the USS Dodge County belt.",
      hist_title: "Bathymetric depth distribution of maritime posterior (0–2,800 m)",
      hist_hint: "Hover or tap any bar to inspect depth band share",
      drift_val_title: "Forward validation (Nov 3–8, 1965) by candidate zone",
      reg_vest: "1965 Life Vests",
      reg_drog: "10 m Drogued",
      drift_note: "Stranding fraction and floating-only positions are strictly separated (no bimodal medians).",
      exp_table_title: "Bathymetric audit of all 4 sonar expeditions (Fundación TC-48, 2015–2018)",
      th_campaign: "Expedition",
      th_area: "Pub. / georef. area",
      th_depth: "Median depth (GMRT)",
      th_lt200: "% <200 m",
      th_xt: "Offset vs. MIKE ROUTE",
      th_cap: "Posterior captured",
      prio_kicker: "05 · PRIORITY TARGETS & ROBUSTNESS",
      prio_title: "Disjoint unscanned corridors & Sea vs. Jungle sensitivity",
      prio_sub:
        "Click any corridor card to fly to it on the map. Across all five rival maritime scenarios (S1–S5), 88.1%–99.9% of posterior probability lies outside the 2015–2018 sonar polygons.",
      sens_title: "Robustness across rival hypotheses (S1–S6)",
      land_title: "What about the Talamanca land hypothesis (S7)?",
      land_p1:
        "This analysis <strong>does not invalidate terrestrial searches</strong> in Talamanca, where dense rainforest canopy makes wreckage detection extremely difficult. Reachability depends directly on engine state and sea-recovery weighting:",
      btn_view_s7: "View S7 scenario & witness map ↑",
      lim_kicker: "06 · METHODOLOGICAL TRANSPARENCY",
      lim_title: "Open archival conflicts & known limitations",
      cred_kicker: "ACKNOWLEDGMENT & REPRODUCIBILITY",
      cred_title: "Built on 60 years of search effort and open data",
      cred_p1:
        "This study would not exist without the dedication of the families of the 68 people aboard TC-48 and <strong>Fundación TC-48</strong> in publishing naval deck logs, affidavits, and expedition maps, alongside the terrestrial search teams in Costa Rica and Panama.",
      cred_p2:
        "Every table, figure, and this interactive bundle regenerate with one command from 11 public datasets (Open-Meteo ERA5, NOAA PSL NCEP/NCAR, NOAA AOML GDP, ETOPO 2022, GMRT, NOAA NCEI Multibeam, Natural Earth), verified by canonical SHA-256 with zero API keys.",
      link_repo: "GitHub Repository ↗",
      link_meth: "Full Methodology ↗",
      link_sha: "SHA-256 Manifest ↗",
      colophon:
        "In memory of the 68 people aboard Argentine Air Force Douglas C-54G TC-48 (November 3, 1965) · MIT License · Verified public data.",
      layers: {
        mike_real: "Real MIKE ROUTE (1965 FLIP)",
        mike_myth: "1968 Myth M-5 route",
        isobaths: "GMRT isobaths (200 m & 1,000 m)",
        expeditions: "2015–2018 sonar polygons",
        recoveries: "Nov 7–8 debris & recoveries",
        plumes: "1965 reverse-drift plumes",
        drifters: "3 NOAA buoys (Oct 31, 2017)",
        heatmap: "Bayesian probability (S1–S7)",
        priority: "Priority boxes P1–P4",
        witnesses: "Witness clusters (SAR timing)",
      },
      scenarios: {
        S1: { short: "S1 · Joint Baseline", desc: "Mixture (20% Early + 55% 2-Eng + 25% 3-Eng) + 1965 drift + VHF" },
        S2: { short: "S2 · 2-Engine Only", desc: "Two-engine hypothesis (Protti + B.S.55) + 1965 life-vest drift" },
        S3: { short: "S3 · 3-Engine Only", desc: "Three-engine hypothesis (#3 feathered) + 1965 life-vest drift" },
        S4: { short: "S4 · Early Albrook", desc: "Rapid loss near M-5 / radar cutoff (no 13:05Z VHF)" },
        S5: { short: "S5 · 10 m Drogued", desc: "Zero-windage drogued drift control + baseline flight" },
        S6: { short: "S6 · Aero Only", desc: "Unconditioned aerodynamics (sea + land, no drift prior)" },
        S7: { short: "S7 · Land Only (0% sea)", desc: "Terrestrial sensitivity assuming 0% weight on sea recoveries" },
      },
      limits: [
        "<strong>Not a physical detection:</strong> confirming TC-48's final site requires deep-water AUV or deep-tow sonar inspection (400–2,000 m) across P1 and P2.",
        "<strong>MIKE 5 timestamp tension (12:27Z vs. 12:36Z):</strong> David Tower (03/0755/rc) logs M-5 passage at 12:27Z, while 031430 MBLBZR and OC65-58A cite 12:36Z passing M-5; the baseline blends both (65%/35%).",
        "<strong>13:05Z kinematic tension:</strong> Bocas del Toro to Puerto Limón is 58.7 NM; an ETA of 13:20Z (15 min) would require an impossible 234.8 kt, indicating IFR dead-reckoning error, an actual position further NW (near A1), or clock recall imprecision 10 months later.",
        "<strong>No measured ocean currents from Nov 1965:</strong> ERA5 and NCEP supply real 1965 winds, but no satellite altimetry or drifters existed in 1965; currents come from 38 NOAA drifters (1998–2020, 3,877 obs.) plus mesoscale turbulence, and confirmed undrogued fixes in the coastal box are small (n = 27, 24 from buoy 145555).",
        "<strong>Unresolved secondary JT Report entries:</strong> certain Nov 7–8 entries lack primary naval deck logs, and GMRT (~245 m) profiles regional seafloor topography only, not aircraft wreckage.",
      ],
    },
  };

  const TIMELINE_ES = {
    "1965-11-03T11:08:00Z": "Salida oficial del sol en Howard AFB (crepúsculo civil 10:46Z); confirma despegue diurno a las 11:49Z.",
    "1965-11-03T11:43:00Z": "El avión gemelo C-54 T-43 despega de Howard AFB (FL 8.500 ft; TAS 180 kt; combustible 07:30; ETA M-5 12:17Z).",
    "1965-11-03T11:49:00Z": "El TC-48 despega de Howard AFB (68 personas a bordo; 6.500 ft; TAS 180 kt; ETE 04:00; combustible 07:30).",
    "1965-11-03T11:59:00Z": "Fin de ascenso aproximado (6.500 ft; viraje a la derecha 270° hacia MIKE ROUTE); cambio prematuro de frecuencia.",
    "1965-11-03T12:15:00Z": "TC-48 reporta 6.500 ft estimando MIKE 5 a las 12:32Z; Panamá FAA indica pasar a 5619 kHz HF.",
    "1965-11-03T12:27:00Z": "Reporte de rutina sobre MIKE 5 (09°16'N 81°00'W) a 6.500 ft; ETA normal al través de Limón 13:04Z.",
    "1965-11-03T12:30:00Z": "El Curtiss C-46 LACSA 616 (Cap. Álvaro Protti y F/O Orlando Coto) despega de El Coco rumbo a Miami.",
    "1965-11-03T12:36:00Z": "MAYDAY en 5619 kHz: incendio en motor interno #3; pasando/cerca de MIKE 5; descendiendo para aterrizaje inmediato; radar Semaphore Hill pierde contacto a ~110 MN de TBG.",
    "1965-11-03T12:45:00Z": "Contacto VHF con Protti: al través de Escudo de Veraguas (~75 MN de Limón según 03/1105/rc); incendio de motor; intenta El Coco → Protti sugiere Puerto Limón.",
    "1965-11-03T12:47:00Z": "Confirma desvío a Puerto Limón; solicita frecuencia del radiofaro NDB (radio fallando); ETA Limón 13:10Z (23 min).",
    "1965-11-03T12:50:00Z": "La oficina de LACSA en Limón alerta al jefe de Bomberos para aterrizaje de emergencia a las 13:10Z; salen dotaciones a pista.",
    "1965-11-03T13:05:00Z": "Última transmisión VHF a ciegas: al través de Bocas del Toro volando bajo y por instrumentos; reestima Limón 13:20Z (15 min); Protti señala límite de alcance VHF ≤100 millas.",
    "1965-11-03T13:20:00Z": "Vence la hora estimada revisada en Puerto Limón; la aeronave nunca arriba.",
    "1965-11-03T14:30:00Z": "Se emite télex DETRESFA; despegan aviones SAR USAF de Albrook (C-130 / SC-54D / C-46) hacia ~15:30Z.",
    "1965-11-03T15:19:00Z": "El avión gemelo T-43 aterriza sin novedad en Ilopango, San Salvador (3 h 36 min; velocidad media ~178 kt).",
  };

  const PRIO_ES = {
    P1: { name: "Talud y cuenca MIKE ROUTE (frente a Sixaola–Bocas / A1)", asset: "Sonar remolcado profundo / AUV 2.000 m (HUGIN / REMUS 6000)" },
    P2: { name: "Brecha costera y talud (Limón–Cahuita–Pto. Viejo–Manzanillo)", asset: "AUV profundidad media (200–1.400 m) + SSS somero (<200 m)" },
    P3: { name: "Eje MIKE ROUTE medio (Bocas–Escudo / A0)", asset: "Sonar remolcado profundo / AUV 2.500 m" },
    P4: { name: "Cuenca MIKE 5 real y corte radar (110 MN TBG)", asset: "Sonar remolcado profundo / AUV 2.500 m" },
  };

  const SAR_CONF_LABELS = {
    es: { very_high: "muy alto (coincide 10–11 a.m. SAR)", high: "alto", low: "bajo", no: "no", unknown: "sin hora" },
    en: { very_high: "very high (10–11 a.m. SAR overlap)", high: "high", low: "low", no: "none", unknown: "undated" },
  };

  const RECOVERY_ES = {
    A1: { unit: "Aeronave AF-50967", items: "Restos flotantes blanco brillante (42,64 MN ESE Limón; +1,46 MN de MIKE ROUTE)", source: "Reporte JT (OBJETOS AVISTADOS)" },
    A0: { unit: "Aeronave 782-173", items: "Restos flotantes entre Escudo y Bocas (−2,07 MN de MIKE ROUTE)", source: "Reporte JT (OBJETOS AVISTADOS)" },
    B1: { unit: "Unidad 542", items: "Restos y balsa salvavidas amarilla (22,4 MN al S de M-5)", source: "Log Albrook / Reporte JT" },
    B2: { unit: "Unidad 542", items: "9 chalecos salvavidas a 3 mi de Río Veraguas", source: "Reporte JT" },
    B0: { unit: "U-10 / 542", items: "15 chalecos salvavidas y 1 balsa", source: "Reporte JT" },
    N1: { unit: "Bote María Rosa", items: "1 chaleco recuperado (otros 5 entregados a Crash Boat 903 con sello PNM y mordeduras de tiburón)", source: "Reporte JT / GSAF #1394" },
    B2_BODY: { unit: "Aeronave 173", items: "1 cuerpo con chaleco a 3 mi de Río Veraguas (no recuperado)", source: "Reporte JT / GSAF #1394" },
    N2: { unit: "HU-16 Albatross (U-16)", items: "1 tubo de oxígeno en playa; 1 gorra; 1 chaleco cerca de Río Coclé del Norte", source: "Reporte JT" },
    N3: { unit: "USAF Crash Boat 923", items: "2 chalecos salvavidas recuperados", source: "Reporte JT" },
    DC_VEST: { unit: "USS Dodge County (LST-722)", items: "Chaleco amarillo Vinaia/Vinaix sellado Prefectura Nacional Marítima 18 Sept 1964 N.º 19079", source: "Bitácora USS Dodge County p. 11" },
    N4: { unit: "Unidad N4", items: "1 fragmento de revestimiento interior de fuselaje y caja semiquemada rotulada «explosivos»", source: "Reporte JT" },
    N5: { unit: "Unidad 0276 / área Dodge County", items: "1 chaleco salvavidas con manchas de sangre", source: "Reporte JT" },
    DC_SHIRT: { unit: "USS Dodge County (LST-722)", items: "1 camisa militar azul industria argentina (siguiendo línea de deriva con lancha USAF)", source: "Bitácora USS Dodge County p. 12" },
    DC_PEREYRA: { unit: "USS Dodge County (LST-722)", items: "Blusa azul FAA; Pasaporte Oficial N.º 13176 y certificado de vacuna del cadete Julio Mario Pereyra", source: "Bitácora USS Dodge County p. 12" },
    C1: { unit: "U-10 (96) / 766", items: "3 chalecos y restos blancos derivando SO→NE a 1–5 mi de Fort Sherman / Río Chagres", source: "Reporte JT (OBJETOS AVISTADOS)" },
  };

  const WITNESS_ES = {
    W02: {
      witness: "Elena Garay Sánchez (jóvenes en cayuco de Tierra Oscura)",
      location: "Loma Partida / Buena Esperanza (Bocas del Toro)",
      notes: "Anclado a la mañana del Día de la Independencia de Panamá; explosión y bola de fuego hacia el mar.",
    },
    W03: {
      witness: "Sr. Castañeda",
      location: "Desembocadura del Río Sixaola (frontera CR–Panamá)",
      notes: "Reportado el 4/11; la Exp. 2 (3.500 ha) barrió la costa de CR frente a Sixaola con resultado negativo.",
    },
    W04: {
      witness: "Testigo anónimo de Playa Negra",
      location: "Playa Negra (Cahuita)",
      notes: "Caminó 42 km hasta Limón; Exp. 1 (6.500 ha) negativa; la Fundación TC-48 advierte posible confusión con C-130 SAR.",
    },
    W05: {
      witness: "Telma Rodríguez Swaby",
      location: "Sixaola (frontera CR)",
      notes: "Declaración formal de 1965; 3,4 h después del incendio (12:36Z) → coincide con el despliegue SAR USAF SC-54D/C-130 (15:30Z).",
    },
    W06: {
      witness: "Juan Medrano Gómez",
      location: "Penshurst (Limón)",
      notes: "Declaración formal de 1965; 3,4 h después del incendio → coincide con vuelos SAR USAF SC-54D/C-130 a baja altura.",
    },
    W07: {
      witness: "Amado y Gladys Alvarado (+27 trabajadores)",
      location: "Finca Bonifacio Penshurst → Pandora",
      notes: "Cola gris plomo azulada virando al SO hacia Pandora; 3,4–4,4 h post-emergencia (solapamiento con SC-54D/C-130).",
    },
    W08: {
      witness: "Rosalio Valladares Flores",
      location: "Valle La Estrella (Vesta/Pandora/Fortuna)",
      notes: "Crónica secundaria sin hora primaria ni acimut registrado en acta.",
    },
    W09: {
      witness: "Pobladores de Almirante e Isla Colón (control negativo)",
      location: "Almirante / Isla Colón (Bocas del Toro)",
      notes: "Relevamiento de La Estrella de Panamá sin memoria colectiva de avión bajo incendiándose sobre las localidades principales.",
    },
    W10: {
      witness: "Gerardo Zamora (Teletica 2008) y relatos de Coroma 1967",
      location: "Coroma / Alto Telire / Fila Matama (Talamanca)",
      notes: "+34 expediciones terrestres (incl. Operación Esperanza I–VII y verificaciones 2021–22) hallaron cero restos.",
    },
  };

  const WITNESS_TIME_LABELS = {
    es: {
      early_morning_Nov3: "Madrugada 3/11",
      morning_compatible: "Mañana compatible",
      morning_Nov3: "Mañana 3/11",
      undated: "Sin fecha precisa",
      Nov3_1965: "3/11/1965",
      "1967_and_2008": "1967 y 2008",
    },
    en: {
      early_morning_Nov3: "Early morning Nov 3",
      morning_compatible: "Morning (compatible)",
      morning_Nov3: "Morning Nov 3",
      undated: "Undated",
      Nov3_1965: "Nov 3, 1965",
      "1967_and_2008": "1967 and 2008",
    },
  };

  const TIMELINE_STATION_ES = {
    "TC-48 -> Panama FAA": "TC-48 → Panamá FAA",
    "TC-48 -> David Tower": "TC-48 → Torre David",
    "TC-48 -> Tegucigalpa 5619 kHz": "TC-48 → Tegucigalpa 5619 kHz",
    "TC-48 -> LACSA 616": "TC-48 → LACSA 616",
    "Puerto Limon Fire Chief": "Jefe de Bomberos de Puerto Limón",
    "Puerto Limon": "Puerto Limón",
  };

  const TIMELINE_SOURCE_ES = {
    "NOAA solar calculation": "Cálculo solar NOAA",
    "Balboa telex 031153 MBLBYS": "Télex Balboa 031153 MBLBYS",
    "OC65-58A / Ancon FAA log": "OC65-58A / Log Ancón FAA",
    "Protti signed affidavit (Aug 31 1966)": "Declaración jurada Protti (31/8/1966)",
    "Protti affidavit + Albrook 03/1105/rc": "Declaración Protti + Albrook 03/1105/rc",
    "Limon Fire Chief affidavit (Sep 6 1966)": "Acta Bomberos Limón (6/9/1966)",
    "Protti affidavit / OP66-36A": "Declaración Protti / OP66-36A",
    "OP66-36A / Limon Fire Chief": "OP66-36A / Bomberos Limón",
  };

  const state = {
    lang: "es",
    data: null,
    map: null,
    mapOffline: false,
    basemap: "dark",
    basemaps: {},
    layers: {},
    layerVisible: {
      mike_real: true,
      mike_myth: false,
      isobaths: true,
      expeditions: true,
      recoveries: true,
      plumes: false,
      drifters: false,
      heatmap: true,
      priority: true,
      witnesses: false,
    },
    activePreset: "priority",
    activeScenario: "S1",
    activeTz: "utc",
    activeRegime: "MaeWest_1965",
    drifterHour: 125,
    drifterTimer: null,
    drifterMarkers: {},
    drifterTrails: {},
    pboxTagMarkers: [],
    lastInspectLatLng: null,
    inspector: null,
  };

  function nmUnit() {
    return state.lang === "es" ? "MN" : "NM";
  }

  function fmtNum(v, dec = 1) {
    if (v === null || v === undefined || Number.isNaN(Number(v))) return "—";
    return Number(v).toLocaleString(state.lang === "es" ? "es-AR" : "en-US", {
      minimumFractionDigits: dec,
      maximumFractionDigits: dec,
    });
  }

  function fmtCoord(lat, lon) {
    const laD = Math.floor(Math.abs(lat));
    const laM = (Math.abs(lat) - laD) * 60;
    const loD = Math.floor(Math.abs(lon));
    const loM = (Math.abs(lon) - loD) * 60;
    return `${String(laD).padStart(2, "0")}°${fmtNum(laM, 1)}'${lat >= 0 ? "N" : "S"} · ${String(loD).padStart(2, "0")}°${fmtNum(loM, 1)}'${lon < 0 ? "W" : "E"}`;
  }

  function decodeBase64Bytes(b64) {
    const bin = atob(b64);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    return bytes;
  }

  function buildInspector(ig) {
    const zBytes = decodeBase64Bytes(ig.z_m_i16_b64);
    const zView = new DataView(zBytes.buffer, zBytes.byteOffset, zBytes.byteLength);
    const zArr = new Int16Array(ig.nrows * ig.ncols);
    for (let i = 0; i < zArr.length; i++) zArr[i] = zView.getInt16(i * 2, true);
    const s1Arr = decodeBase64Bytes(ig.s1_u8_b64);
    const scanArr = decodeBase64Bytes(ig.scan_u8_b64);
    const seaArr = ig.sea_u8_b64 ? decodeBase64Bytes(ig.sea_u8_b64) : null;
    return { ...ig, zArr, s1Arr, scanArr, seaArr };
  }

  function crossTrackMikeRouteNM(lat, lon) {
    const [la1, lo1] = state.data.waypoints.M5_REAL;
    const [la2, lo2] = state.data.waypoints.LIMON;
    const R = 3440.065;
    const toRad = Math.PI / 180;
    const p1 = la1 * toRad, l1 = lo1 * toRad;
    const p2 = la2 * toRad, l2 = lo2 * toRad;
    const p3 = lat * toRad, l3 = lon * toRad;
    const bearing = (a1, b1, a2, b2) => {
      const y = Math.sin(b2 - b1) * Math.cos(a2);
      const x = Math.cos(a1) * Math.sin(a2) - Math.sin(a1) * Math.cos(a2) * Math.cos(b2 - b1);
      return Math.atan2(y, x);
    };
    const d13 = 2 * Math.asin(Math.sqrt(Math.sin((p3 - p1) / 2) ** 2 + Math.cos(p1) * Math.cos(p3) * Math.sin((l3 - l1) / 2) ** 2));
    const th13 = bearing(p1, l1, p3, l3);
    const th12 = bearing(p1, l1, p2, l2);
    return Math.asin(Math.sin(d13) * Math.sin(th13 - th12)) * R;
  }

  function findPriorityBox(lat, lon) {
    // Half-open [lat_min, lat_max) x [lon_min, lon_max) matching analysis/synthesis.py disjoint box indexing
    for (const b of state.data.priority_boxes) {
      if (lat >= b.lat_min && lat < b.lat_max && lon >= b.lon_min && lon < b.lon_max) {
        return b.box_id.split("_")[0];
      }
    }
    return null;
  }

  function updateInspectorAt(lat, lon) {
    state.lastInspectLatLng = [lat, lon];
    const hudGrid = document.getElementById("hud-grid");
    const hudTitle = document.querySelector("#inspector-hud .hud-title");
    const ig = state.inspector;
    const xt = crossTrackMikeRouteNM(lat, lon);
    const xtDir = xt >= 0 ? "NE" : (state.lang === "es" ? "SO" : "SW");
    const xtSign = xt >= 0 ? "+" : "";

    let depthText = "—";
    let scanHtml = "";
    let probHtml = "";
    if (lat >= ig.lat_min && lat <= ig.lat_max && lon >= ig.lon_min && lon <= ig.lon_max) {
      const yi = Math.min(ig.nrows - 1, Math.max(0, Math.round((lat - ig.lat_min) / ig.dlat)));
      const xi = Math.min(ig.ncols - 1, Math.max(0, Math.round((lon - ig.lon_min) / ig.dlon)));
      const idx = yi * ig.ncols + xi;
      const z = ig.zArr[idx];
      const sc = ig.scanArr[idx];
      const s1 = ig.s1Arr[idx];
      const isCaribSea = ig.seaArr ? ig.seaArr[idx] === 1 : z < 0;

      if (z < 0) {
        depthText = `${state.lang === "es" ? "Prof." : "Depth"} <strong>${fmtNum(-z, 0)} m</strong>`;
      } else {
        depthText = `${state.lang === "es" ? "Elev." : "Elev."} <strong>+${fmtNum(z, 0)} m</strong>`;
      }

      if (z < 0 && !isCaribSea) {
        scanHtml = `<span class="hud-badge">${state.lang === "es" ? "Océano Pacífico (fuera de cuenca)" : "Pacific Ocean (outside basin)"}</span>`;
      } else if (isCaribSea) {
        let scLabel;
        if (sc >= 95) {
          scLabel = `<span class="hud-badge scanned">${state.lang === "es" ? "Con sonar 2015–18" : "2015–18 sonar"}</span>`;
        } else if (sc > 0) {
          scLabel = `<span class="hud-badge scanned">${state.lang === "es" ? `Sonar parcial (${sc}%)` : `Partial sonar (${sc}%)`}</span>`;
        } else {
          scLabel = `<span class="hud-badge unscanned">${state.lang === "es" ? "Sin sonar" : "Unscanned"}</span>`;
        }
        const pbox = findPriorityBox(lat, lon);
        const pbLabel = pbox ? ` · <strong>${pbox}</strong>` : "";
        scanHtml = `${scLabel}${pbLabel}`;
        if (s1 > 5) {
          probHtml = `<span>${state.lang === "es" ? "Densidad S1:" : "S1 density:"} <strong>${Math.round((s1 / 255) * 100)}%</strong></span>`;
        }
      }
    }

    hudTitle.textContent = fmtCoord(lat, lon);
    hudGrid.innerHTML = `
      <span>${depthText}</span>
      <span>MIKE ROUTE: <strong>${xtSign}${fmtNum(xt, 1)} ${nmUnit()}</strong> (${xtDir})</span>
      ${scanHtml}
      ${probHtml}
    `;
  }

  function getPresetCaption(preset) {
    const d = state.data;
    const m = d.meta;
    const realM5 = d.mike5_comparison[0];
    const s7 = d.sensitivity.find((s) => s.key === "S7");
    const u = nmUnit();
    if (state.lang === "es") {
      return {
        mike5: `Las cartas originales USAF/USN FLIP 1962–1965 sitúan MIKE 5 en 09°16'N, 81°00'W — ${fmtNum(m.mike5_offset_nm, 2)} ${u} (${fmtNum(m.mike5_offset_km, 1)} km) al SE del punto erróneo de 1968. Los restos aéreos A1 (+${fmtNum(realM5.debris_A1_crosstrack_nm, 2)} ${u}) y A0 (${fmtNum(realM5.debris_A0_crosstrack_nm, 2)} ${u}) del 7/11 caen junto a ese eje real.`,
        trap200: `Los 4 polígonos de sonar lateral 2015–2018 (georreferenciados con RMS 113 m) quedaron en un ${fmtNum(m.exp_pct_lt200m, 1)}% dentro de la isobata dorada de 200 m (mediana ${fmtNum(m.exp_median_depth_m, 1)} m), techo del equipo EdgeTech disponible.`,
        drifters: `Reproducí hora a hora los 3 derivadores reales con pollera de 10 m lanzados el 31/10/2017 (NOAA AOML): a las 125 h (cuando el USS Dodge County recuperó el chaleco y pasaporte de Pereyra en 1965), los tres seguían al oeste o atrapados en el Golfo de los Mosquitos.`,
        priority: `Tres corredores mutuamente disjuntos sin sonar previo (P1–P3) concentran el ${fmtNum(m.top3_priority_pct, 1)}% del posterior marítimo. Probá cambiar de hipótesis (S1–S6) arriba para comprobar que el núcleo profundo >200 m (${fmtNum(m.deep_gt200m_pct, 1)}%) se mantiene robusto.`,
        land: `Sensibilidad S7 (asumiendo 0% de peso en los hallazgos del mar): la probabilidad terrestre se concentra entre Sixaola, Valle La Estrella y Fila de Matama (elevación media ${fmtNum(s7.mean_depth_or_elev_m, 0)} m). Tocá cada testigo para ver su horario respecto del lanzamiento SAR USAF (10–11 a.m.).`,
      }[preset];
    }
    return {
      mike5: `Original 1962–1965 USAF/USN FLIP charts place MIKE 5 at 09°16'N, 81°00'W — ${fmtNum(m.mike5_offset_nm, 2)} ${u} (${fmtNum(m.mike5_offset_km, 1)} km) SE of the 1968 erroneous fix. Nov 7 airborne sightings A1 (+${fmtNum(realM5.debris_A1_crosstrack_nm, 2)} ${u}) and A0 (${fmtNum(realM5.debris_A0_crosstrack_nm, 2)} ${u}) align directly with that real airway.`,
      trap200: `The four 2015–2018 side-scan sonar polygons (113 m RMS georeferencing) stayed ${fmtNum(m.exp_pct_lt200m, 1)}% inside the golden 200 m isobath (${fmtNum(m.exp_median_depth_m, 1)} m median), bounded by the available EdgeTech depth ceiling.`,
      drifters: `Scrub hour-by-hour through the 3 real 10 m-drogued NOAA buoys launched Oct 31, 2017: at 125 h (when USS Dodge County recovered Pereyra's passport and life vest in 1965), all three remained west or trapped in Golfo de los Mosquitos.`,
      priority: `Three mutually disjoint unscanned boxes (P1–P3) hold ${fmtNum(m.top3_priority_pct, 1)}% of maritime posterior mass. Toggle hypotheses S1–S6 above to see that the deep >200 m core (${fmtNum(m.deep_gt200m_pct, 1)}%) remains robust across every model assumption.`,
      land: `S7 land-only sensitivity (assuming 0% weight on sea recoveries): probability clusters across Sixaola, Valle La Estrella, and Fila de Matama (${fmtNum(s7.mean_depth_or_elev_m, 0)} m mean elevation). Click any witness to see timing relative to the 10–11 a.m. USAF SAR sorties.`,
    }[preset];
  }

  // ---- MAP CONSTRUCTION (graceful fallback if Leaflet CDN is unavailable) ----
  function renderMapOfflineFallback() {
    const mapEl = document.getElementById("leaflet-map");
    if (!mapEl) return;
    mapEl.innerHTML = `
      <div style="padding:36px 24px;color:#f4f5ec;font-family:var(--sans);max-width:560px;margin:0 auto;text-align:center;">
        <p style="font-family:var(--mono);color:#f2dc69;font-size:0.8rem;margin-bottom:8px;">
          ${state.lang === "es" ? "LIBRERÍA DE MAPA NO DISPONIBLE" : "MAP LIBRARY UNAVAILABLE"}
        </p>
        <p style="margin:0;font-size:0.92rem;color:#cfe0e8;">
          ${state.lang === "es"
            ? "No se pudo cargar Leaflet desde CDN (modo sin conexión o red restringida). Todos los indicadores, cronología, gráficos SVG, tablas y descargas KML/GeoJSON siguen funcionando normalmente debajo."
            : "Leaflet map library could not be loaded from CDN (offline or restricted network). All KPIs, timeline, SVG charts, tables, and KML/GeoJSON downloads below remain fully functional."}
        </p>
      </div>
    `;
  }

  function initMap() {
    if (typeof window.L === "undefined") {
      state.mapOffline = true;
      renderMapOfflineFallback();
      document.getElementById("map-panel").classList.add("hidden");
      document.getElementById("inspector-hud").classList.add("hidden");
      return false;
    }

    const map = L.map("leaflet-map", {
      center: [9.58, -81.85],
      zoom: 8,
      minZoom: 6,
      maxZoom: 14,
      zoomControl: true,
      preferCanvas: true,
    });
    state.map = map;

    const fallbackGroup = L.layerGroup().addTo(map);
    for (const ring of state.data.coastline_fallback) {
      L.polygon(ring, {
        color: "#436b82",
        weight: 1,
        fillColor: "#142f40",
        fillOpacity: 0.7,
        interactive: false,
      }).addTo(fallbackGroup);
    }

    state.basemaps = {
      dark: L.layerGroup([
        L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}", {
          maxZoom: 16,
          attribution: "Tiles &copy; Esri — Dark Gray Canvas",
        }),
        L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}", {
          maxZoom: 16,
          opacity: 0.85,
        }),
      ]),
      ocean: L.layerGroup([
        L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Ocean/World_Ocean_Base/MapServer/tile/{z}/{y}/{x}", {
          maxNativeZoom: 13,
          maxZoom: 14,
          attribution: "Tiles &copy; Esri — GEBCO / NOAA Ocean Basemap",
        }),
        L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Ocean/World_Ocean_Reference/MapServer/tile/{z}/{y}/{x}", {
          maxNativeZoom: 13,
          maxZoom: 14,
          opacity: 0.85,
        }),
      ]),
      satellite: L.layerGroup([
        L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", {
          maxZoom: 17,
          attribution: "Tiles &copy; Esri — World Imagery",
        }),
        L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}", {
          maxZoom: 16,
          opacity: 0.75,
        }),
      ]),
    };
    state.basemaps.dark.addTo(map);

    buildMapLayers();

    map.on("mousemove", (e) => updateInspectorAt(e.latlng.lat, e.latlng.lng));
    map.on("click", (e) => updateInspectorAt(e.latlng.lat, e.latlng.lng));
    return true;
  }

  function diamondIcon(color, size = 11) {
    return L.divIcon({
      className: "tc-diamond",
      html: `<div style="width:${size}px;height:${size}px;background:${color};border:1.5px solid #fff;transform:rotate(45deg);box-shadow:0 0 6px rgba(0,0,0,0.6);"></div>`,
      iconSize: [size, size],
      iconAnchor: [size / 2, size / 2],
    });
  }

  function starIcon(color, size = 14) {
    return L.divIcon({
      className: "tc-star",
      html: `<div style="font-size:${size}px;line-height:1;color:${color};text-shadow:0 0 4px #000,0 0 2px #fff;">★</div>`,
      iconSize: [size, size],
      iconAnchor: [size / 2, size / 2],
    });
  }

  function pboxTagIcon(bid, pct, color) {
    return L.divIcon({
      className: "pbox-tag",
      html: `<div style="background:rgba(10,34,51,0.92);color:${color};border:1px solid ${color};font-family:IBM Plex Mono,monospace;font-size:11px;font-weight:700;padding:1px 6px;border-radius:4px;white-space:nowrap;">${bid}: ${fmtNum(pct, 1)}%</div>`,
      iconSize: [74, 20],
      iconAnchor: [0, 20],
    });
  }

  function buildMapLayers() {
    const d = state.data;
    const wp = d.waypoints;
    const realM5 = d.mike5_comparison[0];
    const mythM5 = d.mike5_comparison[1];

    // 1. Real MIKE ROUTE (1965 FLIP)
    const gReal = L.layerGroup();
    L.polyline(d.routes.mike_real_tbg_m5, { color: "#66e4cd", weight: 3.2, opacity: 0.95 }).addTo(gReal);
    L.polyline(d.routes.mike_real_m5_limon, { color: "#66e4cd", weight: 3.2, opacity: 0.95 }).addTo(gReal);
    L.circleMarker(wp.M5_REAL, { radius: 7, color: "#0a2233", weight: 2, fillColor: "#66e4cd", fillOpacity: 1 })
      .bindPopup(() => `
        <div class="pop-title">MIKE 5 REAL (FLIP 1962–1965)</div>
        <div class="pop-mono">09°16'N, 081°00'W</div>
        <div>TBG → M-5: ${fmtNum(realM5.dist_taboga_nm, 2)} ${nmUnit()} @ ${fmtNum(realM5.bearing_taboga_mag_deg, 1)}°M<br>
        M-5 → Limón: ${fmtNum(realM5.dist_to_limon_nm, 2)} ${nmUnit()} @ ${fmtNum(realM5.bearing_to_limon_mag_deg, 1)}°M</div>
      `)
      .addTo(gReal);
    L.circleMarker(wp.HOWARD, { radius: 5.5, color: "#fff", weight: 1.5, fillColor: "#f4f5ec", fillOpacity: 1 })
      .bindPopup(() => `<div class="pop-title">Howard AFB (MBHO)</div><div class="pop-mono">11:49Z (06:49 PAN / 05:49 CR)</div>`)
      .addTo(gReal);
    L.circleMarker(wp.LIMON, { radius: 5.5, color: "#fff", weight: 1.5, fillColor: "#f4f5ec", fillOpacity: 1 })
      .bindPopup(() => `<div class="pop-title">Puerto Limón (MRLM / TIKY 380 kHz)</div><div class="pop-mono">${fmtCoord(wp.LIMON[0], wp.LIMON[1])}</div>`)
      .addTo(gReal);
    L.circleMarker(wp.RADAR_110NM, { radius: 5.5, color: "#0a2233", weight: 1.5, fillColor: "#f2dc69", fillOpacity: 1 })
      .bindPopup(() => `
        <div class="pop-title">${state.lang === "es" ? "Corte radar Semaphore Hill (110 MN TBG)" : "Semaphore Hill Radar Cutoff (110 NM TBG)"}</div>
        <div class="pop-mono">${fmtNum(d.meta.radar_cutoff.dist_past_m5_nm, 1)} ${nmUnit()} ${state.lang === "es" ? "NO" : "NW"} M-5 · ${fmtNum(d.meta.radar_cutoff.dist_from_semaphore_nm, 1)} ${nmUnit()}</div>
        <div>${state.lang === "es" ? "Tierra 4/3:" : "4/3-Earth:"} ${fmtNum(d.meta.radar_cutoff.min_alt_geometric_43_ft, 0)} ft (${state.lang === "es" ? `inclinación ${fmtNum(0.25, 2)}°` : `${fmtNum(0.25, 2)}° tilt`}: ${fmtNum(d.meta.radar_cutoff.min_alt_with_025deg_tilt_ft, 0)} ft)</div>
      `)
      .addTo(gReal);
    state.layers.mike_real = gReal;

    // 2. 1968 Myth M-5
    const gMyth = L.layerGroup();
    L.polyline(d.routes.mike_myth, { color: "#ffa374", weight: 2.2, dashArray: "7 6", opacity: 0.9 }).addTo(gMyth);
    L.polyline([wp.M5_REAL, wp.M5_MYTH], { color: "#f2dc69", weight: 2, dashArray: "3 5", opacity: 0.9 }).addTo(gMyth);
    L.marker(wp.M5_MYTH, { icon: diamondIcon("#ffa374", 11) })
      .bindPopup(() => `
        <div class="pop-title">${state.lang === "es" ? "MIKE 5 erróneo (Panorama, 1968)" : "Erroneous MIKE 5 (Panorama, 1968)"}</div>
        <div class="pop-mono">09°40'N, 081°30'W · +${fmtNum(mythM5.offset_from_flip_nm, 2)} ${nmUnit()} (${fmtNum(d.meta.mike5_offset_km, 1)} km) ${state.lang === "es" ? "NO" : "NW"}</div>
        <div>${state.lang === "es"
          ? `Con este punto el T-43 habría requerido ${fmtNum(mythM5.t43_34min_avg_gs_kt, 1)} kt en ascenso y A0 queda a ${fmtNum(mythM5.debris_A0_crosstrack_nm, 2)} MN del eje.`
          : `Implies an impossible ${fmtNum(mythM5.t43_34min_avg_gs_kt, 1)} kt T-43 climb and shifts A0 to ${fmtNum(mythM5.debris_A0_crosstrack_nm, 2)} NM off-track.`}</div>
      `)
      .addTo(gMyth);
    state.layers.mike_myth = gMyth;

    // 3. GMRT Isobaths (200 m & 1,000 m)
    const gIso = L.layerGroup();
    for (const seg of d.isobaths.d200m) {
      L.polyline(seg, { color: "#f2dc69", weight: 2.0, opacity: 0.9, interactive: false }).addTo(gIso);
    }
    for (const seg of d.isobaths.d1000m) {
      L.polyline(seg, { color: "#88b3c7", weight: 1.1, dashArray: "4 5", opacity: 0.65, interactive: false }).addTo(gIso);
    }
    state.layers.isobaths = gIso;

    // 4. Expeditions 1-4 Polygons
    const gExp = L.layerGroup();
    for (const exp of d.expeditions) {
      for (const ring of exp.rings) {
        L.polygon(ring, {
          color: "#ffffff",
          weight: 1.3,
          fillColor: exp.color,
          fillOpacity: 0.56,
        })
          .bindPopup(() => `
            <div class="pop-title">${exp.label}</div>
            <div class="pop-mono">${state.lang === "es" ? "Prof. mediana GMRT:" : "GMRT median depth:"} ${fmtNum(exp.depth_median_m, 1)} m · ${fmtNum(exp.pct_lt_200m, 1)}% &lt;200 m</div>
            <div>${state.lang === "es" ? "Área pub./georref.:" : "Pub./georef. area:"} ${fmtNum(exp.published_ha, 0)} / ${fmtNum(exp.georef_polygon_ha, 0)} ha<br>
            ${state.lang === "es" ? "Desvío vs. MIKE ROUTE:" : "MIKE ROUTE offset:"} ${exp.crosstrack_nm >= 0 ? "+" : ""}${fmtNum(exp.crosstrack_nm, 2)} ${nmUnit()}<br>
            ${state.lang === "es" ? "Masa posterior capturada:" : "Posterior captured:"} <strong>${fmtNum(exp.captured_pct, 2)}%</strong></div>
          `)
          .addTo(gExp);
      }
    }
    state.layers.expeditions = gExp;

    // 5. Nov 7-8 Recoveries & Airborne Sightings (dynamic bilingual popup!)
    const gRec = L.layerGroup();
    for (const r of d.recoveries) {
      if (r.tier === "unconfirmed" || r.tier === "drift_line_marker") continue;
      const isAir = r.id === "A1" || r.id === "A0";
      const isPrimary = r.tier === "primary_deck_log" || r.tier === "confirmed_recovery";
      const icon = isAir ? diamondIcon("#ff5252", 12) : starIcon(isPrimary ? "#ff5a52" : "#ffa374", isPrimary ? 15 : 12);
      L.marker([r.lat, r.lon], { icon })
        .bindPopup(() => {
          const loc = state.lang === "es" && RECOVERY_ES[r.id] ? RECOVERY_ES[r.id] : null;
          const unitTxt = loc ? loc.unit : r.unit;
          const itemsTxt = loc ? loc.items : r.items;
          const srcTxt = loc ? loc.source : r.source;
          return `
            <div class="pop-title">${r.id} · ${unitTxt}</div>
            <div class="pop-mono">${r.utc.replace("T", " ").replace(":00Z", "Z")} · ${fmtCoord(r.lat, r.lon)}</div>
            <div>${itemsTxt}</div>
            <div class="pop-mono">${r.depth_m > 0 ? `GMRT ~${fmtNum(r.depth_m, 0)} m · ` : ""}${srcTxt}</div>
          `;
        })
        .addTo(gRec);
    }
    state.layers.recoveries = gRec;

    // 6. 1965 Reverse-Drift Sample Plumes
    const gPlumes = L.layerGroup();
    const plumeColors = { DC_VEST_Nov8: "#e05a47", DC_PEREYRA_Nov8: "#e89b48" };
    for (const [aid, tracks] of Object.entries(d.backward_plumes)) {
      for (const tr of tracks) {
        L.polyline(tr, { color: plumeColors[aid] || "#ffa374", weight: 1.3, opacity: 0.48, interactive: false }).addTo(gPlumes);
      }
    }
    state.layers.plumes = gPlumes;

    // 7. 2017 NOAA Drifters (dynamic bilingual popup using site_es / site_en!)
    const gDrifters = L.layerGroup();
    for (const dr of d.drifters_2017) {
      const fullPts = dr.points.map((p) => [p[1], p[2]]);
      L.polyline(fullPts, { color: dr.color, weight: 1.5, opacity: 0.25, dashArray: "3 4", interactive: false }).addTo(gDrifters);
      const trail = L.polyline([], { color: dr.color, weight: 3.4, opacity: 0.95 }).addTo(gDrifters);
      const marker = L.circleMarker(fullPts[0], {
        radius: 7,
        color: "#0a2233",
        weight: 2,
        fillColor: dr.color,
        fillOpacity: 1,
      })
        .bindPopup(() => {
          const site = state.lang === "es" ? dr.site_es : dr.site_en;
          const crossTxt = dr.hours_to_80_55W
            ? (state.lang === "es"
                ? `<br>Cruza ${fmtNum(80.55, 2)}°W en ${fmtNum(dr.hours_to_80_55W, 0)} h (${fmtNum(dr.hours_to_80_55W / 24, 1)} d)`
                : `<br>Crosses ${fmtNum(80.55, 2)}°W in ${fmtNum(dr.hours_to_80_55W, 0)} h (${fmtNum(dr.hours_to_80_55W / 24, 1)} d)`)
            : (state.lang === "es"
                ? "<br>Atrapado/frenado en Golfo de los Mosquitos"
                : "<br>Stalled/recirculated in Golfo de los Mosquitos");
          return `
            <div class="pop-title">NOAA GDP ${dr.id} (${dr.short})</div>
            <div class="pop-mono">${site} · ${state.lang === "es" ? "Lanzamiento" : "Launch"} ${dr.start_utc}</div>
            <div>${state.lang === "es" ? "A 125 h:" : "At 125 h:"} ${fmtNum(dr.dist_125h_pereyra_nm, 1)} ${nmUnit()} ${state.lang === "es" ? "del punto Pereyra" : "from Pereyra fix"}${crossTxt}</div>
          `;
        })
        .addTo(gDrifters);
      state.drifterTrails[dr.id] = trail;
      state.drifterMarkers[dr.id] = marker;
    }
    state.layers.drifters = gDrifters;

    // 8. Bayesian Heatmap Overlay (dynamic S1..S7)
    const gHeat = L.layerGroup();
    state.heatmapOverlay = L.imageOverlay("data/overlay_S1.png", d.meta.overlay_bounds, {
      opacity: 0.85,
      interactive: false,
    }).addTo(gHeat);
    state.layers.heatmap = gHeat;

    // 9. Disjoint Priority Boxes P1-P4 (dynamic bilingual popups & updatable tags!)
    const gPrio = L.layerGroup();
    const boxColors = ["#00e0c6", "#f2dc69", "#8ecae6", "#9fb3be"];
    state.pboxTagMarkers = [];
    d.priority_boxes.forEach((b, idx) => {
      const bid = b.box_id.split("_")[0];
      const color = boxColors[idx] || "#66e4cd";
      const rect = L.rectangle([[b.lat_min, b.lon_min], [b.lat_max, b.lon_max]], {
        color,
        weight: idx === 0 ? 3 : 2,
        dashArray: idx === 3 ? "5 5" : null,
        fillOpacity: idx === 0 ? 0.08 : 0.04,
      })
        .bindPopup(() => {
          const asset = state.lang === "es" && PRIO_ES[bid] ? PRIO_ES[bid].asset : b.required_asset_class;
          return `
            <div class="pop-title">${bid} · ${fmtNum(b.posterior_mass_pct, 2)}% ${state.lang === "es" ? "masa posterior" : "posterior mass"}</div>
            <div class="pop-mono">${fmtNum(b.lat_min, 2)}°–${fmtNum(b.lat_max, 2)}°N, ${fmtNum(Math.abs(b.lon_min), 2)}°–${fmtNum(Math.abs(b.lon_max), 2)}°W</div>
            <div>${state.lang === "es" ? "Área sin sonar:" : "Unscanned area:"} <strong>${fmtNum(b.unscanned_area_km2, 0)} km²</strong><br>
            ${state.lang === "es" ? "Prof. mediana:" : "Median depth:"} <strong>${fmtNum(b.depth_median_m, 0)} m</strong> (${fmtNum(b.pct_over_200m_depth, 1)}% &gt;200 m)<br>
            ${state.lang === "es" ? "Pico:" : "Peak:"} ${fmtCoord(b.peak_lat, b.peak_lon)}<br>
            ${state.lang === "es" ? "Equipo:" : "Asset:"} ${asset}</div>
          `;
        })
        .addTo(gPrio);
      const tagMarker = L.marker([b.lat_max + 0.012, b.lon_min + 0.01], {
        interactive: false,
        icon: pboxTagIcon(bid, b.posterior_mass_pct, color),
      }).addTo(gPrio);
      state.pboxTagMarkers.push({ marker: tagMarker, bid, pct: b.posterior_mass_pct, color });
      rect._tcBoxId = bid;
    });
    state.layers.priority = gPrio;

    // 10. Witness clusters (dynamic bilingual popup!)
    const gWit = L.layerGroup();
    for (const w of d.witnesses) {
      if (w.id === "W01") continue;
      const isSar = w.sar_confounder === "very_high" || w.sar_confounder === "high";
      L.circleMarker([w.lat, w.lon], {
        radius: 6.5,
        color: "#ffffff",
        weight: 1.5,
        fillColor: isSar ? "#f08a52" : "#66e4cd",
        fillOpacity: 0.95,
      })
        .bindPopup(() => {
          const confTxt = SAR_CONF_LABELS[state.lang][w.sar_confounder] || w.sar_confounder;
          const loc = state.lang === "es" && WITNESS_ES[w.id] ? WITNESS_ES[w.id] : null;
          const wName = loc ? loc.witness : w.witness;
          const wLoc = loc ? loc.location : w.location;
          const wNotes = loc ? loc.notes : w.notes;
          const timeLbl = WITNESS_TIME_LABELS[state.lang][w.reported_local_time] || w.reported_local_time;
          return `
            <div class="pop-title">${wName}</div>
            <div class="pop-mono">${wLoc} · ${timeLbl} (${w.tz_local})</div>
            <div>${wNotes}</div>
            <div class="pop-mono" style="margin-top:4px;">${state.lang === "es" ? "Confusor SAR (10–11 a.m.):" : "SAR confounder (10–11 a.m.):"} ${confTxt}</div>
          `;
        })
        .addTo(gWit);
    }
    state.layers.witnesses = gWit;

    syncLayerVisibility();
    updateDrifterFrame(state.drifterHour);
  }

  function refreshPboxTags() {
    if (!state.map || typeof window.L === "undefined") return;
    for (const item of state.pboxTagMarkers) {
      item.marker.setIcon(pboxTagIcon(item.bid, item.pct, item.color));
    }
  }

  function syncLayerVisibility() {
    if (state.map) {
      for (const [key, grp] of Object.entries(state.layers)) {
        const want = !!state.layerVisible[key];
        const has = state.map.hasLayer(grp);
        if (want && !has) grp.addTo(state.map);
        if (!want && has) state.map.removeLayer(grp);
      }
    }
    document.querySelectorAll("#layer-list input[data-layer]").forEach((cb) => {
      cb.checked = !!state.layerVisible[cb.dataset.layer];
    });
    document.getElementById("drifter-player").classList.toggle("hidden", !state.layerVisible.drifters);
  }

  function setScenario(key) {
    state.activeScenario = key;
    if (state.heatmapOverlay) {
      state.heatmapOverlay.setUrl(`data/overlay_${key}.png`);
    }
    document.querySelectorAll("#scenario-pills .scen-pill").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.scen === key);
    });
    renderScenarioMetrics();
  }

  function renderScenarioMetrics() {
    const row = state.data.sensitivity.find((s) => s.key === state.activeScenario);
    if (!row) return;
    const t = I18N[state.lang];
    const info = t.scenarios[state.activeScenario];
    const el = document.getElementById("scenario-metrics");
    const isLand = state.activeScenario === "S7";
    el.innerHTML = `
      <span>${info.desc}</span>
      <span>${state.lang === "es" ? "Fuera del sonar 2015–18:" : "Unscanned (2015–18):"} <strong>${fmtNum(row.missed_by_2015_2018_sonar_pct, 1)}%</strong></span>
      <span>${isLand ? (state.lang === "es" ? "Elevación media:" : "Mean elev.:") : (state.lang === "es" ? "Profundidad media:" : "Mean depth:")} <strong>${fmtNum(row.mean_depth_or_elev_m, 0)} m</strong></span>
      ${!isLand ? `<span>${state.lang === "es" ? "En aguas >200 m:" : "Deeper than 200 m:"} <strong>${fmtNum(row.deep_water_gt200m_pct, 1)}%</strong></span>` : ""}
    `;
  }

  function applyPreset(preset) {
    state.activePreset = preset;
    stopDrifterPlayback();

    const configs = {
      mike5: {
        bounds: [[8.65, -83.25], [10.15, -79.45]],
        layers: { mike_real: true, mike_myth: true, isobaths: false, expeditions: false, recoveries: true, plumes: false, drifters: false, heatmap: false, priority: false, witnesses: false },
        scen: "S1",
      },
      trap200: {
        bounds: [[9.15, -83.15], [10.12, -81.55]],
        layers: { mike_real: true, mike_myth: false, isobaths: true, expeditions: true, recoveries: true, plumes: false, drifters: false, heatmap: false, priority: false, witnesses: false },
        scen: "S1",
      },
      drifters: {
        bounds: [[8.65, -83.05], [10.15, -79.60]],
        layers: { mike_real: true, mike_myth: false, isobaths: false, expeditions: false, recoveries: true, plumes: true, drifters: true, heatmap: false, priority: false, witnesses: false },
        scen: "S1",
      },
      priority: {
        bounds: [[9.05, -83.15], [10.15, -80.95]],
        layers: { mike_real: true, mike_myth: false, isobaths: true, expeditions: true, recoveries: true, plumes: false, drifters: false, heatmap: true, priority: true, witnesses: false },
        scen: "S1",
      },
      land: {
        bounds: [[9.25, -83.62], [10.05, -82.25]],
        layers: { mike_real: true, mike_myth: false, isobaths: false, expeditions: true, recoveries: false, plumes: false, drifters: false, heatmap: true, priority: false, witnesses: true },
        scen: "S7",
      },
    };

    const cfg = configs[preset] || configs.mike5;
    Object.assign(state.layerVisible, cfg.layers);
    setScenario(cfg.scen);
    syncLayerVisibility();

    document.querySelectorAll(".preset-btn").forEach((b) => {
      const on = b.dataset.preset === preset;
      b.classList.toggle("active", on);
      b.setAttribute("aria-selected", on ? "true" : "false");
    });
    document.getElementById("preset-caption").textContent = getPresetCaption(preset);
    if (state.map) {
      state.map.flyToBounds(cfg.bounds, { padding: [24, 24], duration: 0.7 });
    }
  }

  // ---- DRIFTER TIME PLAYER ----
  function refreshPlayButton() {
    const btn = document.getElementById("btn-drifter-play");
    if (!btn) return;
    if (state.drifterTimer) {
      btn.innerHTML = `⏸ <span>${I18N[state.lang].pause_label}</span>`;
    } else {
      btn.innerHTML = `▶ <span>${I18N[state.lang].play_label}</span>`;
    }
  }

  function updateDrifterFrame(hour) {
    state.drifterHour = hour;
    const slider = document.getElementById("drifter-slider");
    slider.value = String(hour);
    document.getElementById("drifter-clock").textContent = `${hour} h (${fmtNum(hour / 24, 1)} d)`;

    const readout = document.getElementById("drifter-readout");
    const cards = [];
    for (const dr of state.data.drifters_2017) {
      const pts = dr.points;
      const trailPts = [];
      let cur = pts[0];
      for (const p of pts) {
        if (p[0] <= hour) {
          trailPts.push([p[1], p[2]]);
          cur = p;
        } else {
          break;
        }
      }
      if (state.drifterTrails[dr.id]) {
        state.drifterTrails[dr.id].setLatLngs(trailPts);
        state.drifterMarkers[dr.id].setLatLng([cur[1], cur[2]]);
      }
      const ended = hour > dr.total_hours;
      const site = state.lang === "es" ? dr.site_es : dr.site_en;
      const statusTxt = ended
        ? (state.lang === "es" ? `Fin registro (${fmtNum(dr.total_hours, 0)} h)` : `Track ended (${fmtNum(dr.total_hours, 0)} h)`)
        : `${fmtNum(cur[3], 2)} kt`;
      cards.push(`
        <div class="drifter-pill">
          <div class="dp-head"><span class="dp-dot" style="background:${dr.color}"></span><span>${dr.short} · ${site}</span></div>
          <div class="dp-meta">${fmtNum(cur[1], 2)}°N, ${fmtNum(Math.abs(cur[2]), 2)}°W · ${statusTxt}</div>
        </div>
      `);
    }
    readout.innerHTML = cards.join("");

    // Dynamic NOAA AOML climatology context from drifter_summary
    const ds = state.data.drifter_summary;
    const noteEl = document.getElementById("drifter-clim-note");
    if (noteEl && ds) {
      noteEl.textContent = state.lang === "es"
        ? `Base NOAA AOML (${ds.caribbean_drifters_total} boyas, ${fmtNum(ds.valid_velocity_obs_assimilated, 0)} obs., ${ds.year_min}–${ds.year_max}): núcleo de corriente 9,2°–9,7°N = ${fmtNum(ds.jet_core_92_97N_all_year_median_ve_ms, 2)} m/s vs. Golfo de los Mosquitos = ${fmtNum(ds.embayment_85_92N_all_year_median_ve_ms, 2)} m/s.`
        : `NOAA AOML baseline (${ds.caribbean_drifters_total} buoys, ${fmtNum(ds.valid_velocity_obs_assimilated, 0)} obs., ${ds.year_min}–${ds.year_max}): 9.2°–9.7°N countercurrent core = ${fmtNum(ds.jet_core_92_97N_all_year_median_ve_ms, 2)} m/s vs. Golfo de los Mosquitos = ${fmtNum(ds.embayment_85_92N_all_year_median_ve_ms, 2)} m/s.`;
    }
  }

  function stopDrifterPlayback() {
    if (state.drifterTimer) {
      clearInterval(state.drifterTimer);
      state.drifterTimer = null;
    }
    refreshPlayButton();
  }

  function toggleDrifterPlayback() {
    if (state.drifterTimer) {
      stopDrifterPlayback();
      return;
    }
    if (state.drifterHour >= 235) state.drifterHour = 0;
    state.drifterTimer = setInterval(() => {
      state.drifterHour += 2;
      if (state.drifterHour > 235) {
        updateDrifterFrame(235);
        stopDrifterPlayback();
        return;
      }
      updateDrifterFrame(state.drifterHour);
    }, 65);
    refreshPlayButton();
  }

  // ---- TIMELINE ----
  const CONFLICT_LABELS = {
    es: {
      tz_corrupted_in_secondary_lit: "Conflicto huso horario (EST vs CST)",
      m5_time_conflict: "Tensión 12:27Z vs 12:36Z en M-5",
      engine_num_conflict_3_vs_4: "Motor #3 (5619 kHz) vs #4 (Protti)",
      kinematic_eta_tension: "Tensión cinemática (58,7 MN / 15 min = 235 kt)",
      sar_witness_confounder: "Inicio vuelos SAR USAF (C-130 / SC-54D)",
    },
    en: {
      tz_corrupted_in_secondary_lit: "Timezone corruption in secondary lit",
      m5_time_conflict: "12:27Z vs 12:36Z M-5 timing tension",
      engine_num_conflict_3_vs_4: "Engine #3 (5619 kHz) vs #4 (Protti)",
      kinematic_eta_tension: "Kinematic tension (58.7 NM / 15 min = 235 kt)",
      sar_witness_confounder: "USAF SAR sorties launch (C-130 / SC-54D)",
    },
  };

  function renderTimeline() {
    const wrap = document.getElementById("timeline-list");
    const tz = state.activeTz;
    const suffix = tz === "utc" ? "Z" : tz === "panama_est" ? " PAN" : " CR";
    const items = state.data.timeline.map((ev) => {
      const tVal = tz === "utc" ? ev.utc.slice(11, 16) + "Z" : ev[tz] + suffix;
      const delta = ev.minutes_since_takeoff >= 0 ? `T+${ev.minutes_since_takeoff} min` : `T${ev.minutes_since_takeoff} min`;
      const cls =
        ev.event_type.includes("mayday") || ev.event_type.includes("final")
          ? "tl-critical"
          : ev.event_type.includes("alert") || ev.event_type.includes("missed")
          ? "tl-alert"
          : "";
      const cLabel = ev.conflict_flag && ev.conflict_flag !== "none"
        ? `<span class="tag tag-conflict">${CONFLICT_LABELS[state.lang][ev.conflict_flag] || ev.conflict_flag}</span>`
        : "";
      const summaryTxt = state.lang === "es" ? (TIMELINE_ES[ev.utc] || ev.summary) : ev.summary;
      const stationTxt = state.lang === "es" ? (TIMELINE_STATION_ES[ev.station] || ev.station) : ev.station;
      const sourceTxt = state.lang === "es" ? (TIMELINE_SOURCE_ES[ev.primary_source] || ev.primary_source) : ev.primary_source;
      return `
        <article class="tl-item ${cls}">
          <div class="tl-time">${tVal}<small>${delta}</small></div>
          <div class="tl-body">
            <h4>${stationTxt}</h4>
            <p>${summaryTxt}</p>
            <div class="tl-meta">
              <span class="tag">${sourceTxt}</span>
              ${ev.alt_ft > 0 ? `<span class="tag">${fmtNum(ev.alt_ft, 0)} ft</span>` : ""}
              ${cLabel}
            </div>
          </div>
        </article>
      `;
    });
    wrap.innerHTML = items.join("");
  }

  // ---- INTERACTIVE SVG ALTITUDE PROFILE ----
  function renderElevationProfile() {
    const ep = state.data.elevation_profile;
    const wrap = document.getElementById("profile-svg-wrap");
    const W = 720, H = 310;
    const pad = { l: 56, r: 22, t: 24, b: 40 };
    const pw = W - pad.l - pad.r;
    const ph = H - pad.t - pad.b;
    const maxD = ep.d_el_coco_nm;
    const minY = -400, maxY = 10500;
    const sx = (d) => pad.l + (d / maxD) * pw;
    const sy = (y) => pad.t + (1 - (y - minY) / (maxY - minY)) * ph;
    const u = nmUnit();

    let terrPath = `M ${sx(ep.dist_nm[0]).toFixed(1)} ${sy(0).toFixed(1)} `;
    for (let i = 0; i < ep.dist_nm.length; i++) {
      terrPath += `L ${sx(ep.dist_nm[i]).toFixed(1)} ${sy(Math.max(ep.elev_ft[i], 0)).toFixed(1)} `;
    }
    terrPath += `L ${sx(maxD).toFixed(1)} ${sy(0).toFixed(1)} Z`;

    const d0 = ep.d_start_emergency_nm;
    const dImpactLo = d0 + (ep.alt_start_ft / ep.sink_2eng_hi_fpm) * (ep.gs_2eng_kt / 60);
    const dImpactHi = d0 + (ep.alt_start_ft / ep.sink_2eng_lo_fpm) * (ep.gs_2eng_kt / 60);
    // Arithmetic mean sink matching Plate 02 (analysis/figures.py: 0.5*(alt_lo + alt_hi))
    const sinkMid = 0.5 * (ep.sink_2eng_lo_fpm + ep.sink_2eng_hi_fpm);
    const dImpactMid = d0 + (ep.alt_start_ft / sinkMid) * (ep.gs_2eng_kt / 60);
    const conePath = `M ${sx(d0).toFixed(1)} ${sy(ep.alt_start_ft).toFixed(1)} L ${sx(dImpactHi).toFixed(1)} ${sy(0).toFixed(1)} L ${sx(dImpactLo).toFixed(1)} ${sy(0).toFixed(1)} Z`;

    let grid = "";
    for (const yv of [0, 2000, 4000, 6000, 8000, 10000]) {
      const yy = sy(yv).toFixed(1);
      grid += `<line x1="${pad.l}" y1="${yy}" x2="${W - pad.r}" y2="${yy}" stroke="${yv === 0 ? "#006961" : "#e3e6de"}" stroke-width="${yv === 0 ? 1.4 : 0.8}" />`;
      grid += `<text x="${pad.l - 8}" y="${Number(yy) + 4}" text-anchor="end" fill="#4b6577" font-family="IBM Plex Mono,monospace" font-size="10">${fmtNum(yv, 0)}</text>`;
    }
    for (const dv of [0, 25, 50, 75, 100, 125, 150, 175]) {
      const xx = sx(dv).toFixed(1);
      grid += `<text x="${xx}" y="${H - 12}" text-anchor="middle" fill="#4b6577" font-family="IBM Plex Mono,monospace" font-size="10">${dv} ${u}</text>`;
    }

    wrap.innerHTML = `
      <svg viewBox="0 0 ${W} ${H}" id="profile-svg" role="img" aria-label="C-54G descent profile vs Talamanca relief">
        <rect x="${pad.l}" y="${sy(0)}" width="${sx(ep.d_sixaola_nm) - pad.l}" height="${sy(minY) - sy(0)}" fill="#cde0e7" opacity="0.7" />
        ${grid}
        <path d="${terrPath}" fill="#6e8072" opacity="0.88" />
        <line x1="${sx(ep.d_sixaola_nm)}" y1="${pad.t}" x2="${sx(ep.d_sixaola_nm)}" y2="${sy(0)}" stroke="#4b6577" stroke-dasharray="3 3" stroke-width="1" />
        <path d="${conePath}" fill="#b53f2e" opacity="0.22" />
        <line x1="${sx(d0)}" y1="${sy(ep.alt_start_ft)}" x2="${sx(dImpactMid)}" y2="${sy(0)}" stroke="#b53f2e" stroke-width="2.4" />
        <line x1="${sx(d0)}" y1="${sy(ep.alt_start_ft)}" x2="${sx(maxD)}" y2="${sy(ep.alt_start_ft)}" stroke="#006961" stroke-width="2" stroke-dasharray="6 4" />
        <circle cx="${sx(d0)}" cy="${sy(ep.alt_start_ft)}" r="4.5" fill="#b53f2e" />
        <text x="${sx(d0) + 7}" y="${sy(ep.alt_start_ft) - 8}" fill="#b53f2e" font-size="11" font-weight="700">12:36Z · ${fmtNum(ep.alt_start_ft, 0)} ft</text>
        <text x="${sx(ep.d_sixaola_nm) - 5}" y="${pad.t + 14}" text-anchor="end" fill="#4b6577" font-size="10.5">${state.lang === "es" ? "Costa Sixaola" : "Sixaola Coast"}</text>
        <text x="${sx(ep.d_matama_nm)}" y="${sy(ep.matama_etopo_ft) - 18}" text-anchor="middle" fill="#102b3d" font-size="10.5" font-weight="700">Fila Matama (~${fmtNum(ep.matama_etopo_ft, 0)} ft ETOPO)</text>
        <line x1="${sx(maxD) - 1}" y1="${sy(3021)}" x2="${sx(maxD) - 10}" y2="${sy(8100)}" stroke="#102b3d" stroke-width="0.9" />
        <text x="${sx(maxD) - 4}" y="${sy(8400)}" text-anchor="end" fill="#102b3d" font-size="10" font-weight="600">El Coco (${fmtNum(3021, 0)} ft)</text>
        <line id="prof-cross" x1="${sx(85)}" y1="${pad.t}" x2="${sx(85)}" y2="${sy(minY)}" stroke="#102b3d" stroke-width="1.2" stroke-dasharray="3 3" opacity="0.7" />
        <rect id="prof-hit" x="${pad.l}" y="${pad.t}" width="${pw}" height="${ph}" fill="transparent" style="cursor:crosshair;" />
      </svg>
    `;

    const updateReadout = (distNm) => {
      const clamped = Math.max(0, Math.min(maxD, distNm));
      let idx = 0;
      let best = Infinity;
      for (let i = 0; i < ep.dist_nm.length; i++) {
        const diff = Math.abs(ep.dist_nm[i] - clamped);
        if (diff < best) { best = diff; idx = i; }
      }
      const elevFt = ep.elev_ft[idx];
      const tMin = Math.max(0, (clamped - d0) / (ep.gs_2eng_kt / 60));
      const alt2Lo = clamped < d0 ? ep.alt_start_ft : Math.max(0, ep.alt_start_ft - ep.sink_2eng_hi_fpm * tMin);
      const alt2Hi = clamped < d0 ? ep.alt_start_ft : Math.max(0, ep.alt_start_ft - ep.sink_2eng_lo_fpm * tMin);
      const cross = document.getElementById("prof-cross");
      if (cross) {
        cross.setAttribute("x1", sx(clamped).toFixed(1));
        cross.setAttribute("x2", sx(clamped).toFixed(1));
      }
      const isSea = elevFt <= 0;
      const ro = document.getElementById("profile-readout");
      ro.innerHTML = `
        <span>${state.lang === "es" ? "Distancia desde M-5:" : "Dist. from M-5:"} <strong>${fmtNum(clamped, 1)} ${u}</strong></span>
        <span>${isSea ? (state.lang === "es" ? "Superficie: Mar Caribe" : "Surface: Caribbean Sea") : `${state.lang === "es" ? "Relieve ETOPO:" : "ETOPO relief:"} <strong>${fmtNum(elevFt, 0)} ft (${fmtNum(elevFt * 0.3048, 0)} m)</strong>`}</span>
        <span>${state.lang === "es" ? "Banda 2 motores:" : "2-engine band:"} <strong>${alt2Hi <= 0 ? (state.lang === "es" ? "Impacto previo (0 ft)" : "Impacted (0 ft)") : `${fmtNum(alt2Lo, 0)}–${fmtNum(alt2Hi, 0)} ft`}</strong></span>
        <span>${state.lang === "es" ? "3 motores:" : "3-engine:"} <strong>${fmtNum(ep.alt_start_ft, 0)} ft</strong></span>
      `;
    };

    const svg = document.getElementById("profile-svg");
    const hit = document.getElementById("prof-hit");
    const handleMove = (clientX) => {
      const rect = svg.getBoundingClientRect();
      const xSvg = ((clientX - rect.left) / rect.width) * W;
      const dNm = ((xSvg - pad.l) / pw) * maxD;
      updateReadout(dNm);
    };
    hit.addEventListener("mousemove", (e) => handleMove(e.clientX));
    hit.addEventListener("click", (e) => handleMove(e.clientX));
    hit.addEventListener("touchstart", (e) => {
      if (e.touches[0]) handleMove(e.touches[0].clientX);
    }, { passive: true });
    hit.addEventListener("touchmove", (e) => {
      if (e.touches[0]) handleMove(e.touches[0].clientX);
    }, { passive: true });
    updateReadout(60);
  }

  function renderMCOutcomes() {
    const wrap = document.getElementById("mc-outcomes");
    const names = {
      Early_Albrook: state.lang === "es" ? "Albrook temprana (12:36–12:55Z)" : "Early Albrook (12:36–12:55Z)",
      TwoEng_Protti: state.lang === "es" ? "2 motores fuera (Protti + B.S.55)" : "2 engines out (Protti + B.S.55)",
      ThreeEng_Protti: state.lang === "es" ? "3 motores sanos (solo #3 bandera)" : "3 engines healthy (#3 feathered)",
    };
    const legend = `
      <div style="display:flex;gap:12px;flex-wrap:wrap;font-size:0.74rem;color:var(--mute);margin-bottom:2px;">
        <span style="display:inline-flex;align-items:center;gap:5px;"><i style="width:10px;height:10px;border-radius:2px;background:var(--sea);display:inline-block;"></i>${state.lang === "es" ? "Mar Caribe" : "Caribbean Sea"}</span>
        <span style="display:inline-flex;align-items:center;gap:5px;"><i style="width:10px;height:10px;border-radius:2px;background:#c8b88a;display:inline-block;"></i>${state.lang === "es" ? "Llanura / Limón" : "Lowland / Limón"}</span>
        <span style="display:inline-flex;align-items:center;gap:5px;"><i style="width:10px;height:10px;border-radius:2px;background:var(--red);display:inline-block;"></i>${state.lang === "es" ? "Relieve ≥400 m" : "Terrain ≥400 m"}</span>
      </div>
    `;
    wrap.innerHTML = legend + state.data.flight_outcomes.map((r) => {
      const lowPct = r.coastal_lowland_lt400m_pct + r.limon_arrival_pct;
      return `
        <div class="mc-row">
          <h4><span>${names[r.branch_code] || r.label}</span><span style="font-family:var(--mono);color:var(--sea);">${fmtNum(r.sea_impact_pct, 1)}% ${state.lang === "es" ? "mar" : "sea"}</span></h4>
          <div class="mc-stack" title="${names[r.branch_code]}">
            <div class="mc-seg-sea" style="width:${r.sea_impact_pct}%"></div>
            <div class="mc-seg-low" style="width:${lowPct}%"></div>
            <div class="mc-seg-mtn" style="width:${r.all_land_gt400m_pct}%"></div>
          </div>
          <div class="mc-nums">
            <span>${state.lang === "es" ? "Llanura/Limón:" : "Lowland/Limón:"} ${fmtNum(lowPct, 1)}%</span>
            <span>${state.lang === "es" ? "Todo ≥400 m:" : "All ≥400 m:"} <strong>${fmtNum(r.all_land_gt400m_pct, 2)}%</strong></span>
            <span>${state.lang === "es" ? "Talamanca int.:" : "Interior Talamanca:"} <strong>${fmtNum(r.interior_talamanca_gt400m_pct, 2)}%</strong></span>
          </div>
        </div>
      `;
    }).join("");
  }

  // ---- INTERACTIVE BATHYMETRY HISTOGRAM ----
  function renderDepthHistogram() {
    const bins = state.data.depth_histogram;
    const wrap = document.getElementById("hist-svg-wrap");
    const W = 560, H = 260;
    const pad = { l: 42, r: 16, t: 20, b: 36 };
    const pw = W - pad.l - pad.r;
    const ph = H - pad.t - pad.b;
    const maxPct = Math.max(...bins.map((b) => b.pct), 18);
    const bw = pw / bins.length;
    const sy = (v) => pad.t + (1 - v / maxPct) * ph;

    let bars = "";
    bins.forEach((b, i) => {
      const x = pad.l + i * bw;
      const y = sy(b.pct);
      const h = Math.max(0, pad.t + ph - y);
      const fill = b.over_200m ? "#66e4cd" : "#f2dc69";
      bars += `<rect class="hist-bar" data-idx="${i}" x="${(x + 1).toFixed(1)}" y="${y.toFixed(1)}" width="${Math.max(bw - 2, 2).toFixed(1)}" height="${h.toFixed(1)}" fill="${fill}" opacity="0.82" style="cursor:pointer;" />`;
    });

    const x200 = pad.l + 2 * bw;
    let ticks = "";
    for (const d of [0, 500, 1000, 1500, 2000, 2500]) {
      const xx = pad.l + (d / 2800) * pw;
      ticks += `<text x="${xx.toFixed(1)}" y="${H - 10}" text-anchor="middle" fill="#a9c1cc" font-family="IBM Plex Mono,monospace" font-size="10">${fmtNum(d, 0)} m</text>`;
    }
    for (const pv of [0, 5, 10, 15]) {
      const yy = sy(pv);
      ticks += `<line x1="${pad.l}" y1="${yy.toFixed(1)}" x2="${W - pad.r}" y2="${yy.toFixed(1)}" stroke="#224a66" stroke-width="0.7" />`;
      ticks += `<text x="${pad.l - 7}" y="${(yy + 3.5).toFixed(1)}" text-anchor="end" fill="#a9c1cc" font-family="IBM Plex Mono,monospace" font-size="10">${pv}%</text>`;
    }

    wrap.innerHTML = `
      <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Bathymetric depth distribution 0 to 2800 meters">
        ${ticks}
        ${bars}
        <line x1="${x200.toFixed(1)}" y1="${pad.t}" x2="${x200.toFixed(1)}" y2="${pad.t + ph}" stroke="#f2dc69" stroke-width="2" stroke-dasharray="5 4" />
        <text x="${(x200 + 8).toFixed(1)}" y="${pad.t + 16}" fill="#f2dc69" font-size="11.5" font-weight="700">${fmtNum(state.data.meta.deep_gt200m_pct, 1)}% &gt; 200 m (${state.lang === "es" ? "límite EdgeTech" : "EdgeTech ceiling"})</text>
      </svg>
    `;

    const ro = document.getElementById("hist-readout");
    wrap.querySelectorAll(".hist-bar").forEach((bar) => {
      const show = () => {
        const b = bins[Number(bar.dataset.idx)];
        wrap.querySelectorAll(".hist-bar").forEach((el) => el.setAttribute("opacity", el === bar ? "1.0" : "0.55"));
        ro.textContent = `${fmtNum(b.depth_min_m, 0)}–${fmtNum(b.depth_max_m, 0)} m: ${fmtNum(b.pct, 2)}% ${b.over_200m ? "(>200 m)" : "(<200 m)"}`;
      };
      bar.addEventListener("mouseenter", show);
      bar.addEventListener("click", show);
    });
  }

  // ---- FORWARD DRIFT BARS (with explicit inline scale legend!) ----
  function renderDriftValidation() {
    const wrap = document.getElementById("drift-bars");
    const rows = state.data.drift_forward.filter((r) => r.regime === state.activeRegime);
    const u = nmUnit();
    const shortLabels = {
      Exp4_Limon_Cahuita_Shelf: state.lang === "es" ? "Exp. 4 Limón (somera)" : "Exp. 4 Limón (shallow)",
      Exp1_Cahuita_Shelf: state.lang === "es" ? "Exp. 1 Cahuita (somera)" : "Exp. 1 Cahuita (shallow)",
      Exp2_3_Sixaola_Bocas_Shelf: state.lang === "es" ? "Exp. 2–3 Sixaola (somera)" : "Exp. 2–3 Sixaola (shallow)",
      Corridor_A_MikeRoute_Off_Sixaola_Bocas: state.lang === "es" ? "Corredor A · MIKE ROUTE / A1 (prof.)" : "Corridor A · MIKE ROUTE / A1 (deep)",
      Corridor_B_MikeRoute_Bocas_Escudo: state.lang === "es" ? "Corredor B · MIKE ROUTE / A0 (prof.)" : "Corridor B · MIKE ROUTE / A0 (deep)",
      Corridor_C_Mike5_Radar_Loss: state.lang === "es" ? "Corredor C · M-5 / radar (prof.)" : "Corridor C · M-5 / radar (deep)",
    };

    const legend = `
      <div style="display:flex;gap:14px;flex-wrap:wrap;font-size:0.72rem;color:var(--grey);margin-bottom:4px;">
        <span style="display:inline-flex;align-items:center;gap:5px;"><i style="width:10px;height:8px;border-radius:2px;background:#d8a679;display:inline-block;"></i>${state.lang === "es" ? "% encalla en costa (escala 0–100%)" : "% stranded ashore (0–100% scale)"}</span>
        <span style="display:inline-flex;align-items:center;gap:5px;"><i style="width:10px;height:8px;border-radius:2px;background:var(--aqua);display:inline-block;"></i>${state.lang === "es" ? `Llegada <25 ${u} Dodge County (escala ×4 · 0–25%)` : `Arrival <25 ${u} Dodge County (×4 scale · 0–25%)`}</span>
      </div>
    `;

    wrap.innerHTML = legend + rows.map((r) => {
      const isBest = r.candidate_zone === "Corridor_A_MikeRoute_Off_Sixaola_Bocas";
      return `
        <div class="dv-row">
          <div class="dv-head">
            <span class="dv-name" style="${isBest ? "color:var(--gold);" : ""}">${shortLabels[r.candidate_zone] || r.candidate_zone}</span>
            <span class="dv-stat">&lt;25 ${u}: <strong>${fmtNum(r.within_25nm_dodge_log_pct, 1)}%</strong></span>
          </div>
          <div class="dv-track">
            <div class="bar-bg"><div class="bar-fill-strand" style="width:${r.stranded_pct}%"></div></div>
            <div class="bar-bg"><div class="bar-fill-arrive" style="width:${Math.min(100, r.within_25nm_dodge_log_pct * 4)}%"></div></div>
          </div>
          <div class="dv-sub">
            <span>${state.lang === "es" ? "Encalla:" : "Stranded:"} ${fmtNum(r.stranded_pct, 1)}%</span>
            <span>${state.lang === "es" ? "Mediana a flote:" : "Floating med.:"} ${fmtNum(r.floating_median_nov8_lat, 2)}°N, ${fmtNum(Math.abs(r.floating_median_nov8_lon), 2)}°W</span>
          </div>
        </div>
      `;
    }).join("");
  }

  // ---- EXPEDITION TABLE (true WGS-84 geodesic union + Exp 3 2.14x footnote!) ----
  function renderExpeditionTable() {
    const tbody = document.querySelector("#expedition-table tbody");
    const m = state.data.meta;
    const u = nmUnit();
    const rowsHtml = state.data.expeditions.map((e) => `
      <tr>
        <td><strong>${e.label}</strong></td>
        <td class="num">${fmtNum(e.published_ha, 0)} / ${fmtNum(e.georef_polygon_ha, 0)} ha${e.id === "Exp3" ? "*" : ""}</td>
        <td class="num">${fmtNum(e.depth_median_m, 1)} m</td>
        <td class="num">${fmtNum(e.pct_lt_200m, 1)}%</td>
        <td class="num">${e.crosstrack_nm >= 0 ? "+" : ""}${fmtNum(e.crosstrack_nm, 2)} ${u}</td>
        <td class="num"><strong>${fmtNum(e.captured_pct, 2)}%</strong></td>
      </tr>
    `);
    rowsHtml.push(`
      <tr class="total-row">
        <td>${state.lang === "es" ? "Total 2015–2018 (unión geodésica WGS-84)" : "Total 2015–2018 (WGS-84 geodesic union)"}</td>
        <td class="num">${fmtNum(m.exp_published_ha, 0)} / ${fmtNum(m.exp_georef_union_ha, 0)} ha†</td>
        <td class="num">${fmtNum(m.exp_median_depth_m, 1)} m</td>
        <td class="num">${fmtNum(m.exp_pct_lt200m, 1)}%</td>
        <td class="num">—</td>
        <td class="num">${fmtNum(m.total_captured_pct, 2)}% (${fmtNum(m.total_missed_pct, 2)}% ${state.lang === "es" ? "sin cubrir" : "missed"})</td>
      </tr>
    `);
    tbody.innerHTML = rowsHtml.join("");

    const fnEl = document.getElementById("exp-table-footnote");
    if (fnEl) {
      if (!state.data.expeditions.length) {
        fnEl.textContent = "";
      } else {
        const unionNote = state.lang === "es"
          ? `†La suma aritmética de los polígonos mostrados es ${fmtNum(m.exp_georef_sum_ha, 1)} ha; la unión geodésica WGS-84 exacta es ${fmtNum(m.exp_georef_union_ha, 1)} ha (diferencia de ${fmtNum(m.exp_georef_diff_ha, 1)} ha por solapamiento interno Exp. 1A/1B y proyección, sin doble conteo en la probabilidad).`
          : `†Raw sum of displayed polygons is ${fmtNum(m.exp_georef_sum_ha, 1)} ha; exact WGS-84 geodesic union is ${fmtNum(m.exp_georef_union_ha, 1)} ha (${fmtNum(m.exp_georef_diff_ha, 1)} ha difference from internal Exp. 1A/1B overlap & projection, with zero double-counting in posterior capture).`;
        const exp3Note = m.exp3_published_ha > 0 && m.exp3_georef_ha > 0
          ? (state.lang === "es"
              ? ` *El corredor graficado de Exp. 3 abarca ${fmtNum(m.exp3_georef_ha, 0)} ha (${fmtNum(m.exp3_ratio, 2)}× las ${fmtNum(m.exp3_published_ha, 0)} ha barridas publicadas), por lo que sobrestima la cobertura efectiva.`
              : ` *Exp. 3's drawn corridor spans ${fmtNum(m.exp3_georef_ha, 0)} ha (${fmtNum(m.exp3_ratio, 2)}× the ${fmtNum(m.exp3_published_ha, 0)} ha reported scanned), making its effective coverage conservative.`)
          : "";
        fnEl.textContent = unionNote + exp3Note;
      }
    }
  }

  // ---- PRIORITY BOX CARDS & SENSITIVITY ----
  function renderPriorityCards() {
    const wrap = document.getElementById("prio-cards");
    wrap.innerHTML = state.data.priority_boxes.map((b, idx) => {
      const bid = b.box_id.split("_")[0];
      const titleTxt = state.lang === "es" && PRIO_ES[bid] ? PRIO_ES[bid].name : b.label.replace(/^Corridor P\d:\s*/, "");
      const assetTxt = state.lang === "es" && PRIO_ES[bid] ? PRIO_ES[bid].asset : b.required_asset_class;
      return `
        <article class="prio-card ${idx === 3 ? "p-muted" : ""}">
          <div class="prio-top">
            <span class="prio-id">${bid}</span>
            <span class="prio-mass">${fmtNum(b.posterior_mass_pct, 2)}%</span>
          </div>
          <p class="prio-name">${titleTxt}</p>
          <div class="prio-specs">
            <span>${fmtNum(b.lat_min, 2)}°–${fmtNum(b.lat_max, 2)}°N · ${fmtNum(Math.abs(b.lon_min), 2)}°–${fmtNum(Math.abs(b.lon_max), 2)}°W</span>
            <span>${state.lang === "es" ? "Área sin sonar:" : "Unscanned area:"} ${fmtNum(b.unscanned_area_km2, 0)} km²</span>
            <span>${state.lang === "es" ? "Prof. mediana:" : "Median depth:"} ${fmtNum(b.depth_median_m, 0)} m <span style="white-space:nowrap;">(${fmtNum(b.pct_over_200m_depth, 1)}% &gt;200 m)</span></span>
            <span>${state.lang === "es" ? "Densidad:" : "Density:"} ${fmtNum(b.prob_density_pct_per_100km2, 2)} %/100 km²</span>
          </div>
          <div class="prio-asset">${assetTxt}</div>
          <button type="button" class="prio-jump" data-box-idx="${idx}">${state.lang === "es" ? "Ver en el mapa ↑" : "Inspect on map ↑"}</button>
        </article>
      `;
    }).join("");

    wrap.querySelectorAll(".prio-jump").forEach((btn) => {
      btn.addEventListener("click", () => {
        const b = state.data.priority_boxes[Number(btn.dataset.boxIdx)];
        applyPreset("priority");
        document.getElementById("mapa").scrollIntoView({ behavior: "smooth" });
        if (state.map) {
          setTimeout(() => {
            state.map.flyToBounds([[b.lat_min, b.lon_min], [b.lat_max, b.lon_max]], { padding: [55, 55], duration: 0.7 });
          }, 250);
        }
      });
    });
  }

  function renderSensitivityBars() {
    const wrap = document.getElementById("sens-bars");
    const rows = state.data.sensitivity.slice(0, 6);
    const legend = `
      <div style="display:flex;gap:14px;flex-wrap:wrap;font-size:0.74rem;color:var(--mute);margin-bottom:4px;">
        <span style="display:inline-flex;align-items:center;gap:5px;"><i style="width:10px;height:8px;border-radius:2px;background:var(--ink);display:inline-block;"></i>${state.lang === "es" ? "% fuera del sonar 2015–18" : "% outside 2015–18 sonar"}</span>
        <span style="display:inline-flex;align-items:center;gap:5px;"><i style="width:10px;height:8px;border-radius:2px;background:var(--sea);display:inline-block;"></i>${state.lang === "es" ? "% en aguas >200 m" : "% in water >200 m"}</span>
      </div>
    `;
    wrap.innerHTML = legend + rows.map((r) => {
      const label = I18N[state.lang].scenarios[r.key].short;
      return `
        <div class="sens-row">
          <div class="sens-row-head">
            <span>${label}</span>
            <span>${state.lang === "es" ? "Sin sonar:" : "Missed:"} <strong>${fmtNum(r.missed_by_2015_2018_sonar_pct, 1)}%</strong> · &gt;200 m: <strong>${fmtNum(r.deep_water_gt200m_pct, 1)}%</strong></span>
          </div>
          <div class="sens-dual">
            <div class="sens-bar-bg"><div class="sens-bar-missed" style="width:${r.missed_by_2015_2018_sonar_pct}%"></div></div>
            <div class="sens-bar-bg"><div class="sens-bar-deep" style="width:${r.deep_water_gt200m_pct}%"></div></div>
          </div>
        </div>
      `;
    }).join("");
  }

  function renderControlsAndCopy() {
    const t = I18N[state.lang];
    document.documentElement.lang = state.lang;
    document.title = t.page_title;

    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const k = el.dataset.i18n;
      if (t[k] !== undefined) el.innerHTML = t[k];
    });
    if (state.mapOffline) renderMapOfflineFallback();

    // Dynamic land bullets reading flight_outcomes & sensitivity S7 live from JSON!
    const landBullets = document.querySelector("[data-i18n-list='land_bullets']");
    const b2 = state.data.flight_outcomes.find((r) => r.branch_code === "TwoEng_Protti");
    const b3 = state.data.flight_outcomes.find((r) => r.branch_code === "ThreeEng_Protti");
    const s7 = state.data.sensitivity.find((s) => s.key === "S7");
    if (landBullets && b2 && b3 && s7) {
      landBullets.innerHTML = state.lang === "es"
        ? `
          <li><strong>Dependencia de motores:</strong> bajo la hipótesis de 2 motores inoperativos solo el ${fmtNum(b2.interior_talamanca_gt400m_pct, 2)}% alcanza Talamanca interior (≥400 m), pero si el avión conservó <strong>3 motores operativos</strong> sube a <strong>${fmtNum(b3.interior_talamanca_gt400m_pct, 2)}%</strong> interior (${fmtNum(b3.all_land_gt400m_pct, 2)}% en todo terreno ≥400 m).</li>
          <li><strong>Si se asigna 0% de peso a los hallazgos del mar (S7):</strong> el posterior terrestre se concentra entre Sixaola, Valle La Estrella y Fila de Matama (elevación media ${fmtNum(s7.mean_depth_or_elev_m, 0)} m), coherente con el área donde se enfocaron las +34 expediciones en tierra.</li>
          <li><strong>Tensiones abiertas:</strong> los testimonios formales de Sixaola y Penshurst (10:00–11:00 a.m.) se superponen en horario con los vuelos SAR USAF de <strong>C-130 y SC-54D Rescuemaster</strong> (célula C-54 idéntica), mientras en el mar sigue documentado el pasaporte #13.176 de Pereyra en el <em>USS Dodge County</em>. Lo que aporta este trabajo es mostrar que la alternativa marítima profunda (400–1.800 m) <strong>todavía no fue barrida</strong>.</li>
        `
        : `
          <li><strong>Engine-state dependence:</strong> under the 2-engine-out hypothesis only ${fmtNum(b2.interior_talamanca_gt400m_pct, 2)}% reaches interior Talamanca (≥400 m), but if <strong>3 engines remained operative</strong> that rises to <strong>${fmtNum(b3.interior_talamanca_gt400m_pct, 2)}%</strong> interior (${fmtNum(b3.all_land_gt400m_pct, 2)}% total ≥400 m terrain).</li>
          <li><strong>If 0% weight is assigned to sea recoveries (S7):</strong> terrestrial probability clusters across Sixaola, Valle La Estrella, and Fila de Matama (${fmtNum(s7.mean_depth_or_elev_m, 0)} m mean elevation), matching the region searched by 34+ ground expeditions.</li>
          <li><strong>Open tensions:</strong> formal Sixaola and Penshurst witness statements (10:00–11:00 a.m.) overlap directly with low-level USAF <strong>C-130 and SC-54D Rescuemaster</strong> SAR sorties (identical C-54 airframe), while Cadet Pereyra's passport #13,176 remains logged aboard <em>USS Dodge County</em>. What this study adds is showing that the deep-water maritime alternative (400–1,800 m) has <strong>never been scanned</strong>.</li>
        `;
    }

    const m = state.data.meta;
    document.getElementById("kpi-m5").textContent = `${fmtNum(m.mike5_offset_km, 1)} km`;
    document.getElementById("kpi-m5-sub").textContent = state.lang === "es"
      ? `${fmtNum(m.mike5_offset_nm, 2)} MN al SE en cartas FLIP 1965 vs. Panorama 1968`
      : `${fmtNum(m.mike5_offset_nm, 2)} NM SE on 1965 FLIP charts vs. 1968 Panorama`;
    document.getElementById("kpi-missed").textContent = `${fmtNum(m.total_missed_pct, 1)}%`;
    document.getElementById("kpi-missed-sub").textContent = state.data.expeditions.length
      ? (state.lang === "es"
          ? `El ${fmtNum(m.exp_pct_lt200m, 0)}% de 2015–2018 operó en plataforma <200 m`
          : `${fmtNum(m.exp_pct_lt200m, 0)}% of 2015–2018 sonar stayed on <200 m shelf`)
      : (state.lang === "es"
          ? "Sin polígonos de sonar cargados en este corte"
          : "No sonar polygons loaded in this bundle");
    document.getElementById("kpi-deep").textContent = `${fmtNum(m.deep_gt200m_pct, 1)}%`;
    document.getElementById("kpi-top3").textContent = `${fmtNum(m.top3_priority_pct, 1)}%`;

    const layerOrder = ["mike_real", "mike_myth", "isobaths", "expeditions", "recoveries", "plumes", "drifters", "heatmap", "priority", "witnesses"];
    const ll = document.getElementById("layer-list");
    ll.innerHTML = layerOrder.map((k) => `
      <label class="layer-item">
        <input type="checkbox" data-layer="${k}" ${state.layerVisible[k] ? "checked" : ""} />
        <span>${t.layers[k]}</span>
      </label>
    `).join("");
    ll.querySelectorAll("input[data-layer]").forEach((cb) => {
      cb.addEventListener("change", () => {
        state.layerVisible[cb.dataset.layer] = cb.checked;
        syncLayerVisibility();
      });
    });

    const sp = document.getElementById("scenario-pills");
    sp.innerHTML = state.data.sensitivity.map((s) => `
      <button type="button" class="scen-pill ${s.key === "S7" ? "land-pill" : ""} ${s.key === state.activeScenario ? "active" : ""}" data-scen="${s.key}">
        ${t.scenarios[s.key].short}
      </button>
    `).join("");
    sp.querySelectorAll(".scen-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.layerVisible.heatmap = true;
        if (btn.dataset.scen === "S7") state.layerVisible.witnesses = true;
        setScenario(btn.dataset.scen);
        syncLayerVisibility();
      });
    });

    document.getElementById("limits-list").innerHTML = t.limits.map((x) => `<li>${x}</li>`).join("");
    document.getElementById("preset-caption").textContent = getPresetCaption(state.activePreset);

    refreshPboxTags();
    refreshPlayButton();
    if (state.lastInspectLatLng) {
      updateInspectorAt(state.lastInspectLatLng[0], state.lastInspectLatLng[1]);
    }
    renderScenarioMetrics();
    renderTimeline();
    renderElevationProfile();
    renderMCOutcomes();
    renderDepthHistogram();
    renderDriftValidation();
    renderExpeditionTable();
    renderPriorityCards();
    renderSensitivityBars();
    updateDrifterFrame(state.drifterHour);
  }

  function wireStaticListeners() {
    document.querySelectorAll(".lang-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.lang = btn.dataset.lang;
        document.querySelectorAll(".lang-btn").forEach((b) => b.classList.toggle("active", b === btn));
        renderControlsAndCopy();
      });
    });

    document.querySelectorAll(".preset-btn").forEach((btn) => {
      btn.addEventListener("click", () => applyPreset(btn.dataset.preset));
    });

    document.querySelectorAll(".base-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const next = btn.dataset.base;
        if (!state.map || next === state.basemap) return;
        state.map.removeLayer(state.basemaps[state.basemap]);
        state.basemaps[next].addTo(state.map);
        state.basemap = next;
        document.querySelectorAll(".base-btn").forEach((b) => b.classList.toggle("active", b === btn));
      });
    });

    const pToggle = document.getElementById("panel-toggle");
    const pBody = document.getElementById("panel-body");
    if (window.innerWidth <= 720) {
      pBody.classList.add("collapsed");
      pToggle.setAttribute("aria-expanded", "false");
    }
    pToggle.addEventListener("click", () => {
      const collapsed = pBody.classList.toggle("collapsed");
      pToggle.setAttribute("aria-expanded", collapsed ? "false" : "true");
    });

    document.getElementById("btn-drifter-play").addEventListener("click", toggleDrifterPlayback);
    document.getElementById("btn-drifter-125").addEventListener("click", () => {
      stopDrifterPlayback();
      updateDrifterFrame(125);
    });
    document.getElementById("drifter-slider").addEventListener("input", (e) => {
      stopDrifterPlayback();
      updateDrifterFrame(Number(e.target.value));
    });

    document.querySelectorAll(".tz-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.activeTz = btn.dataset.tz;
        document.querySelectorAll(".tz-btn").forEach((b) => b.classList.toggle("active", b === btn));
        renderTimeline();
      });
    });

    document.querySelectorAll(".reg-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.activeRegime = btn.dataset.regime;
        document.querySelectorAll(".reg-btn").forEach((b) => b.classList.toggle("active", b === btn));
        renderDriftValidation();
      });
    });

    document.getElementById("btn-jump-s7").addEventListener("click", () => {
      applyPreset("land");
      document.getElementById("mapa").scrollIntoView({ behavior: "smooth" });
    });
  }

  async function boot() {
    try {
      const resp = await fetch("data/tc48_web.json");
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      state.data = await resp.json();
      state.inspector = buildInspector(state.data.inspector_grid);
    } catch (err) {
      const cap = document.getElementById("preset-caption");
      if (cap) cap.textContent = `Error cargando data/tc48_web.json (${err.message}). Servir mediante HTTP local o GitHub Pages.`;
      console.error(err);
      return;
    }

    // Render all non-map UI first so degraded/offline Leaflet CDN NEVER blanks data sections!
    wireStaticListeners();
    renderControlsAndCopy();
    try {
      initMap();
    } catch (mapErr) {
      console.error("Map init error:", mapErr);
    }
    applyPreset("priority");
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
