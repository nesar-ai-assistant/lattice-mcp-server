"""MCP tool functions for lattice QCD thermodynamics.

Plain Python functions — no MCP imports. The type hints, Field constraints,
and docstrings below become the MCP tool schema that agents see.

Data flows between tools as CSV file paths: the compute_* tools write one CSV
each, the plot_* tools read them back. Only small numbers and file paths ever
pass through the LLM context.
"""

import csv
import hashlib
from pathlib import Path
from typing import Annotated, Any

import numpy as np
from pydantic import Field, validate_call

from ..common import ArtifactResult

from . import plotting as pl
from .physics import (
    EOS_T_RANGE_MEV,
    SB_E_DIV_T4,
    SB_P_DIV_T4,
    T_CROSSOVER_ERR,
    T_CROSSOVER_MEV,
    alpha_s_two_loop,
    hotqcd_eos,
    hrg_charge_cumulants,
    hrg_thermodynamics,
)

THERMO_COLUMNS = ["T_MeV", "p_div_T4", "e_div_T4", "s_div_T3",
                  "trace_anomaly", "cs2"]

# Free massless quark gas (N_c = 3): chi_4^B / chi_2^B = 2 / (3 pi^2)
SB_CHI4_DIV_CHI2_B = 2.0 / (3.0 * np.pi**2)  # ~ 0.0675



