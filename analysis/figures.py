"""Six publication-grade Vetamore-style forensic plates for TC-48 (1965) — 100% data-driven."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import font_manager, rcParams
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Polygon as MplPolygon, Rectangle
from shapely.geometry import MultiPolygon, Polygon, box as shapely_box

from analysis.coverage import ExpeditionBox
from analysis.drift import DriftInversionResult, OceanCurrentField, load_recovery_anchors
from analysis.fetch import DATA, FIGURES, TC48_2017_DRIFTER_IDS
from analysis.geomag import M_TO_FT, MS_TO_KT, geodesic_line
from analysis.kinematics import (
    BOCAS,
    CHIRRIPO,
    DEBRIS_A0,
    DEBRIS_A1,
    EL_COCO,
    ESCUDO,
    HOWARD,
    LIMON,
    M5_MYTH,
    M5_REAL,
    MATAMA,
    SIXAOLA,
    TABOGA,
    semaphore_radar_cutoff,
)
from analysis.synthesis import BayesianResult
from analysis.terrain import ElevationGrid, load_ncei_multibeam
from analysis.weather import ERA5Field, NCEPUpperAir

# Vetamore editorial palette
INK = "#102b3d"
SEA = "#006961"
MUTE = "#466173"
PAPER = "#f8f6ef"
RULE = "#c9d2cc"
RED = "#af4230"
NAVY = "#0a2233"
NAVY_AX = "#0e2b40"
NAVY_GRID = "#1e425c"
WHITE = "#f4f5ec"
GREY = "#b4c9d2"
AQUA = "#66e4cd"
ORANGE = "#ffa374"
GOLD = "#f2dc69"
VIOLET = "#d58cff"

_AVAIL = {f.name for f in font_manager.fontManager.ttflist}
FACE = "Avenir Next" if "Avenir Next" in _AVAIL else "DejaVu Sans"
SER = "Georgia" if "Georgia" in _AVAIL else "DejaVu Serif"
MONO = "Menlo" if "Menlo" in _AVAIL else "DejaVu Sans Mono"

rcParams.update(
    {
        "font.family": FACE,
        "savefig.dpi": 180,
        "figure.dpi": 100,
        "axes.unicode_minus": True,
        "axes.titlesize": 13,
    }
)


def _es(val: float, decimals: int = 1, signed: bool = False) -> str:
    q = Decimal("1") if decimals == 0 else Decimal(f"1e-{decimals}")
    d = Decimal(f"{float(val):.12f}").quantize(q, rounding=ROUND_HALF_UP)
    if d == 0:
        d = Decimal(0).quantize(q)
    fmt = f"{{:{'+' if signed else ''},.{decimals}f}}"
    return fmt.format(d).replace(",", "X").replace(".", ",").replace("X", ".")


def _txt(fig, x, y, text, size=12, color=INK, fam=FACE, weight="normal", ha="left", va="center", **kw):
    return fig.text(x, y, text, fontsize=size, color=color, fontfamily=fam, fontweight=weight, ha=ha, va=va, **kw)


def _rule(fig, x1, y1, x2, y2, color=RULE, lw=0.8):
    fig.add_artist(Line2D([x1, x2], [y1, y2], linewidth=lw, color=color, transform=fig.transFigure))


def _page(idx: int, kicker: str, title: str, subtitle: str, dark: bool = False, title_size: float = 21.0):
    fig = plt.figure(figsize=(13.0, 8.4), facecolor=NAVY if dark else PAPER)
    fc, ac, mc = (WHITE, AQUA, GREY) if dark else (INK, SEA, MUTE)
    _txt(fig, 0.048, 0.946, f"AVIÓN TC-48 (1965)   /   {kicker}", 10.5, ac, MONO)
    _txt(fig, 0.952, 0.946, f"0{idx}   /   06", 10.5, ac, MONO, ha="right")
    _txt(fig, 0.047, 0.882, title, title_size, fc, SER)
    _txt(fig, 0.048, 0.828, subtitle, 11.2, mc)
    return fig


def _finish(fig, filename: str, credit: str, dark: bool = False):
    FIGURES.mkdir(parents=True, exist_ok=True)
    _rule(fig, 0.048, 0.072, 0.952, 0.072, "#2f4e63" if dark else RULE)
    _txt(fig, 0.048, 0.038, credit, 9.1, GREY if dark else MUTE)
    out = FIGURES / filename
    fig.savefig(out, metadata={"Title": filename, "Author": "TC-48 Forensic Reconstruction"})
    plt.close(fig)
    return out


def _draw_land(ax, land_geom, fc="#193b4f", ec="#4f7c96", lw=0.75, zorder=2):
    geoms = list(land_geom.geoms) if isinstance(land_geom, MultiPolygon) else [land_geom]
    for g in geoms:
        if isinstance(g, Polygon):
            coords = np.asarray(g.exterior.coords)
            ax.add_patch(MplPolygon(coords, closed=True, facecolor=fc, edgecolor=ec, linewidth=lw, zorder=zorder))


def _style_map_ax(ax, dark: bool = True):
    ax.set_facecolor(NAVY_AX if dark else "#dde8ec")
    ec = "#2b4d63" if dark else "#9ab0bc"
    tc = GREY if dark else MUTE
    for sp in ax.spines.values():
        sp.set_edgecolor(ec)
        sp.set_linewidth(0.8)
    ax.tick_params(colors=tc, labelsize=8.5, length=3)
    ax.grid(True, color=NAVY_GRID if dark else "#c3d5de", lw=0.5, ls="--", alpha=0.65, zorder=0)
    ax.set_aspect(1.0 / np.cos(np.radians(9.5)))


def _fmt_lat_lon(ax):
    ax.xaxis.set_major_formatter(lambda x, _: f"{abs(x):.1f}°W")
    ax.yaxis.set_major_formatter(lambda y, _: f"{y:.1f}°N")


# ---------------------------------------------------------------------------
# PLATE 01: The 70.5 km Mike-5 Myth vs Real 1965 FLIP Mike Route + Debris A1/A0
# ---------------------------------------------------------------------------
def plate_01_mike5(mike_df: pd.DataFrame, etopo: ElevationGrid, land_geom) -> Path:
    real_r = mike_df.iloc[0]
    myth_r = mike_df.iloc[1]
    off_nm = float(myth_r["offset_from_flip_nm"])
    off_km = off_nm * 1.852

    fig = _page(
        1,
        "NAVEGACIÓN   /   CARTAS FLIP 1962–1965",
        f"El error de {_es(off_km, 1)} km en Mike 5 y el eje real de los restos",
        "Las cartas USAF/USN FLIP sitúan Mike 5 en 09°16'N 81°00'W. Los restos del 7/11 caen a ≤2,1 MN de esa aerovía real.",
        dark=True,
    )

    ax = fig.add_axes([0.052, 0.145, 0.525, 0.625])
    _style_map_ax(ax, dark=True)

    la_m = (etopo.lats >= 8.4) & (etopo.lats <= 10.45)
    lo_m = (etopo.lons >= -83.55) & (etopo.lons <= -79.35)
    z_sub = np.where(etopo.z[np.ix_(la_m, lo_m)] < 0, etopo.z[np.ix_(la_m, lo_m)], np.nan)
    ax.imshow(
        z_sub,
        extent=[etopo.lons[lo_m][0], etopo.lons[lo_m][-1], etopo.lats[la_m][0], etopo.lats[la_m][-1]],
        origin="lower",
        cmap=LinearSegmentedColormap.from_list("bathy_d", ["#061624", "#0c283d", "#15445e", "#22687e"]),
        vmin=-3000,
        vmax=0,
        alpha=0.88,
        zorder=1,
    )
    _draw_land(ax, land_geom, fc="#1b3a4b", ec="#5c8ea6", lw=0.8, zorder=2)

    la1, lo1 = geodesic_line(*TABOGA, *M5_REAL, 80)
    la2, lo2 = geodesic_line(*M5_REAL, *LIMON, 100)
    ax.plot(lo1, la1, color=AQUA, lw=2.3, zorder=5, label="MIKE ROUTE real 1965 (TBG → 09°16'N 81°00'W → MRLM)")
    ax.plot(lo2, la2, color=AQUA, lw=2.3, zorder=5)

    lam1, lom1 = geodesic_line(*HOWARD, *M5_MYTH, 80)
    lam2, lom2 = geodesic_line(*M5_MYTH, *LIMON, 80)
    ax.plot(lom1, lam1, color=ORANGE, lw=1.6, ls="--", alpha=0.85, zorder=4, label="Ruta con Mike 5 erróneo (Panorama 1968: 09°40'N 81°30'W)")
    ax.plot(lom2, lam2, color=ORANGE, lw=1.6, ls="--", alpha=0.85, zorder=4)

    ax.annotate(
        "",
        xy=(M5_MYTH[1], M5_MYTH[0]),
        xytext=(M5_REAL[1], M5_REAL[0]),
        arrowprops={"arrowstyle": "<->", "color": GOLD, "lw": 1.3, "ls": ":"},
        zorder=6,
    )
    ax.text(-81.24, 9.61, f"{_es(off_nm, 1)} MN\n({_es(off_km, 1)} km)", color=GOLD, fontsize=8.0, fontweight="bold", ha="left", zorder=8)

    ax.scatter([HOWARD[1]], [HOWARD[0]], s=46, c=WHITE, marker="^", zorder=7)
    ax.annotate(
        "Howard AFB\n(11:49Z)",
        xy=(HOWARD[1], HOWARD[0]),
        xytext=(HOWARD[1] - 0.14, HOWARD[0] - 0.25),
        color=WHITE,
        fontsize=7.9,
        ha="right",
        va="top",
        arrowprops={"arrowstyle": "-", "color": GREY, "lw": 0.7},
        zorder=8,
    )

    ax.scatter([M5_REAL[1]], [M5_REAL[0]], s=80, c=AQUA, edgecolor=NAVY, lw=1.2, zorder=8)
    ax.annotate("M-5 REAL (FLIP 1965)\n09°16'N 81°00'W", xy=(M5_REAL[1], M5_REAL[0]), xytext=(M5_REAL[1] + 0.08, M5_REAL[0] - 0.30),
                color=AQUA, fontsize=8.0, fontweight="bold", ha="left", arrowprops={"arrowstyle": "-", "color": AQUA, "lw": 0.9}, zorder=8)

    ax.scatter([M5_MYTH[1]], [M5_MYTH[0]], s=70, c=ORANGE, marker="X", edgecolor=NAVY, lw=0.8, zorder=8)
    ax.text(M5_MYTH[1] + 0.08, M5_MYTH[0] + 0.14, "M-5 mito (1968)\n09°40'N 81°30'W", color=ORANGE, fontsize=7.9, zorder=8)

    rad = semaphore_radar_cutoff()
    ax.scatter([rad["lon_110nm"]], [rad["lat_110nm"]], s=55, c=GOLD, marker="s", edgecolor=NAVY, lw=0.9, zorder=8)
    ax.annotate("Corte radar\n110 MN TBG", xy=(rad["lon_110nm"], rad["lat_110nm"]), xytext=(rad["lon_110nm"] - 0.08, rad["lat_110nm"] - 0.24),
                color=GOLD, fontsize=7.5, ha="right", arrowprops={"arrowstyle": "-", "color": GOLD, "lw": 0.8}, zorder=8)

    ax.scatter([DEBRIS_A1[1], DEBRIS_A0[1]], [DEBRIS_A1[0], DEBRIS_A0[0]], s=78, c="#ff5252", marker="D", edgecolor=WHITE, lw=1.0, zorder=9, label="Restos aéreos 7/11 (JT Report A1 y A0)")
    ax.annotate(
        f"A1 (09°45'N 82°20'W)\n{_es(float(real_r['debris_A1_crosstrack_nm']), 2, True)} MN del eje real",
        xy=(DEBRIS_A1[1], DEBRIS_A1[0]),
        xytext=(DEBRIS_A1[1] - 0.04, DEBRIS_A1[0] + 0.35),
        color="#ff8a80",
        fontsize=7.7,
        fontweight="bold",
        ha="center",
        arrowprops={"arrowstyle": "-", "color": "#ff8a80", "lw": 1.0},
        zorder=9,
    )
    ax.annotate(
        f"A0 (09°31'N 81°50'W)\n{_es(float(real_r['debris_A0_crosstrack_nm']), 2, True)} MN del eje real",
        xy=(DEBRIS_A0[1], DEBRIS_A0[0]),
        xytext=(DEBRIS_A0[1] + 0.14, DEBRIS_A0[0] + 0.44),
        color="#ff8a80",
        fontsize=7.7,
        fontweight="bold",
        ha="center",
        arrowprops={"arrowstyle": "-", "color": "#ff8a80", "lw": 1.0},
        zorder=9,
    )

    ax.scatter([LIMON[1], BOCAS[1], ESCUDO[1]], [LIMON[0], BOCAS[0], ESCUDO[0]], s=38, c=WHITE, edgecolor=NAVY, lw=0.8, zorder=7)
    ax.text(LIMON[1] - 0.06, LIMON[0] - 0.15, "Puerto Limón\n(TIKY 380 kHz)", color=WHITE, fontsize=7.9, ha="center", zorder=8)
    ax.text(BOCAS[1] - 0.04, BOCAS[0] - 0.14, "Bocas del Toro", color=GREY, fontsize=7.7, ha="center", zorder=8)
    ax.text(ESCUDO[1] + 0.02, ESCUDO[0] - 0.13, "Escudo de\nVeraguas", color=GREY, fontsize=7.5, ha="center", zorder=8)

    ax.set_xlim(-83.48, -79.42)
    ax.set_ylim(8.48, 10.35)
    _fmt_lat_lon(ax)
    ax.legend(loc="lower left", frameon=True, facecolor=NAVY, edgecolor=NAVY_GRID, labelcolor=WHITE, fontsize=7.7)

    # Right: 4-metric Cleveland verification panel
    ax2 = fig.add_axes([0.705, 0.225, 0.245, 0.525])
    ax2.set_facecolor(NAVY)
    for sp in ("top", "right", "left"):
        ax2.spines[sp].set_visible(False)
    ax2.spines["bottom"].set_color(NAVY_GRID)

    metrics = [
        ("Error carta FLIP\nTBG→M-5 (90 MN)", abs(real_r["dist_taboga_nm"] - 90.0), abs(myth_r["dist_taboga_nm"] - 90.0), "MN"),
        ("Error carta FLIP\nM-5→Limón (127 MN)", abs(real_r["dist_to_limon_nm"] - 127.0), abs(myth_r["dist_to_limon_nm"] - 127.0), "MN"),
        ("Desvío lateral A0\n(09°31'N 81°50'W)", abs(real_r["debris_A0_crosstrack_nm"]), abs(myth_r["debris_A0_crosstrack_nm"]), "MN"),
        ("Exceso vel. T-43\nen ascenso (>165 kt)", max(real_r["t43_34min_avg_gs_kt"] - 165.0, 0.0), myth_r["t43_34min_avg_gs_kt"] - 165.0, "kt"),
    ]
    ys = np.arange(len(metrics))[::-1]
    ax2.set_title("Verificación geodésica e histórica", color=WHITE, loc="left", fontsize=11.0, fontweight="bold", pad=12)
    for y, (lbl, v_real, v_myth, unit) in zip(ys, metrics):
        ax2.plot([v_real, v_myth], [y, y], color="#4c6b80", lw=2.0, zorder=2)
        ax2.scatter([v_real], [y], s=82, color=AQUA, zorder=4)
        ax2.scatter([v_myth], [y], s=75, color=ORANGE, marker="D", zorder=4)
        ax2.text(v_real, y + 0.24, f"{_es(v_real, 2)} {unit}", color=AQUA, fontsize=8.1, fontweight="bold", ha="left")
        if (v_myth - v_real) < 16:
            ax2.text(v_myth + 2.2, y, f"{_es(v_myth, 1)} {unit}", color=ORANGE, fontsize=8.1, fontweight="bold", ha="left", va="center")
        else:
            ax2.text(v_myth, y + 0.24, f"{_es(v_myth, 1)} {unit}", color=ORANGE, fontsize=8.1, fontweight="bold", ha="right")
        ax2.text(-1.8, y, lbl, color=GREY, fontsize=7.9, ha="right", va="center")

    ax2.set_yticks([])
    ax2.set_xlim(0, 56)
    ax2.set_ylim(-0.65, len(metrics) - 0.3)
    ax2.tick_params(axis="x", colors=GREY, labelsize=8.2)
    ax2.grid(axis="x", color=NAVY_GRID, lw=0.6)
    ax2.set_xlabel("Discrepancia respecto de carta FLIP / física", color=GREY, fontsize=8.1, labelpad=6)

    leg_elems = [
        Line2D([0], [0], marker="o", color="none", markerfacecolor=AQUA, markersize=7.5, label="M-5 real (09°16'N 81°00'W)"),
        Line2D([0], [0], marker="D", color="none", markerfacecolor=ORANGE, markersize=6.8, label="M-5 mito 1968 (09°40'N 81°30'W)"),
    ]
    ax2.legend(handles=leg_elems, loc="lower right", frameon=False, labelcolor=WHITE, fontsize=7.8)

    _txt(
        fig,
        0.595,
        0.118,
        f"Declinación IGRF-14 (3/11/1965): +2,82°E (Howard) a +4,28°E (Limón).\n"
        f"M-5 real reproduce {_es(real_r['bearing_to_limon_mag_deg'], 1)}°M y {_es(real_r['dist_to_limon_nm'], 1)} MN vs. 285°M y 127 MN (FLIP 1965).",
        8.1,
        GREY,
    )
    return _finish(
        fig,
        "01-mike5-airway-audit.png",
        "Fuentes: Cartas USAF/USN FLIP 1962 y 1965 • Bitácora USS John R. Pierce (5/11/1965) • Reporte JT (1966) • IGRF-14 • ETOPO 2022.",
        dark=True,
    )


# ---------------------------------------------------------------------------
# PLATE 02: Unified Zulu Timeline + C-54G Descent vs Talamanca (BOTH >=400m metrics!)
# ---------------------------------------------------------------------------
def plate_02_timeline_kinematics(flight_outcomes: pd.DataFrame, etopo: ElevationGrid) -> Path:
    fig = _page(
        2,
        "CRONOLOGÍA ZULÚ Y AERODINÁMICA   /   AN 01-40NU-1",
        "76 minutos en Zulú: radio, descenso forzado y la pared de Talamanca",
        "Al unificar Panamá (UTC−5) y Costa Rica (UTC−6) el despegue fue 11:49Z. Con 2 motores fuera el C-54G no supera la cordillera.",
        dark=False,
    )

    # Top panel: Unified Zulu timeline read directly from data/archive_timeline.csv
    tl = pd.read_csv(DATA / "archive_timeline.csv")
    tl_ts = pd.to_datetime(tl["utc"], utc=True)
    tl["hr"] = tl_ts.dt.hour + tl_ts.dt.minute / 60.0
    tl_map = {str(r["utc"]): float(r["hr"]) for _, r in tl.iterrows()}

    ax_t = fig.add_axes([0.06, 0.565, 0.89, 0.21])
    ax_t.set_facecolor(PAPER)
    for sp in ("top", "right", "left"):
        ax_t.spines[sp].set_visible(False)
    ax_t.spines["bottom"].set_color(RULE)
    ax_t.axhline(0.0, color=INK, lw=1.8, zorder=2)

    events = [
        (tl_map["1965-11-03T11:43:00Z"], "11:43Z", "Despegue T-43\n(06:43 PAN)", 0.72, MUTE),
        (tl_map["1965-11-03T11:49:00Z"], "11:49Z", "Despegue TC-48\n(06:49 PAN / 05:49 CR)", -0.78, INK),
        (tl_map["1965-11-03T12:15:00Z"], "12:15Z", "6.500 ft · est. M-5\n12:32Z (5619 kHz)", 0.72, MUTE),
        (tl_map["1965-11-03T12:27:00Z"], "12:27Z", "Paso por M-5\n(David Tower)", -0.78, SEA),
        (tl_map["1965-11-03T12:36:00Z"], "12:36Z", "MAYDAY Motor #3\nCorte radar 110 MN", 0.78, RED),
        (tl_map["1965-11-03T12:45:00Z"], "12:45Z", "VHF Protti (LACSA 616)\n75 MN Limón · ETA 13:10Z", -0.82, RED),
        (tl_map["1965-11-03T12:50:00Z"], "12:50Z", "Alerta Bomberos\nPuerto Limón", 0.68, "#b06d1a"),
        (tl_map["1965-11-03T13:05:00Z"], "13:05Z", "Última llamada a ciegas\nBocas · reestima 13:20Z", -0.82, RED),
        (tl_map["1965-11-03T13:20:00Z"], "13:20Z", "Vence ETA\nPuerto Limón", 0.68, INK),
    ]
    for hr, zlbl, desc, yoff, col in events:
        ax_t.plot([hr, hr], [0.0, yoff * 0.76], color=col, lw=1.1, zorder=3)
        ax_t.scatter([hr], [0.0], s=58, color=col, edgecolor=PAPER, lw=1.0, zorder=4)
        va = "bottom" if yoff > 0 else "top"
        ax_t.text(hr, yoff * 0.80, f"{zlbl}\n{desc}", color=col, fontsize=7.6, ha="center", va=va, fontweight="bold" if col == RED else "normal")

    ax_t.set_xlim(11.62, 13.45)
    ax_t.set_ylim(-1.42, 1.38)
    ax_t.set_yticks([])
    ticks = [11.75, 12.0, 12.25, 12.5, 12.75, 13.0, 13.25]
    ax_t.set_xticks(ticks)
    ax_t.set_xticklabels([f"{int(t):02d}:{int(round((t%1)*60)):02d}Z" for t in ticks], fontsize=8.4, color=MUTE)
    ax_t.set_title("Cronología unificada en tiempo Zulú (resuelve el histórico corrimiento de 1 hora entre Panamá y Costa Rica)", loc="left", color=INK, fontsize=10.6, fontweight="bold", pad=4)

    # Bottom-left: Vertical Terrain vs C-54G Descent Profile
    ax_p = fig.add_axes([0.062, 0.135, 0.495, 0.365])
    ax_p.set_facecolor("#fbfaf5")
    for sp in ("top", "right"):
        ax_p.spines[sp].set_visible(False)
    ax_p.spines["left"].set_color(RULE)
    ax_p.spines["bottom"].set_color(RULE)

    seg1_d, _, _, seg1_z = etopo.profile(*M5_REAL, *SIXAOLA, n=160)
    seg2_d, _, _, seg2_z = etopo.profile(*SIXAOLA, *MATAMA, n=80)
    seg3_d, _, _, seg3_z = etopo.profile(*MATAMA, *EL_COCO, n=120)
    d_all = np.concatenate([seg1_d, seg1_d[-1] + seg2_d[1:], seg1_d[-1] + seg2_d[-1] + seg3_d[1:]])
    z_ft = np.concatenate([seg1_z, seg2_z[1:], seg3_z[1:]]) * M_TO_FT

    ax_p.fill_between(d_all, 0, np.maximum(z_ft, 0), color="#6e7f70", alpha=0.85, zorder=2, label="Relieve real ETOPO 2022 (Talamanca)")
    ax_p.fill_between(d_all, -600, np.minimum(z_ft, 0).clip(-600, 0), color="#92b9c7", alpha=0.6, zorder=1)
    ax_p.axhline(0, color=SEA, lw=1.0, zorder=3)

    d_start = 20.0
    d_eval = np.linspace(d_start, d_all[-1], 250)
    t_min_2eng = (d_eval - d_start) / (146.0 / 60.0)
    alt_2eng_lo = 6500.0 - 220.0 * t_min_2eng
    alt_2eng_hi = 6500.0 - 155.0 * t_min_2eng
    ax_p.fill_between(d_eval, np.maximum(alt_2eng_lo, 0), np.maximum(alt_2eng_hi, 0), color=RED, alpha=0.22, zorder=4)
    ax_p.plot(d_eval, np.maximum(0.5 * (alt_2eng_lo + alt_2eng_hi), 0), color=RED, lw=2.2, zorder=5, label="Descenso forzado 2 motores (155–220 fpm · 69.700 lb)")
    ax_p.plot([d_start, d_all[-1]], [6500.0, 6500.0], color=SEA, lw=1.8, ls="--", zorder=5, label="Vuelo nivelado 3 motores (1 motor en bandera)")

    d_six = seg1_d[-1]
    d_mat = d_six + seg2_d[-1]
    d_sjo = d_all[-1]
    ax_p.axvline(d_six, color=MUTE, lw=0.8, ls=":")
    ax_p.text(d_six - 2, 10200, "Costa\nSixaola", color=MUTE, fontsize=7.6, ha="right")
    matama_etopo_ft = float(etopo.sample(*MATAMA)) * M_TO_FT
    ax_p.text(d_mat, 7600, f"Fila Matama\n(~{_es(matama_etopo_ft, 0)} ft ETOPO)", color=INK, fontsize=7.6, fontweight="bold", ha="center")
    ax_p.annotate("El Coco\n(3.021 ft)", xy=(d_sjo, 3021), xytext=(d_sjo - 12, 8300),
                  color=INK, fontsize=7.6, ha="center", arrowprops={"arrowstyle": "->", "color": INK, "lw": 0.9})
    ax_p.text(d_start + 3, 7000, "12:36Z\n6.500 ft", color=RED, fontsize=7.8, fontweight="bold")
    ax_p.annotate("Impacto al mar antes\nde la cordillera", xy=(88, 1200), xytext=(24, 1450),
                  color=RED, fontsize=7.8, fontweight="bold", arrowprops={"arrowstyle": "->", "color": RED, "lw": 1.1})

    ax_p.set_xlim(0, d_all[-1])
    ax_p.set_ylim(-500, 11800)
    ax_p.set_xlabel("Distancia desde MIKE 5 real (09°16'N 81°00'W) hacia Costa Rica [millas náuticas]", color=MUTE, fontsize=8.6)
    ax_p.set_ylabel("Altitud / Elevación [pies]", color=MUTE, fontsize=8.6)
    ax_p.tick_params(colors=MUTE, labelsize=8.2)
    ax_p.grid(True, color="#e1e6e0", lw=0.5)
    ax_p.legend(loc="upper right", frameon=True, facecolor=PAPER, edgecolor=RULE, fontsize=7.4)

    # Bottom-right: Aerodynamic outcome bars read directly from flight_branch_outcomes.csv
    ax_b = fig.add_axes([0.695, 0.165, 0.255, 0.315])
    ax_b.set_facecolor(PAPER)
    for sp in ("top", "right"):
        ax_b.spines[sp].set_visible(False)
    ax_b.spines["left"].set_color(RULE)
    ax_b.spines["bottom"].set_color(RULE)

    ys = np.arange(len(flight_outcomes))[::-1]
    sea_v = flight_outcomes["sea_impact_pct"].to_numpy()
    low_v = (flight_outcomes["coastal_lowland_lt400m_pct"] + flight_outcomes["limon_arrival_pct"]).to_numpy()
    mtn_v = flight_outcomes["all_land_gt400m_pct"].to_numpy()
    int_v = flight_outcomes["interior_talamanca_gt400m_pct"].to_numpy()

    h = 0.50
    ax_b.barh(ys, sea_v, height=h, color=SEA, label="Mar Caribe")
    ax_b.barh(ys, low_v, left=sea_v, height=h, color="#c8b88a", label="Llanura / Limón")
    ax_b.barh(ys, mtn_v, left=sea_v + low_v, height=h, color=RED, label="Relieve ≥400 m")

    for y, sp, mp, ip in zip(ys, sea_v, mtn_v, int_v):
        if sp > 22:
            ax_b.text(sp * 0.5, y, f"{_es(sp, 1)}%", color=WHITE, fontsize=7.7, fontweight="bold", ha="center", va="center")
        ax_b.text(102.0, y, f"≥400m: {_es(mp, 1)}%\n(int.: {_es(ip, 1)}%)", color=RED if mp < 5 else INK, fontsize=7.0, fontweight="bold", va="center")

    short_b = ["Albrook temp.\n(12:36–12:55Z)", "2 motores fuera\n(Protti + B.S.55)", "3 motores\n(solo #3 bandera)"]
    ax_b.set_yticks(ys)
    ax_b.set_yticklabels(short_b, fontsize=7.5, color=INK)
    ax_b.set_xlim(0, 142)
    ax_b.set_xticks([0, 25, 50, 75, 100])
    ax_b.set_xticklabels(["0%", "25%", "50%", "75%", "100%"], fontsize=7.8, color=MUTE)
    ax_b.set_title("Monte Carlo C-54G (12.000 vuelos)", loc="left", color=INK, fontsize=9.8, fontweight="bold", pad=16)
    ax_b.legend(loc="lower left", bbox_to_anchor=(-0.05, 1.00), ncol=3, frameon=False, fontsize=6.8, columnspacing=0.6, handletextpad=0.3)

    return _finish(
        fig,
        "02-timeline-vhf-kinematics.png",
        "Fuentes: Orden OC65-58A • Télex 031153/031430 • Declaración Á. Protti • Manual C-54G AN 01-40NU-1 • ETOPO 2022. int. = Talamanca interior (≤83,1°W, ≥400 m).",
        dark=False,
    )


# ---------------------------------------------------------------------------
# PLATE 03: Real Nov 3-10, 1965 Storm + Dynamic NOAA Drifter Count + 3 2017 Drifters
# ---------------------------------------------------------------------------
def plate_03_weather_drifters(
    era5: ERA5Field,
    ncep: NCEPUpperAir,
    df6: pd.DataFrame,
    df1: pd.DataFrame,
    bench_df: pd.DataFrame,
    drifter_summary: pd.DataFrame,
    land_geom,
) -> Path:
    ds = drifter_summary.iloc[0]
    n_tot = int(ds["caribbean_drifters_total"])
    n_hist = int(ds["historical_drifters_excl_tc48"])
    n_tc = int(ds["tc48_2017_drifters"])

    fig = _page(
        3,
        "METEOROLOGÍA 1965 Y OCEANOGRAFÍA NOAA",
        "La tormenta real del 3 de noviembre y los 3 derivadores inéditos de 2017",
        "ERA5/NCEP confirman lluvia intensa y viento ENE en altura. En NOAA AOML figuran los 3 derivadores lanzados por Fundación TC48.",
        dark=True,
    )

    ax_w = fig.add_axes([0.062, 0.44, 0.305, 0.315])
    ax_w.set_facecolor(NAVY_AX)
    for sp in ("top", "right"):
        ax_w.spines[sp].set_visible(False)
    ax_w.spines["left"].set_color(NAVY_GRID)
    ax_w.spines["bottom"].set_color(NAVY_GRID)

    rain_hr = era5.precip_mm[1:5, :168].mean(axis=0)
    u10_m = era5.u10[1:5, :168].mean(axis=0)
    v10_m = era5.v10[1:5, :168].mean(axis=0)
    spd10_kt = np.hypot(u10_m, v10_m) * MS_TO_KT
    days = era5.hours[:168] / 24.0

    ax_w.bar(days, rain_hr, width=0.04, color=AQUA, alpha=0.65)
    ax_w.axvspan(11.8 / 24.0, 13.4 / 24.0, color="#ff5252", alpha=0.35)
    ax_w.set_ylabel("Precipitación [mm/h]", color=AQUA, fontsize=8.4)
    ax_w.tick_params(axis="y", colors=AQUA, labelsize=8.1)
    ax_w.tick_params(axis="x", colors=GREY, labelsize=8.1)
    ax_w.set_xticks(range(7))
    ax_w.set_xticklabels([f"{d+3}/11" for d in range(7)])
    ax_w.set_xlim(0, 6.5)
    ax_w.set_title("Tormenta real ERA5 (corredor Cahuita–Bocas)", loc="left", color=WHITE, fontsize=10.0, fontweight="bold", pad=6)

    ax_w2 = ax_w.twinx()
    ax_w2.spines["top"].set_visible(False)
    ax_w2.spines["left"].set_visible(False)
    ax_w2.spines["right"].set_color(NAVY_GRID)
    ax_w2.plot(days, spd10_kt, color=ORANGE, lw=1.4)
    ax_w2.set_ylabel("Viento 10 m [nudos]", color=ORANGE, fontsize=8.4)
    ax_w2.tick_params(axis="y", colors=ORANGE, labelsize=8.1)
    ax_w2.set_ylim(0, 18)

    # Bottom-left summary card populated dynamically from NCEP & bench_df
    ax_c = fig.add_axes([0.062, 0.135, 0.345, 0.235])
    ax_c.set_facecolor(NAVY_AX)
    for sp in ax_c.spines.values():
        sp.set_edgecolor(NAVY_GRID)
    ax_c.set_xticks([]); ax_c.set_yticks([])

    _, _, w850, d850 = ncep.wind_at(9.75, -82.45, 850.0, 12.0)
    _, _, w700, d700 = ncep.wind_at(9.75, -82.45, 700.0, 12.0)
    om500 = ncep.omega_at(9.75, -82.45, 500.0, 12.0)
    tc_rows = bench_df[bench_df["category"] == "TC48_Oct31_2017_NOAA_Drifter"].set_index("drifter_id")
    r400 = tc_rows.loc["300234064016400"]
    r420 = tc_rows.loc["300234064016420"]
    r870 = tc_rows.loc["300234064906870"]

    lines_txt = [
        ("VIENTO EN ALTURA (3/11/1965 12Z · NCEP R1)", AQUA, "bold", 8.4),
        (f"• 850 hPa (~5.000 ft): {_es(w850, 1)} kt desde {d850:.0f}°T (ENE)", WHITE, "normal", 8.1),
        (f"• 700 hPa: {_es(w700, 1)} kt desde {d700:.0f}°T · ω₅₀₀={_es(om500, 2)} Pa/s", WHITE, "normal", 8.1),
        ("  Empuja al avión hacia la costa si falla el radiofaro.", GREY, "normal", 7.8),
        ("DERIVADORES NOAA (31/10/2017 · POLLERA 10 m)", GOLD, "bold", 8.4),
        (f"• #400 (Sixaola): cruza 80,55°W en {r400['hours_to_reach_80_55W']:.0f} h ({_es(r400['hours_to_reach_80_55W']/24, 1)} d)", WHITE, "normal", 7.9),
        (f"• #420 (Pto. Viejo): remolino Mosquitos ({_es(abs(r420['pos_125h_lon']), 2)}°W)", WHITE, "normal", 7.9),
        (f"• #870 (Cahuita): frena en Mosquitos ({_es(abs(r870['pos_125h_lon']), 2)}°W)", WHITE, "normal", 7.9),
    ]
    for k, (s, c, wt, sz) in enumerate(lines_txt):
        ax_c.text(0.04, 0.91 - k * 0.114, s, color=c, fontsize=sz, fontweight=wt, transform=ax_c.transAxes, va="top")

    ax_m = fig.add_axes([0.488, 0.145, 0.464, 0.615])
    _style_map_ax(ax_m, dark=True)
    _draw_land(ax_m, land_geom, fc="#1b3a4b", ec="#5c8ea6", lw=0.8, zorder=3)

    for did, grp in df6.groupby("ID"):
        if did in TC48_2017_DRIFTER_IDS:
            continue
        grp = grp.sort_values("time")
        ax_m.plot(grp["longitude"], grp["latitude"], color=AQUA, lw=0.55, alpha=0.22, zorder=2)

    d_colors = {
        "300234064016400": (GOLD, f"#400 (Sixaola → Colón, {_es(r400['hours_to_reach_80_55W']/24, 1)}–{_es(r400['hours_to_reach_80_18W']/24, 1)} d)"),
        "300234064016420": (ORANGE, "#420 (Pto. Viejo → remolino Mosquitos)"),
        "300234064906870": (VIOLET, f"#870 (Cahuita → frena {_es(abs(r870['end_lon']), 1)}°W)"),
    }
    for did in TC48_2017_DRIFTER_IDS:
        sub = df1[df1["ID"] == did].sort_values("time")
        col, lbl = d_colors[did]
        ax_m.plot(sub["longitude"], sub["latitude"], color=col, lw=2.3, zorder=6, label=lbl)
        ax_m.scatter([sub["longitude"].iloc[0]], [sub["latitude"].iloc[0]], s=45, color=col, edgecolor=NAVY, lw=0.8, zorder=7)
        t0 = sub["time"].iloc[0]
        elap = (sub["time"] - t0).dt.total_seconds() / 3600.0
        i125 = int(np.argmin(np.abs(elap.to_numpy() - 125.0)))
        ax_m.scatter([sub["longitude"].iloc[i125]], [sub["latitude"].iloc[i125]], s=65, color=col, marker="s", edgecolor=WHITE, lw=1.0, zorder=8)

    sar = pd.read_csv(DATA / "sar_recoveries_1965.csv")
    prim = sar[sar["drift_tier"].isin(["primary_deck_log", "confirmed_recovery"])]
    ax_m.scatter(prim["lon"], prim["lat"], s=70, color="#ff5252", marker="*", edgecolor=WHITE, lw=0.6, zorder=9, label="Hallazgos 7–8/11/1965 (USS Dodge County / USAF)")
    ax_m.annotate(
        "USS Dodge County (8/11 · 5,2 d)\nPereyra 80°33'W · Chaleco 80°11'W",
        xy=(-80.35, 9.28),
        xytext=(-81.28, 10.16),
        color="#ff8a80",
        fontsize=7.9,
        fontweight="bold",
        arrowprops={"arrowstyle": "->", "color": "#ff8a80", "lw": 1.1},
        zorder=10,
    )
    ax_m.annotate(
        "Cuadrados = posición exacta\nde los derivadores a los 5,2 días",
        xy=(-81.09, 8.84),
        xytext=(-82.35, 8.62),
        color=GOLD,
        fontsize=7.8,
        arrowprops={"arrowstyle": "->", "color": GOLD, "lw": 1.0},
        zorder=10,
    )

    ax_m.set_xlim(-83.35, -79.55)
    ax_m.set_ylim(8.52, 10.65)
    _fmt_lat_lon(ax_m)
    ax_m.set_title(
        f"{n_tot} derivadores NOAA AOML ({n_hist} hist. {int(ds['year_min'])}–{int(ds['year_max'])} + {n_tc} TC-48 2017)",
        loc="left",
        color=WHITE,
        fontsize=9.6,
        fontweight="bold",
        pad=6,
    )
    ax_m.legend(loc="upper left", frameon=True, facecolor=NAVY, edgecolor=NAVY_GRID, labelcolor=WHITE, fontsize=7.4)

    return _finish(
        fig,
        "03-1965-weather-and-drifters.png",
        "Fuentes: Open-Meteo ERA5 (3–10/11/1965) • NOAA PSL NCEP/NCAR R1 • NOAA AOML GDP (drifter_6hour_qc & drifter_hourly_qc) • Bitácora USS Dodge County.",
        dark=True,
    )


# ---------------------------------------------------------------------------
# PLATE 04: 1965 Lagrangian Backward Inversion + Honest Floating/Stranded Validation
# ---------------------------------------------------------------------------
def plate_04_drift_inversion(
    dr: DriftInversionResult,
    syn: BayesianResult,
    currents: OceanCurrentField,
    drifter_summary: pd.DataFrame,
    land_geom,
) -> Path:
    n_surf = int((dr.backward_regime == "surface_debris").sum())
    n_obs = int(drifter_summary.iloc[0]["valid_velocity_obs_assimilated"])
    fv = dr.forward_validation[dr.forward_validation["regime"] == "MaeWest_1965"].copy().reset_index(drop=True)
    corr_a = fv[fv["candidate_zone"] == "Corridor_A_MikeRoute_Off_Sixaola_Bocas"].iloc[0]
    shelf_fv = fv[fv["candidate_zone"].str.startswith("Exp")]
    shelf_lo = float(shelf_fv["stranded_pct"].min())
    shelf_hi = float(shelf_fv["stranded_pct"].max())

    fig = _page(
        4,
        "INVERSIÓN LAGRANGIANA   /   DERIVA 3 AL 8 DE NOVIEMBRE DE 1965",
        "Mike Route evita el encallamiento y maximiza la llegada al cinturón de Colón",
        f"En la plataforma somera encalla el {_es(shelf_lo, 0)}%–{_es(shelf_hi, 0)}% bajo vientos NNO de 1965; el corredor profundo A alcanza {_es(corr_a['within_25nm_dodge_log_pct'], 1)}% a <25 MN del USS Dodge County.",
        dark=False,
        title_size=19.8,
    )

    ax = fig.add_axes([0.052, 0.145, 0.505, 0.615])
    _style_map_ax(ax, dark=False)
    _draw_land(ax, land_geom, fc="#d7ded3", ec="#5e726b", lw=0.8, zorder=3)

    p_d = syn.p_drift / max(float(syn.p_drift.max()), 1e-12)
    p_d_mask = np.where(syn.sea_mask & (p_d > 0.08), p_d, np.nan)
    cmap_d = LinearSegmentedColormap.from_list("teal_heat", [(0, "#d8efe9"), (0.4, "#4db6ac"), (0.8, "#00796b"), (1.0, "#003d33")])
    ax.imshow(
        p_d_mask,
        extent=[syn.lons[0], syn.lons[-1], syn.lats[0], syn.lats[-1]],
        origin="lower",
        cmap=cmap_d,
        alpha=0.78,
        zorder=2,
    )

    for aid, col in [("DC_VEST_Nov8", RED), ("DC_PEREYRA_Nov8", "#c76c1a")]:
        rec = dr.backward_sample_tracks[aid]
        for j in range(min(18, rec.shape[1])):
            ax.plot(rec[:, j, 1], rec[:, j, 0], color=col, lw=0.7, alpha=0.35, zorder=4)

    la2, lo2 = geodesic_line(*M5_REAL, *LIMON, 100)
    ax.plot(lo2, la2, color=INK, lw=2.0, ls="--", zorder=6, label="MIKE ROUTE real 1965 (M-5 → Limón)")

    ax.scatter([DEBRIS_A1[1], DEBRIS_A0[1]], [DEBRIS_A1[0], DEBRIS_A0[0]], s=72, color=GOLD, edgecolor=INK, lw=1.1, marker="D", zorder=8, label="Avistamientos aéreos 7/11 (A1 y A0)")
    ax.text(DEBRIS_A1[1] + 0.04, DEBRIS_A1[0] + 0.13, "A1 (9°45'N 82°20'W)", color=INK, fontsize=7.6, fontweight="bold", ha="center", zorder=9)
    ax.text(DEBRIS_A0[1] + 0.06, DEBRIS_A0[0] + 0.14, "A0 (9°31'N 81°50'W)", color=INK, fontsize=7.6, fontweight="bold", ha="center", zorder=9)

    anchors_xy = [(lo, la) for _, la, lo, _, _ in load_recovery_anchors()]
    ax.scatter([p[0] for p in anchors_xy], [p[1] for p in anchors_xy], s=78, color=RED, marker="*", edgecolor=WHITE, lw=0.6, zorder=9, label="6 anclas de hallazgo 7–8/11/1965 (Dodge County / USAF)")
    ax.annotate("USS Dodge County\n8/11 · 14:45–19:20Z", xy=(-80.36, 9.28), xytext=(-80.95, 9.96),
                color=RED, fontsize=8.0, fontweight="bold", arrowprops={"arrowstyle": "->", "color": RED, "lw": 1.1}, zorder=10)

    q_lat = currents.lats[::3]
    q_lon = currents.lons[::3]
    qlon, qlat = np.meshgrid(q_lon, q_lat)
    ax.quiver(qlon, qlat, currents.u[::3, ::3], currents.v[::3, ::3], color=INK, alpha=0.28, scale=9.0, width=0.0025, zorder=5)

    ax.set_xlim(-83.35, -79.85)
    ax.set_ylim(8.72, 10.22)
    _fmt_lat_lon(ax)
    ax.set_title(f"Origen inverso ({n_surf:,d} trayectorias superficiales) hacia el 3/11 13:09Z".replace(",", "."), loc="left", color=INK, fontsize=9.5, fontweight="bold", pad=6)
    ax.legend(loc="lower left", frameon=True, facecolor=PAPER, edgecolor=RULE, fontsize=7.3)

    # Right: Forward validation chart (strictly separated stranding % vs arrival <25 NM + floating-only median lon)
    ax_r = fig.add_axes([0.708, 0.185, 0.244, 0.545])
    ax_r.set_facecolor(PAPER)
    for sp in ("top", "right"):
        ax_r.spines[sp].set_visible(False)
    ax_r.spines["left"].set_color(RULE)
    ax_r.spines["bottom"].set_color(RULE)

    short_names = {
        "Exp4_Limon_Cahuita_Shelf": "Exp. 4 Limón\n(somera)",
        "Exp1_Cahuita_Shelf": "Exp. 1 Cahuita\n(somera)",
        "Exp2_3_Sixaola_Bocas_Shelf": "Exp. 2–3 Sixaola\n(somera)",
        "Corridor_A_MikeRoute_Off_Sixaola_Bocas": "Corredor A\n(Mike Route / A1)",
        "Corridor_B_MikeRoute_Bocas_Escudo": "Corredor B\n(Mike Route / A0)",
        "Corridor_C_Mike5_Radar_Loss": "Corredor C\n(M-5 / radar)",
    }
    ys = np.arange(len(fv))[::-1]
    ax_r.barh(ys + 0.16, fv["stranded_pct"], height=0.30, color="#c9a57c", label="% encalla en costa antes del 8/11")
    ax_r.barh(ys - 0.16, fv["within_25nm_dodge_log_pct"] * 4.0, height=0.30, color=SEA, label="Llegada <25 MN Dodge County (×4 escala)")

    for y, r in zip(ys, fv.itertuples()):
        ax_r.text(r.stranded_pct + 1.5, y + 0.16, f"{r.stranded_pct:.0f}% encalla", color="#8c5a2b", fontsize=7.3, va="center")
        ax_r.text(
            r.within_25nm_dodge_log_pct * 4.0 + 1.5,
            y - 0.16,
            f"{_es(r.within_25nm_dodge_log_pct, 1)}% (flote {_es(abs(r.floating_median_nov8_lon), 2)}°W)",
            color=SEA,
            fontsize=7.2,
            fontweight="bold",
            va="center",
        )

    ax_r.set_yticks(ys)
    ax_r.set_yticklabels([short_names[k] for k in fv["candidate_zone"]], fontsize=7.7, color=INK)
    ax_r.set_xlim(0, 128)
    ax_r.set_xticks([0, 25, 50, 75, 100])
    ax_r.set_xticklabels(["0%", "25%", "50%", "75%", "100%"], fontsize=7.9, color=MUTE)
    ax_r.set_title("Validación directa (chalecos 1965 · 5,2 d)", loc="left", color=INK, fontsize=9.8, fontweight="bold", pad=8)
    ax_r.legend(loc="lower center", bbox_to_anchor=(0.45, -0.22), frameon=False, fontsize=7.4)

    return _finish(
        fig,
        "04-reverse-drift-inversion.png",
        f"Fuentes: Modelo lagrangiano Ornstein–Uhlenbeck calibrado con {f'{n_obs:,d}'.replace(',', '.')} observaciones NOAA AOML + viento horario ERA5 3–8/11/1965 + leeway USCG (1,8–3,6%).",
        dark=False,
    )


# ---------------------------------------------------------------------------
# PLATE 05: The 200-Meter Shelf Trap — GMRT Bathymetry & Full 0-2800m Histogram
# ---------------------------------------------------------------------------
def plate_05_bathymetry_gaps(
    boxes: List[ExpeditionBox],
    cov_df: pd.DataFrame,
    gmrt: ElevationGrid,
    syn: BayesianResult,
    land_geom,
) -> Path:
    all_row = cov_df.loc[cov_df["expedition"] == "ALL_EXP_1_4"].iloc[0]
    pct_lt200 = float(all_row["pct_area_under_200m"])
    med_d = float(all_row["depth_median_m"])
    cap_tot = float(all_row["captured_posterior_pct"])
    gt200_pct = float(syn.sensitivity_table.iloc[0]["deep_water_gt200m_pct"])

    fig = _page(
        5,
        "BATIMETRÍA GMRT 245 m   /   AUDITORÍA DE SONAR 2015–2018",
        f"La trampa de los 200 metros: el {_es(pct_lt200, 0)}% del barrido quedó en la plataforma",
        f"Las 4 expediciones georreferenciadas (RMS 113 m) operaron a {_es(med_d, 0)} m de mediana y cubrieron el {_es(cap_tot, 1)}% de la masa posterior.",
        dark=True,
    )

    ax = fig.add_axes([0.052, 0.145, 0.528, 0.625])
    _style_map_ax(ax, dark=True)

    la_m = (gmrt.lats >= 9.00) & (gmrt.lats <= 10.12)
    lo_m = (gmrt.lons >= -83.18) & (gmrt.lons <= -81.45)
    z_sub = gmrt.z[np.ix_(la_m, lo_m)]
    z_sea = np.where(z_sub < 0, -z_sub, np.nan)
    cmap_b = LinearSegmentedColormap.from_list(
        "gmrt_bathy",
        [(0.0, "#7de3d1"), (0.08, "#29a3a3"), (0.22, "#146682"), (0.50, "#0b3859"), (1.0, "#041322")],
    )
    im = ax.imshow(
        z_sea,
        extent=[gmrt.lons[lo_m][0], gmrt.lons[lo_m][-1], gmrt.lats[la_m][0], gmrt.lats[la_m][-1]],
        origin="lower",
        cmap=cmap_b,
        vmin=0,
        vmax=2400,
        zorder=1,
    )
    ax.contour(gmrt.lons[lo_m], gmrt.lats[la_m], np.where(z_sub < 0, -z_sub, 0.0), levels=[200.0], colors=[GOLD], linewidths=1.4, zorder=4)
    ax.contour(gmrt.lons[lo_m], gmrt.lats[la_m], np.where(z_sub < 0, -z_sub, 0.0), levels=[1000.0], colors=[GREY], linewidths=0.7, linestyles=":", alpha=0.7, zorder=3)
    _draw_land(ax, land_geom, fc="#1d3c47", ec="#6da1b8", lw=0.85, zorder=5)

    clip_b = shapely_box(-83.18, 9.00, -81.45, 10.12)
    for feat in load_ncei_multibeam():
        g = feat["geometry"].intersection(clip_b)
        if g.is_empty:
            continue
        geoms = list(g.geoms) if hasattr(g, "geoms") else [g]
        for ln in geoms:
            if hasattr(ln, "xy"):
                xs, ys = ln.xy
                ax.plot(xs, ys, color=WHITE, lw=0.65, alpha=0.30, zorder=4)

    for b in boxes:
        geoms = list(b.polygon.geoms) if isinstance(b.polygon, MultiPolygon) else [b.polygon]
        for g in geoms:
            coords = np.asarray(g.exterior.coords)
            ax.add_patch(MplPolygon(coords, closed=True, facecolor=b.color, edgecolor=WHITE, lw=1.1, alpha=0.78, zorder=7))

    la_r, lo_r = geodesic_line(*M5_REAL, *LIMON, 120)
    ax.plot(lo_r, la_r, color=AQUA, lw=2.2, zorder=8)
    ax.scatter([DEBRIS_A1[1], DEBRIS_A0[1]], [DEBRIS_A1[0], DEBRIS_A0[0]], s=72, color="#ff5252", marker="D", edgecolor=WHITE, lw=1.0, zorder=9)
    d_a1_m = -float(gmrt.sample(*DEBRIS_A1))
    d_a0_m = -float(gmrt.sample(*DEBRIS_A0))
    ax.text(DEBRIS_A1[1] + 0.03, DEBRIS_A1[0] + 0.07, f"A1 ({_es(d_a1_m, 0)} m)", color="#ff8a80", fontsize=8.0, fontweight="bold", zorder=10)
    ax.text(DEBRIS_A0[1] + 0.01, DEBRIS_A0[0] - 0.055, f"A0 ({_es(d_a0_m, 0)} m)", color="#ff8a80", fontsize=8.0, fontweight="bold", ha="center", va="top", zorder=10)

    ax.annotate("Brecha somera sin barrer\n(Pto. Viejo–Manzanillo)", xy=(-82.68, 9.72), xytext=(-83.10, 9.36),
                color=WHITE, fontsize=7.8, fontweight="bold", arrowprops={"arrowstyle": "->", "color": WHITE, "lw": 1.0}, zorder=10)
    ax.annotate("Talud >200 m bajo\nMIKE ROUTE (sin sonar)", xy=(-82.38, 9.74), xytext=(-82.40, 10.01),
                color=GOLD, fontsize=8.0, fontweight="bold", ha="center", arrowprops={"arrowstyle": "->", "color": GOLD, "lw": 1.1}, zorder=10)
    ax.text(-83.05, 9.98, "Limón", color=WHITE, fontsize=8.0, ha="right", zorder=10)
    ax.text(
        -82.34,
        9.17,
        "Bocas del Toro",
        color=WHITE,
        fontsize=7.6,
        fontweight="bold",
        ha="center",
        bbox={"boxstyle": "round,pad=0.16", "facecolor": NAVY, "edgecolor": "none", "alpha": 0.72},
        zorder=10,
    )

    ax.set_xlim(-83.16, -81.48)
    ax.set_ylim(9.05, 10.10)
    _fmt_lat_lon(ax)

    cax = fig.add_axes([0.052, 0.098, 0.24, 0.014])
    cb = fig.colorbar(im, cax=cax, orientation="horizontal")
    cb.outline.set_visible(False)
    cb.set_ticks([0, 200, 1000, 2000])
    cb.set_ticklabels(["0", "200", "1.000", "2.000 m"])
    cb.ax.tick_params(colors=GREY, labelsize=8.0, length=0, pad=2)
    _txt(fig, 0.305, 0.105, "Isobata dorada = 200 m (límite EdgeTech) · líneas blancas = tránsitos NCEI", 8.0, GREY)

    # Right top: Full-range depth histogram (0 to 2,800 m so 0% of posterior mass is clipped!)
    ax_h = fig.add_axes([0.692, 0.455, 0.26, 0.30])
    ax_h.set_facecolor(NAVY_AX)
    for sp in ("top", "right"):
        ax_h.spines[sp].set_visible(False)
    ax_h.spines["left"].set_color(NAVY_GRID)
    ax_h.spines["bottom"].set_color(NAVY_GRID)

    sea_d = -syn.z_m[syn.sea_mask]
    sea_w = syn.posterior_sea_baseline[syn.sea_mask]
    bins = np.linspace(0, 2800, 29)
    ax_h.hist(sea_d, bins=bins, weights=sea_w * 100.0, color=AQUA, alpha=0.72, edgecolor=NAVY, lw=0.4, label="Posterior bayesiano")
    ax_h.axvline(200.0, color=GOLD, lw=1.8, ls="--", label="Límite sonar 200 m")
    ax_h.text(360, ax_h.get_ylim()[1] * 0.62, f"{_es(gt200_pct, 1)}% de la masa\nposterior > 200 m", color=GOLD, fontsize=8.2, fontweight="bold")
    ax_h.set_xlim(0, 2800)
    ax_h.set_xlabel("Profundidad del lecho marino [metros]", color=GREY, fontsize=8.2)
    ax_h.set_ylabel("Probabilidad posterior [%]", color=GREY, fontsize=8.2)
    ax_h.tick_params(colors=GREY, labelsize=7.9)
    ax_h.set_title("Distribución batimétrica (0–2.800 m)", loc="left", color=WHITE, fontsize=9.6, fontweight="bold", pad=6)
    ax_h.legend(loc="upper right", frameon=False, labelcolor=WHITE, fontsize=7.4)

    # Right bottom: Expedition summary bars (consistent Spanish comma decimals)
    ax_e = fig.add_axes([0.692, 0.145, 0.26, 0.23])
    ax_e.set_facecolor(NAVY)
    for sp in ("top", "right", "left"):
        ax_e.spines[sp].set_visible(False)
    ax_e.spines["bottom"].set_color(NAVY_GRID)

    e_rows = cov_df[cov_df["expedition"].isin(["Exp1", "Exp2", "Exp3", "Exp4"])].copy()
    ys = np.arange(len(e_rows))[::-1]
    colors_e = ["#e040fb", "#ffd740", "#ff9100", "#ff5252"]
    ax_e.barh(ys, e_rows["captured_posterior_pct"], height=0.52, color=colors_e, alpha=0.88)
    for y, r in zip(ys, e_rows.itertuples()):
        ax_e.text(
            r.captured_posterior_pct + 0.18,
            y,
            f"{_es(r.captured_posterior_pct, 2)}%  (med. {_es(r.depth_median_m, 0)} m · {_es(r.crosstrack_from_mike_route_nm, 1, True)} MN)",
            color=WHITE,
            fontsize=7.5,
            va="center",
        )
    ax_e.set_yticks(ys)
    ax_e.set_yticklabels(["Exp. 1 (2015)", "Exp. 2 (2016)", "Exp. 3 (2017)", "Exp. 4 (2018)"], color=GREY, fontsize=8.1)
    ax_e.set_xlim(0, 9.8)
    ax_e.tick_params(axis="x", colors=GREY, labelsize=8.0)
    ax_e.set_xlabel(f"Masa posterior capturada [%] (Total 4 campañas = {_es(cap_tot, 2)}%)", color=GREY, fontsize=7.9)
    ax_e.set_title("Cobertura efectiva por campaña", loc="left", color=WHITE, fontsize=9.6, fontweight="bold", pad=5)

    return _finish(
        fig,
        "05-sonar-bathymetry-gaps.png",
        "Fuentes: Batimetría GMRT GridServer (~245 m) • Polígonos georreferenciados Fundación TC48 (16 GCP, RMS 113 m) • NOAA NCEI Multibeam.",
        dark=True,
    )


# ---------------------------------------------------------------------------
# PLATE 06: Joint Bayesian Posterior, Unscanned Priority Boxes & Sea vs Land Sensitivity
# ---------------------------------------------------------------------------
def plate_06_bayesian_targets(
    syn: BayesianResult,
    boxes: List[ExpeditionBox],
    land_geom,
) -> Path:
    top3_pct = float(syn.priority_boxes.iloc[:3]["posterior_mass_pct"].sum())
    fig = _page(
        6,
        "SÍNTESIS BAYESIANA   /   PLAN DE BÚSQUEDA PRIORITARIA",
        f"Tres corredores no barridos concentran el {_es(top3_pct, 1)}% de la probabilidad",
        "Fusión de aerodinámica C-54G, horizonte VHF, deriva 1965 y exclusión de áreas barridas — con análisis explícito Mar vs. Selva.",
        dark=False,
        title_size=20.2,
    )

    ax = fig.add_axes([0.052, 0.145, 0.515, 0.625])
    _style_map_ax(ax, dark=False)
    _draw_land(ax, land_geom, fc="#d7ded3", ec="#5e726b", lw=0.8, zorder=3)

    p_norm = syn.posterior_sea_baseline / max(float(syn.posterior_sea_baseline.max()), 1e-12)
    p_vis = np.where(syn.sea_mask & (p_norm > 0.03), p_norm, np.nan)
    cmap_p = LinearSegmentedColormap.from_list(
        "post_map",
        [(0.0, "#fff4cc"), (0.25, "#f7b267"), (0.55, "#e05a33"), (0.85, "#8f1d2c"), (1.0, "#42091c")],
    )
    ax.imshow(p_vis, extent=[syn.lons[0], syn.lons[-1], syn.lats[0], syn.lats[-1]], origin="lower", cmap=cmap_p, alpha=0.86, zorder=2)
    ax.contour(syn.lons, syn.lats, np.where(syn.sea_mask, -syn.z_m, 0.0), levels=[200.0], colors=[SEA], linewidths=1.1, linestyles="--", zorder=4)

    for b in boxes:
        geoms = list(b.polygon.geoms) if isinstance(b.polygon, MultiPolygon) else [b.polygon]
        for g in geoms:
            coords = np.asarray(g.exterior.coords)
            ax.add_patch(MplPolygon(coords, closed=True, facecolor="#ffffff", edgecolor=INK, lw=0.9, alpha=0.42, hatch="///", zorder=6))

    p_styles = {
        "P1_Deep_MikeRoute_Sixaola_Bocas": ("P1", "#004d40", 2.2),
        "P2_Nearshore_Slope_Limon_PtoViejo": ("P2", "#102b3d", 1.8),
        "P3_Deep_MikeRoute_Bocas_Escudo": ("P3", "#4a5d6e", 1.5),
    }
    for r in syn.priority_boxes.itertuples():
        if r.box_id not in p_styles:
            continue
        tag, col, lw = p_styles[r.box_id]
        rect = Rectangle((r.lon_min, r.lat_min), r.lon_max - r.lon_min, r.lat_max - r.lat_min,
                         facecolor="none", edgecolor=col, lw=lw, ls="-", zorder=8)
        ax.add_patch(rect)
        ax.text(
            0.5 * (r.lon_min + r.lon_max),
            r.lat_max + 0.03,
            f"{tag}: {_es(r.posterior_mass_pct, 1)}% ({_es(r.depth_median_m, 0)} m)",
            color=col,
            fontsize=8.1,
            fontweight="bold",
            ha="center",
            va="bottom",
            bbox={"boxstyle": "round,pad=0.16", "facecolor": PAPER, "edgecolor": col, "lw": 0.7, "alpha": 0.92},
            zorder=9,
        )

    la_r, lo_r = geodesic_line(*M5_REAL, *LIMON, 100)
    ax.plot(lo_r, la_r, color=INK, lw=1.4, ls=":", zorder=7)
    ax.scatter([DEBRIS_A1[1], DEBRIS_A0[1]], [DEBRIS_A1[0], DEBRIS_A0[0]], s=52, color=GOLD, edgecolor=INK, lw=0.9, marker="D", zorder=9)
    ax.scatter([LIMON[1], BOCAS[1], M5_REAL[1]], [LIMON[0], BOCAS[0], M5_REAL[0]], s=34, color=INK, zorder=8)
    ax.text(LIMON[1] - 0.03, LIMON[0] + 0.06, "Limón", color=INK, fontsize=8.0, fontweight="bold", ha="right")
    ax.text(BOCAS[1], BOCAS[0] - 0.10, "Bocas del Toro", color=MUTE, fontsize=7.6, ha="center")
    ax.text(M5_REAL[1], M5_REAL[0] - 0.11, "M-5 real", color=MUTE, fontsize=7.6, ha="center")

    ax.set_xlim(-83.25, -80.85)
    ax.set_ylim(8.92, 10.22)
    _fmt_lat_lon(ax)
    ax.set_title("Posterior marino conjunto y cajas prioritarias sin sonar (rayado = Exp. 1–4)", loc="left", color=INK, fontsize=9.6, fontweight="bold", pad=6)

    ax_l = fig.add_axes([0.695, 0.455, 0.258, 0.305])
    _style_map_ax(ax_l, dark=False)
    _draw_land(ax_l, land_geom, fc="#dde3d9", ec="#5e726b", lw=0.7, zorder=2)

    pl_norm = syn.posterior_land_only / max(float(syn.posterior_land_only.max()), 1e-12)
    pl_vis = np.where((syn.z_m >= 0) & (pl_norm > 0.06), pl_norm, np.nan)
    ax_l.imshow(
        pl_vis,
        extent=[syn.lons[0], syn.lons[-1], syn.lats[0], syn.lats[-1]],
        origin="lower",
        cmap=LinearSegmentedColormap.from_list("land_sens", ["#eef2e6", "#99b898", "#2a6f4e", "#103b28"]),
        alpha=0.85,
        zorder=3,
    )
    ax_l.contour(syn.lons, syn.lats, np.maximum(syn.z_m, 0.0), levels=[1000.0, 2000.0], colors=["#5c4a38"], linewidths=0.7, alpha=0.65, zorder=4)
    ax_l.scatter([MATAMA[1], CHIRRIPO[1], -82.909, -82.615], [MATAMA[0], CHIRRIPO[0], 9.776, 9.505],
                 s=34, color=[RED, INK, "#b06d1a", "#b06d1a"], zorder=6)
    ax_l.text(MATAMA[1] - 0.02, MATAMA[0] + 0.06, "Fila Matama\n(missing.aero 2021)", color=RED, fontsize=6.9, fontweight="bold", ha="center", zorder=7)
    ax_l.text(-82.89, 9.81, "Penshurst\n(10–11h SAR*)", color="#8c5011", fontsize=6.8, ha="left", zorder=7)
    ax_l.text(-82.615, 9.44, "Sixaola\n(10–11h SAR*)", color="#8c5011", fontsize=6.5, ha="center", va="top", zorder=7)
    ax_l.text(CHIRRIPO[1] + 0.04, CHIRRIPO[0] - 0.09, "Chirripó 3.820 m", color=INK, fontsize=6.8, ha="left", zorder=7)
    ax_l.set_xlim(-83.58, -82.42)
    ax_l.set_ylim(9.35, 10.02)
    _fmt_lat_lon(ax_l)
    ax_l.set_title("Sensibilidad S7: solo tierra (restos mar = 0%)", loc="left", color=INK, fontsize=8.8, fontweight="bold", pad=5)

    ax_s = fig.add_axes([0.695, 0.145, 0.258, 0.235])
    ax_s.set_facecolor(PAPER)
    for sp in ("top", "right", "left"):
        ax_s.spines[sp].set_visible(False)
    ax_s.spines["bottom"].set_color(RULE)

    s_rows = syn.sensitivity_table.iloc[:6].copy()
    s_labels = ["S1 Base conjunta", "S2 Solo 2 mot.", "S3 Solo 3 mot.", "S4 Albrook temp.", "S5 Boya 10 m", "S6 Aerodinámica"]
    ys = np.arange(len(s_rows))[::-1]
    ax_s.barh(ys + 0.16, s_rows["missed_by_2015_2018_sonar_pct"], height=0.30, color=INK, alpha=0.85, label="% fuera del sonar 2015–18")
    ax_s.barh(ys - 0.16, s_rows["deep_water_gt200m_pct"], height=0.30, color=SEA, alpha=0.85, label="% en aguas >200 m")
    for y, r in zip(ys, s_rows.itertuples()):
        ax_s.text(r.missed_by_2015_2018_sonar_pct + 1.5, y + 0.16, f"{r.missed_by_2015_2018_sonar_pct:.0f}%", color=INK, fontsize=7.2, fontweight="bold", va="center")
        ax_s.text(r.deep_water_gt200m_pct + 1.5, y - 0.16, f"{r.deep_water_gt200m_pct:.0f}%", color=SEA, fontsize=7.2, va="center")

    ax_s.set_yticks(ys)
    ax_s.set_yticklabels(s_labels, fontsize=7.4, color=INK)
    ax_s.set_xlim(0, 118)
    ax_s.set_xticks([0, 25, 50, 75, 100])
    ax_s.set_xticklabels(["0%", "25%", "50%", "75%", "100%"], fontsize=7.8, color=MUTE)
    ax_s.set_title("Robustez ante hipótesis rivales (S1–S6)", loc="left", color=INK, fontsize=9.2, fontweight="bold", pad=5)
    ax_s.legend(loc="lower center", bbox_to_anchor=(0.45, -0.36), ncol=2, frameon=False, fontsize=7.1)

    return _finish(
        fig,
        "06-bayesian-priority-targets.png",
        "*Testigos de Sixaola/Penshurst (10–11h) coinciden con vuelos SAR USAF (C-130/SC-54D); 34+ expediciones terrestres (1966–2022) dieron resultado negativo.",
        dark=False,
    )
