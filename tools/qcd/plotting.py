"""Publication-style figure helpers shared by the plotting tools.

Same conventions as the other HEP-KE MCP servers:
- NO system LaTeX (hosted VMs have no TeX): math is matplotlib mathtext
  with the STIX fonts that ship with matplotlib (Times-like, journal look).
- Nothing overflows the canvas: short axis labels, wrapped titles,
  constrained layout, legends moved below the axes when they get long.
- Colors: fixed-order, colorblind-validated palette (Okabe-Ito derived;
  adjacent-pair CVD dE >= 11), always paired with distinct linestyles so
  identity is never carried by color alone.
"""

import re
from pathlib import Path

PALETTE = ["#0072B2", "#D55E00", "#009E73", "#882255",
           "#B8860B", "#CC79A7", "#6B4C9A", "#E07B39"]
LINESTYLES = ["-", "--", "-.", ":"]
INK = "#222222"
MUTED = "#6b6b6b"
BAND = "#9a9a9a"


def rc_params(base_size: float = 12.0) -> dict:
    return {
        "font.family": "serif",
        "font.serif": ["STIXGeneral", "DejaVu Serif"],
        "mathtext.fontset": "stix",
        "font.size": base_size,
        "axes.labelsize": base_size + 1,
        "axes.titlesize": base_size + 1,
        "legend.fontsize": base_size - 1.5,
        "xtick.labelsize": base_size - 0.5,
        "ytick.labelsize": base_size - 0.5,
        "axes.linewidth": 0.9,
        "axes.edgecolor": INK,
        "axes.labelcolor": INK,
        "text.color": INK,
        "xtick.color": INK,
        "ytick.color": INK,
        "xtick.direction": "in",
        "ytick.direction": "in",
        "xtick.top": True,
        "ytick.right": True,
        "xtick.minor.visible": True,
        "ytick.minor.visible": True,
        "xtick.major.size": 5,
        "ytick.major.size": 5,
        "xtick.minor.size": 2.5,
        "ytick.minor.size": 2.5,
        "lines.linewidth": 1.8,
        "legend.frameon": False,
        "legend.handlelength": 2.6,
        "savefig.dpi": 200,
        "axes.unicode_minus": True,
    }


def wrap(text: str, width: int) -> str:
    """Wrap text without breaking inside $...$ math spans."""
    if len(text) <= width:
        return text
    lines, current = [], ""
    for tok in re.findall(r"\$[^$]*\$|\S+", text):
        candidate = f"{current} {tok}".strip()
        visible = len(re.sub(r"\\[a-zA-Z]+|[{}$^_\\]", "", candidate))
        if visible > width and current:
            lines.append(current)
            current = tok
        else:
            current = candidate
    lines.append(current)
    return "\n".join(lines)


def new_figure(n_panels: int = 1, height_ratios=None):
    """Figure + axes list in the house style (call inside rc_context)."""
    import matplotlib.pyplot as plt

    if n_panels == 1:
        fig, ax = plt.subplots(figsize=(6.8, 4.6), layout="constrained")
        return fig, [ax]
    fig, axes = plt.subplots(
        n_panels, 1, figsize=(6.8, 3.1 + 2.6 * (n_panels - 1)), sharex=True,
        layout="constrained",
        gridspec_kw={"height_ratios": height_ratios or [1] * n_panels})
    return fig, list(axes)


def crossover_band(ax, t_c: float, err: float, label: str | None = "top") -> None:
    """Shade T_pc +/- err; label it at the 'top' or 'bottom' of the axes
    (pick the side the curves leave empty), or None for no label."""
    ax.axvspan(t_c - err, t_c + err, color=BAND, alpha=0.35, linewidth=0,
               zorder=1)
    if label:
        y, va = (0.97, "top") if label == "top" else (0.03, "bottom")
        ax.text(t_c + err + 2, y, rf"$T_{{pc}}={t_c:g}\pm{err:g}$ MeV",
                transform=ax.get_xaxis_transform(), ha="left", va=va,
                fontsize=9.5, color=MUTED)


def save(fig, path: Path, save_pdf: bool = False) -> list[str]:
    import matplotlib.pyplot as plt

    files = [str(path)]
    fig.savefig(path, bbox_inches="tight", pad_inches=0.08, facecolor="white")
    if save_pdf:
        pdf = path.with_suffix(".pdf")
        fig.savefig(pdf, bbox_inches="tight", pad_inches=0.08)
        files.append(str(pdf))
    plt.close(fig)
    return files