def _write_csv(path: Path, source: str, columns: list[str],
               rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        f.write(f"# source: {source}\n")
        writer = csv.writer(f)
        writer.writerow(columns)
        writer.writerows(rows)


def _read_csv(path_str: str, expected_columns: list[str]) -> tuple[str, dict[str, np.ndarray]]:
    """Read a CSV written by _write_csv, checking it has the right columns."""
    path = Path(path_str).expanduser().resolve()
    lines = path.read_text(encoding="utf-8").splitlines()
    source = lines[0].removeprefix("# source:").strip() if lines[0].startswith("#") else path.stem
    header = lines[1].split(",") if lines[0].startswith("#") else lines[0].split(",")
    missing = [c for c in expected_columns if c not in header]
    if missing:
        raise ValueError(
            f"{path.name} is missing columns {missing} (found {header}). "
            "Pass a CSV produced by the matching compute_* tool."
        )
    data = np.loadtxt(path, delimiter=",", skiprows=2 if lines[0].startswith("#") else 1).T
    return source, {name: col for name, col in zip(header, np.atleast_2d(data), strict=False)}


def _outdir(output_dir: str) -> Path:
    outdir = Path(output_dir).expanduser().resolve()
    outdir.mkdir(parents=True, exist_ok=True)
    return outdir


def _slug(**params) -> str:
    """Short stable hash of the inputs, so scans never overwrite each other
    (identical calls reuse the same name, which is idempotent)."""
    blob = ",".join(f"{k}={params[k]}" for k in sorted(params))
    return hashlib.sha1(blob.encode()).hexdigest()[:6]


@validate_call
def describe_qcd_thermodynamics() -> ArtifactResult:
    """Explain the physics context of this server's QCD thermodynamics tools.

    Use this tool first. It summarizes the two descriptions of hot strongly
    interacting matter that the other tools compute — the lattice QCD equation
    of state and the hadron resonance gas model — their validity ranges, the
    crossover temperature, and the references, so you can plan which tools to
    call and interpret their outputs.
    """
    return ArtifactResult(
        status="success",
        files=[],
        message=(
            "QCD thermodynamics at zero baryon density: lattice EoS "
            f"(valid {EOS_T_RANGE_MEV[0]:.0f}-{EOS_T_RANGE_MEV[1]:.0f} MeV) vs "
            "hadron resonance gas (valid below the crossover at "
            f"T_c = {T_CROSSOVER_MEV} +/- {T_CROSSOVER_ERR} MeV)."
        ),
        metadata={
            "equation_of_state": {
                "description": (
                    "Continuum-extrapolated (2+1)-flavor lattice QCD equation of "
                    "state at mu_B = 0, as the published HotQCD parameterization."
                ),
                "reference": "Bazavov et al. (HotQCD), PRD 90, 094503 (2014), arXiv:1407.6387",
                "valid_T_MeV": list(EOS_T_RANGE_MEV),
            },
            "hadron_resonance_gas": {
                "description": (
                    "Non-interacting gas of ~1200 hadrons and resonances "
                    "(QMHRG2020 list). Standard low-temperature description; "
                    "it must FAIL above the crossover, where quarks and gluons "
                    "are the true degrees of freedom — comparing it to the "
                    "lattice EoS locates deconfinement."
                ),
                "reference": "Bollweg et al. (HotQCD), PRD 104, 074512 (2021), arXiv:2107.10011",
                "valid_T_MeV": [30.0, 180.0],
            },
            "crossover_temperature_MeV": {
                "value": T_CROSSOVER_MEV,
                "error": T_CROSSOVER_ERR,
                "reference": "HotQCD, PLB 795 (2019) 15, arXiv:1812.08235",
            },
            "ideal_gas_limits": {
                "p_div_T4": round(SB_P_DIV_T4, 3),
                "e_div_T4": round(SB_E_DIV_T4, 3),
                "note": "Stefan-Boltzmann limit of a free quark-gluon gas (Nc=3, Nf=3).",
            },
            "early_universe": (
                "The universe passed through the QCD crossover about 10 "
                "microseconds after the Big Bang; this EoS governs its "
                "expansion during that epoch."
            ),
            "software": "LatticeQCD/AnalysisToolbox (pip: latqcdtools)",
        },
    )


@validate_call
def compute_qcd_eos(
    output_dir: Annotated[str, Field(min_length=1, description="Directory where output files are written.")],
    t_min_MeV: Annotated[float, Field(ge=130.0, le=390.0, description="Lowest temperature in MeV.")] = 130.0,
    t_max_MeV: Annotated[float, Field(ge=140.0, le=400.0, description="Highest temperature in MeV.")] = 400.0,
    n_points: Annotated[int, Field(ge=10, le=500, description="Number of grid points.")] = 100,
) -> ArtifactResult:
    """Compute the lattice QCD equation of state (HotQCD parameterization).

    The thermodynamics of hot quark-gluon matter (pressure, energy and
    entropy density vs temperature) — NOT the cosmological dark-energy
    equation of state w. Writes a CSV with columns T_MeV, p_div_T4,
    e_div_T4, s_div_T3, trace_anomaly ((e-3p)/T^4), cs2 (speed of sound
    squared). Pass the returned file path to plot_qcd_eos or
    plot_qcd_speed_of_sound — never copy the numbers. Valid only for
    130 <= T <= 400 MeV at zero baryon density. The parameterization
    carries no uncertainties (the published lattice errors are ~few %).

    Args:
        output_dir: Directory where the CSV is written.
        t_min_MeV: Lowest temperature in MeV.
        t_max_MeV: Highest temperature in MeV.
        n_points: Number of temperature points.
    """
    if t_min_MeV >= t_max_MeV:
        raise ValueError("t_min_MeV must be smaller than t_max_MeV.")
    T = np.linspace(t_min_MeV, t_max_MeV, n_points)
    res = hotqcd_eos(T)
    csv_path = _outdir(output_dir) / (
        f"qcd_eos_{_slug(t0=t_min_MeV, t1=t_max_MeV, n=n_points)}.csv")
    _write_csv(csv_path, "HotQCD lattice EoS (arXiv:1407.6387)", THERMO_COLUMNS,
               zip(T, res["p_div_T4"], res["e_div_T4"], res["s_div_T3"],
                   res["trace_anomaly"], res["cs2"], strict=True))
    peak = T[np.argmax(res["trace_anomaly"])]
    return ArtifactResult(
        status="success",
        files=[str(csv_path)],
        message=(
            f"Computed lattice QCD EoS on {n_points} points in "
            f"[{t_min_MeV:g}, {t_max_MeV:g}] MeV."
        ),
        metadata={
            "T_range_MeV": [t_min_MeV, t_max_MeV],
            "trace_anomaly_peak_T_MeV": round(float(peak), 1),
            "cs2_minimum": {"T_MeV": round(float(T[np.argmin(res["cs2"])]), 1),
                            "cs2": round(float(np.min(res["cs2"])), 4)},
            "p_div_T4_at_Tmax_over_SB": round(float(res["p_div_T4"][-1] / SB_P_DIV_T4), 3),
            "e_div_T4_at_Tmax": round(float(res["e_div_T4"][-1]), 3),
            "stefan_boltzmann_e_div_T4": round(SB_E_DIV_T4, 3),
            "reference": "Bazavov et al. (HotQCD), PRD 90, 094503 (2014)",
        },
    )


@validate_call
def compute_hrg_thermodynamics(
    output_dir: Annotated[str, Field(min_length=1, description="Directory where output files are written.")],
    t_min_MeV: Annotated[float, Field(ge=10.0, le=170.0, description="Lowest temperature in MeV.")] = 30.0,
    t_max_MeV: Annotated[float, Field(ge=50.0, le=180.0, description="Highest temperature in MeV (HRG is meaningless far above the crossover).")] = 180.0,
    n_points: Annotated[int, Field(ge=10, le=500, description="Number of grid points.")] = 100,
) -> ArtifactResult:
    """Compute hadron resonance gas thermodynamics (QMHRG2020 hadron list).

    Writes a CSV with the same columns as compute_qcd_eos (T_MeV, p_div_T4,
    e_div_T4, s_div_T3, trace_anomaly, cs2) so the two can be overlaid with
    plot_qcd_eos. The HRG is the confined-phase description: comparing it to the
    lattice EoS shows where hadrons stop being the right degrees of freedom.

    Args:
        output_dir: Directory where the CSV is written.
        t_min_MeV: Lowest temperature in MeV.
        t_max_MeV: Highest temperature in MeV (HRG is meaningless far above
            the crossover, so 180 MeV is the ceiling).
        n_points: Number of temperature points.
    """
    if t_min_MeV >= t_max_MeV:
        raise ValueError("t_min_MeV must be smaller than t_max_MeV.")
    T = np.linspace(t_min_MeV, t_max_MeV, n_points)
    res, n_hadrons = hrg_thermodynamics(T)
    csv_path = _outdir(output_dir) / (
        f"hrg_thermodynamics_{_slug(t0=t_min_MeV, t1=t_max_MeV, n=n_points)}.csv")
    _write_csv(csv_path, f"Hadron resonance gas, QMHRG2020 ({n_hadrons} states)",
               THERMO_COLUMNS,
               zip(T, res["p_div_T4"], res["e_div_T4"], res["s_div_T3"],
                   res["trace_anomaly"], res["cs2"], strict=True))
    return ArtifactResult(
        status="success",
        files=[str(csv_path)],
        message=(
            f"Computed HRG thermodynamics ({n_hadrons} hadron states) on "
            f"{n_points} points in [{t_min_MeV:g}, {t_max_MeV:g}] MeV."
        ),
        metadata={
            "T_range_MeV": [t_min_MeV, t_max_MeV],
            "n_hadron_states": n_hadrons,
            "e_div_T4_at_Tmax": round(float(res["e_div_T4"][-1]), 3),
            "reference": "QMHRG2020 list, Bollweg et al. (HotQCD), PRD 104, 074512 (2021)",
        },
    )


@validate_call
def plot_qcd_eos(
    eos_file: Annotated[str, Field(min_length=1, description="CSV written by compute_qcd_eos.")],
    output_dir: Annotated[str, Field(min_length=1, description="Directory where output files are written.")],
    hrg_file: Annotated[str | None, Field(description="Optional CSV written by compute_hrg_thermodynamics, overlaid dashed.")] = None,
    save_pdf: Annotated[bool, Field(description="Also write a vector PDF next to the PNG (for manuscripts).")] = False,
) -> ArtifactResult:
    """Plot the lattice QCD equation of state, optionally with the HRG overlay.

    Use after compute_qcd_eos (and compute_hrg_thermodynamics for the
    overlay). Draws e/T^4, 3p/T^4 and (3/4)s/T^3 vs temperature — color
    marks the quantity, solid = lattice, dashed = HRG — with the
    pseudo-critical temperature band and the Stefan-Boltzmann (free
    quark-gluon gas) limit, which all three quantities share. The
    temperature where the dashed HRG curves peel away from the lattice
    curves is deconfinement made visible. Hot-QCD thermodynamics, not the
    cosmological dark-energy equation of state.
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    _, eos = _read_csv(eos_file, THERMO_COLUMNS)
    hrg = _read_csv(hrg_file, THERMO_COLUMNS)[1] if hrg_file else None
    curves = [("e_div_T4", 1.0, r"$\epsilon/T^4$"),
              ("p_div_T4", 3.0, r"$3p/T^4$"),
              ("s_div_T3", 0.75, r"$\frac{3}{4}\,s/T^3$")]

    with plt.rc_context(pl.rc_params()):
        fig, (ax,) = pl.new_figure()
        for i, (col, scale, _) in enumerate(curves):
            ax.plot(eos["T_MeV"], scale * eos[col], color=pl.PALETTE[i], zorder=3)
            if hrg is not None:
                ax.plot(hrg["T_MeV"], scale * hrg[col], color=pl.PALETTE[i],
                        linestyle="--", zorder=3)
        ax.axhline(SB_E_DIV_T4, color=pl.INK, linewidth=0.9, linestyle=":")
        ax.text(0.99, SB_E_DIV_T4, "Stefan–Boltzmann limit", ha="right",
                va="bottom", transform=ax.get_yaxis_transform(),
                fontsize=9.5, color=pl.MUTED)
        pl.crossover_band(ax, T_CROSSOVER_MEV, T_CROSSOVER_ERR)
        t_lo = min(eos["T_MeV"].min(), hrg["T_MeV"].min() if hrg is not None else np.inf)
        ax.set_xlim(t_lo, eos["T_MeV"].max())
        ax.set_ylim(0, SB_E_DIV_T4 * 1.12)
        ax.set_xlabel(r"$T$ [MeV]")
        ax.set_ylabel(r"$\epsilon/T^4,\ 3p/T^4,\ \frac{3}{4}\,s/T^3$")
        handles = [Line2D([], [], color=pl.PALETTE[i]) for i in range(3)]
        labels = [c[2] for c in curves]
        if hrg is not None:
            handles += [Line2D([], [], color=pl.INK),
                        Line2D([], [], color=pl.INK, linestyle="--")]
            labels += ["lattice QCD (HotQCD)", "hadron resonance gas"]
        ax.legend(handles, labels, loc="lower right", ncol=1)
        plot_path = _outdir(output_dir) / (
            f"qcd_eos_{_slug(eos=eos_file, hrg=hrg_file)}.png")
        files = pl.save(fig, plot_path, save_pdf)
    return ArtifactResult(
        status="success",
        files=files,
        message=("Plotted the lattice QCD EoS"
                 + (" with the HRG overlay" if hrg_file else "") + "."),
        metadata={"crossover_T_MeV": [T_CROSSOVER_MEV, T_CROSSOVER_ERR],
                  "stefan_boltzmann_e_div_T4": round(SB_E_DIV_T4, 3),
                  "hrg_overlaid": hrg_file is not None},
    )


@validate_call
def plot_qcd_speed_of_sound(
    eos_file: Annotated[str, Field(min_length=1, description="CSV written by compute_qcd_eos.")],
    output_dir: Annotated[str, Field(min_length=1, description="Directory where output files are written.")],
    hrg_file: Annotated[str | None, Field(description="Optional CSV written by compute_hrg_thermodynamics, overlaid dashed.")] = None,
    save_pdf: Annotated[bool, Field(description="Also write a vector PDF next to the PNG.")] = False,
) -> ArtifactResult:
    """Plot the QCD speed of sound squared and trace anomaly vs temperature.

    Use after compute_qcd_eos. Two stacked panels: c_s^2(T), whose dip
    near the crossover marks the softest point of the QCD equation of
    state (conformal limit 1/3 marked), and the trace anomaly
    (e-3p)/T^4, whose peak measures the maximal deviation from
    conformality. Optionally overlays the HRG curves (dashed).
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    _, eos = _read_csv(eos_file, THERMO_COLUMNS)
    hrg = _read_csv(hrg_file, THERMO_COLUMNS)[1] if hrg_file else None
    with plt.rc_context(pl.rc_params()):
        fig, (ax1, ax2) = pl.new_figure(2)
        for ax, col, color in ((ax1, "cs2", pl.PALETTE[0]),
                               (ax2, "trace_anomaly", pl.PALETTE[1])):
            ax.plot(eos["T_MeV"], eos[col], color=color, zorder=3)
            if hrg is not None:
                ax.plot(hrg["T_MeV"], hrg[col], color=color, linestyle="--",
                        zorder=3)
        ax1.axhline(1.0 / 3.0, color=pl.INK, linewidth=0.9, linestyle=":")
        ax1.text(0.99, 1.0 / 3.0, r"conformal $c_s^2=1/3$", ha="right",
                 va="bottom", transform=ax1.get_yaxis_transform(),
                 fontsize=9.5, color=pl.MUTED)
        pl.crossover_band(ax1, T_CROSSOVER_MEV, T_CROSSOVER_ERR, label="bottom")
        pl.crossover_band(ax2, T_CROSSOVER_MEV, T_CROSSOVER_ERR, label=None)
        top = max(1.0 / 3.0, np.nanmax(eos["cs2"]),
                  np.nanmax(hrg["cs2"]) if hrg is not None else 0) * 1.12
        ax1.set_ylim(0, top)
        ax1.set_ylabel(r"$c_s^2$")
        ax2.set_ylabel(r"$(\epsilon-3p)/T^4$")
        ax2.set_xlabel(r"$T$ [MeV]")
        if hrg is not None:
            ax1.legend([Line2D([], [], color=pl.INK),
                        Line2D([], [], color=pl.INK, linestyle="--")],
                       ["lattice QCD (HotQCD)", "hadron resonance gas"],
                       loc="lower right")
        plot_path = _outdir(output_dir) / (
            f"qcd_speed_of_sound_{_slug(eos=eos_file, hrg=hrg_file)}.png")
        files = pl.save(fig, plot_path, save_pdf)

    i_min = int(np.argmin(eos["cs2"]))
    return ArtifactResult(
        status="success",
        files=files,
        message="Plotted c_s^2(T) and the trace anomaly.",
        metadata={
            "cs2_minimum": {"T_MeV": round(float(eos["T_MeV"][i_min]), 1),
                            "cs2": round(float(eos["cs2"][i_min]), 4)},
            "trace_anomaly_peak_T_MeV": round(
                float(eos["T_MeV"][int(np.argmax(eos["trace_anomaly"]))]), 1),
            "conformal_limit": 1.0 / 3.0,
        },
    )


@validate_call
def compute_hrg_baryon_cumulants(
    output_dir: Annotated[str, Field(min_length=1, description="Directory where output files are written.")],
    t_min_MeV: Annotated[float, Field(ge=100.0, le=160.0, description="Lowest temperature in MeV.")] = 100.0,
    t_max_MeV: Annotated[float, Field(ge=120.0, le=180.0, description="Highest temperature in MeV.")] = 175.0,
    n_points: Annotated[int, Field(ge=10, le=200, description="Number of temperature points.")] = 40,
    muB_div_T: Annotated[float, Field(ge=0.0, le=2.5, description="Baryon chemical potential over temperature (0 = early universe / LHC; up to ~2.5 for RHIC beam-energy-scan energies).")] = 0.0,
) -> ArtifactResult:
    """Compute baryon-number susceptibilities chi_2^B, chi_4^B in the HRG model.

    Hadron-resonance-gas PREDICTION only — this server holds no lattice
    cumulant data. Writes a CSV with columns T_MeV, chi2B, chi4B,
    ratio_chi4B_chi2B. In this HRG (baryons in the Boltzmann
    approximation) chi4B/chi2B = 1 EXACTLY at every T and muB, because
    every baryon carries |B| = 1; for a free quark gas it is
    2/(3 pi^2) ~ 0.068 (quarks carry B = 1/3). Lattice QCD and heavy-ion
    fluctuation measurements (STAR/ALICE) fall from the HRG value toward
    the quark value above T_pc — quote those from the literature, not
    from this tool. Pass the CSV to plot_hrg_baryon_cumulants.
    """
    if t_min_MeV >= t_max_MeV:
        raise ValueError("t_min_MeV must be smaller than t_max_MeV.")
    T = np.linspace(t_min_MeV, t_max_MeV, n_points)
    chi = hrg_charge_cumulants(T, orders=[2, 4], muB_div_T=muB_div_T)
    ratio = chi["chi4B"] / chi["chi2B"]
    csv_path = _outdir(output_dir) / (
        "hrg_baryon_cumulants_"
        f"{_slug(t0=t_min_MeV, t1=t_max_MeV, n=n_points, mu=muB_div_T)}.csv")
    _write_csv(csv_path, f"HRG baryon-number cumulants, mu_B/T = {muB_div_T:g}",
               ["T_MeV", "chi2B", "chi4B", "ratio_chi4B_chi2B"],
               zip(T, chi["chi2B"], chi["chi4B"], ratio, strict=True))
    return ArtifactResult(
        status="success",
        files=[str(csv_path)],
        message=(
            f"Computed HRG chi2B and chi4B on {n_points} points in "
            f"[{t_min_MeV:g}, {t_max_MeV:g}] MeV at muB/T = {muB_div_T:g}."
        ),
        metadata={
            "muB_div_T": muB_div_T,
            "chi2B_at_Tmin": round(float(chi["chi2B"][0]), 5),
            "chi2B_at_Tmax": round(float(chi["chi2B"][-1]), 4),
            "ratio_chi4B_chi2B_range": [round(float(ratio.min()), 4),
                                        round(float(ratio.max()), 4)],
            "free_quark_gas_ratio": round(SB_CHI4_DIV_CHI2_B, 4),
            "note": ("HRG ratio is 1 by construction (Boltzmann baryons); "
                     "lattice/experiment depart from it above T_pc"),
            "reference": "HRG from QMHRG2020, Bollweg et al. (HotQCD), PRD 104, 074512 (2021)",
        },
    )


@validate_call
def plot_hrg_baryon_cumulants(
    cumulants_file: Annotated[str, Field(min_length=1, description="CSV written by compute_hrg_baryon_cumulants.")],
    output_dir: Annotated[str, Field(min_length=1, description="Directory where output files are written.")],
    save_pdf: Annotated[bool, Field(description="Also write a vector PDF next to the PNG.")] = False,
) -> ArtifactResult:
    """Plot HRG baryon-number susceptibilities and their kurtosis ratio.

    Use after compute_hrg_baryon_cumulants. Top panel: chi2B and chi4B vs
    temperature (log scale). Bottom panel: chi4B/chi2B with the two
    reference values that frame the deconfinement signal — 1 (hadron gas,
    |B| = 1 carriers) and 2/(3 pi^2) ~ 0.068 (free quarks, B = 1/3).
    Shows the HRG baseline only; no lattice data are drawn.
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    source, data = _read_csv(
        cumulants_file, ["T_MeV", "chi2B", "chi4B", "ratio_chi4B_chi2B"]
    )
    with plt.rc_context(pl.rc_params()):
        fig, (ax1, ax2) = pl.new_figure(2, height_ratios=[1.6, 1])
        ax1.plot(data["T_MeV"], data["chi2B"], color=pl.PALETTE[0],
                 label=r"$\chi_2^B$", zorder=3)
        ax1.plot(data["T_MeV"], data["chi4B"], color=pl.PALETTE[1],
                 linestyle="--", label=r"$\chi_4^B$", zorder=4)
        ax1.set_yscale("log")
        ax1.set_ylabel(r"$\chi_n^B$ (HRG)")
        ax1.legend(loc="upper left")
        ax2.plot(data["T_MeV"], data["ratio_chi4B_chi2B"], color=pl.PALETTE[2],
                 zorder=3)
        for value, text in ((1.0, "hadron gas"),
                            (SB_CHI4_DIV_CHI2_B, r"free quarks $2/(3\pi^2)$")):
            ax2.axhline(value, color=pl.INK, linewidth=0.9, linestyle=":")
            ax2.text(0.01, value, text, ha="left", va="bottom",
                     transform=ax2.get_yaxis_transform(), fontsize=9.5,
                     color=pl.MUTED)
        ax2.set_ylim(0, 1.25)
        ax2.set_ylabel(r"$\chi_4^B/\chi_2^B$")
        ax2.set_xlabel(r"$T$ [MeV]")
        pl.crossover_band(ax1, T_CROSSOVER_MEV, T_CROSSOVER_ERR, label="bottom")
        pl.crossover_band(ax2, T_CROSSOVER_MEV, T_CROSSOVER_ERR, label=None)
        ax1.set_title(pl.wrap(source, 60), loc="left", fontsize=10.5,
                      color=pl.MUTED)
        plot_path = _outdir(output_dir) / (
            f"hrg_baryon_cumulants_{_slug(f=cumulants_file)}.png")
        files = pl.save(fig, plot_path, save_pdf)
    return ArtifactResult(
        status="success",
        files=files,
        message="Plotted HRG chi2B, chi4B and their kurtosis ratio.",
        metadata={"source": source,
                  "free_quark_gas_ratio": round(SB_CHI4_DIV_CHI2_B, 4)},
    )


@validate_call
def compute_qcd_running_coupling(
    output_dir: Annotated[str, Field(min_length=1, description="Directory where output files are written.")],
    nf: Annotated[int, Field(ge=3, le=6, description="Number of active quark flavors.")] = 5,
    lambda_MeV: Annotated[float, Field(ge=100.0, le=400.0, description="Lambda_MSbar in MeV; 210 gives alpha_s(M_Z) ~ 0.117 at nf=5, ~226 reproduces the world average 0.118.")] = 210.0,
    mu_min_MeV: Annotated[float, Field(ge=500.0, description="Lowest scale in MeV (must stay well above Lambda).")] = 1000.0,
    mu_max_MeV: Annotated[float, Field(le=1.0e7, description="Highest scale in MeV.")] = 1.0e6,
    n_points: Annotated[int, Field(ge=10, le=500, description="Number of grid points.")] = 120,
    save_pdf: Annotated[bool, Field(description="Also write a vector PDF next to the PNG.")] = False,
) -> ArtifactResult:
    """Compute and plot the running strong coupling alpha_s(mu) at two loops.

    Writes a CSV (columns mu_MeV, alpha_s) and a log-x PNG showing
    asymptotic freedom, with alpha_s(M_Z) marked when M_Z is in range.
    MS-bar scheme, AnalysisToolbox beta-function coefficients; fixed nf
    (no flavor thresholds).
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    if mu_min_MeV >= mu_max_MeV:
        raise ValueError("mu_min_MeV must be smaller than mu_max_MeV.")
    mu = np.logspace(np.log10(mu_min_MeV), np.log10(mu_max_MeV), n_points)
    alpha = alpha_s_two_loop(mu, nf=nf, lambda_MeV=lambda_MeV)

    outdir = _outdir(output_dir)
    slug = _slug(nf=nf, lam=lambda_MeV, m0=mu_min_MeV, m1=mu_max_MeV, n=n_points)
    csv_path = outdir / f"qcd_running_coupling_{slug}.csv"
    _write_csv(csv_path, f"2-loop alpha_s, nf={nf}, Lambda={lambda_MeV:g} MeV",
               ["mu_MeV", "alpha_s"], zip(mu, alpha, strict=True))

    m_z = 91187.6
    has_mz = mu_min_MeV <= m_z <= mu_max_MeV
    with plt.rc_context(pl.rc_params()):
        fig, (ax,) = pl.new_figure()
        ax.semilogx(mu / 1000.0, alpha, color=pl.PALETTE[0], zorder=3,
                    label=rf"2-loop $\overline{{\rm MS}}$, $n_f={nf}$, "
                          rf"$\Lambda={lambda_MeV:g}$ MeV")
        if has_mz:
            a_mz = float(alpha_s_two_loop(np.array([m_z]), nf, lambda_MeV)[0])
            ax.plot([m_z / 1000.0], [a_mz], "o", color=pl.PALETTE[1],
                    markersize=7, zorder=4)
            ax.annotate(rf"$\alpha_s(M_Z) = {a_mz:.4f}$", (m_z / 1000.0, a_mz),
                        textcoords="offset points", xytext=(8, 10))
        ax.set_xlabel(r"$\mu$ [GeV]")
        ax.set_ylabel(r"$\alpha_s(\mu)$")
        ax.legend(loc="upper right")
        files = pl.save(fig, outdir / f"qcd_running_coupling_{slug}.png",
                        save_pdf)

    metadata: dict[str, Any] = {
        "nf": nf,
        "lambda_MeV": lambda_MeV,
        "scheme": "MS-bar, 2-loop, fixed nf",
        "pdg_world_average_alpha_s_MZ": 0.1180,
    }
    if has_mz:
        metadata["alpha_s_at_MZ"] = round(a_mz, 4)
    return ArtifactResult(
        status="success",
        files=[str(csv_path)] + files,
        message=(
            f"Computed 2-loop alpha_s for nf={nf} over "
            f"[{mu_min_MeV:g}, {mu_max_MeV:g}] MeV."
        ),
        metadata=metadata,
    )
