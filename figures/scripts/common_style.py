"""Unified plotting style: colorblind-safe and black-and-white print readable."""
import gzip
from pathlib import Path
import matplotlib as mpl
import matplotlib.pyplot as plt

DATA = Path(__file__).resolve().parents[2] / "data"
S2 = DATA / "Supplementary_Data_S2.csv.gz"


def open_csv(path):
    """Read either a deposited CSV or its lossless compressed copy."""
    opener = gzip.open if path.suffix == ".gz" else open
    return opener(path, "rt", encoding="utf-8-sig", newline="")


GOALS = ("VT", "EC", "MMC", "CEV", "CC")
GOAL_LABELS = {
    "VT": r"$\mathit{VT}$",
    "EC": r"$\mathit{EC}$",
    "MMC": r"$\mathit{MMC}$",
    "CEV": r"$\mathit{CEV}$",
    "CC": r"$\mathit{CC}$",
}
CAPS = (10, 30, 60, 120)
ROUTES = ("R01", "R02", "R03", "R04", "R05", "R06")
PERIODS = ("JUL25", "SEP25", "DEC25", "MAR26")
PERIOD_LABELS = {
    "JUL25": "Jul 2025",
    "SEP25": "Sep 2025",
    "DEC25": "Dec 2025",
    "MAR26": "Mar 2026",
}

# Dual color + linestyle + marker encoding (Okabe-Ito colorblind-safe & 1-to-1 across Figures 4-9 & S1-S8).
ARM_STYLE = {
    "CB": dict(label="ST-DFSO", color="#e66100", ls="-", marker="o", ms=5.5, lw=1.9, mfc="#e66100", mec="#e66100"),
    "ILS": dict(label="window ILS", color="#303030", ls=(0, (4.5, 1.4, 1.2, 1.4)), marker="s", ms=5.0, lw=1.55, mfc="#303030", mec="#303030"),
    "IAFSA": dict(label="IAFSA", color="#0072b2", ls="--", marker="^", ms=5.5, lw=1.4, mfc="white", mec="#0072b2"),
    "ACO": dict(label="ACO", color="#009e73", ls="-.", marker="D", ms=4.8, lw=1.4, mfc="white", mec="#009e73"),
    "initial": dict(label="Initial route", color="#cc79a7", ls=":", marker=None, ms=0, lw=1.2, mfc="none", mec="#cc79a7"),
}

CONTROL_STYLE = {
    "ILS": dict(label="vs window ILS", color="#303030", ls="-", marker="s", ms=5.2, lw=2.0, mfc="#303030", mec="#303030"),
    "IAFSA": dict(label="vs IAFSA", color="#0072b2", ls="--", marker="^", ms=5.5, lw=1.55, mfc="white", mec="#0072b2"),
    "ACO": dict(label="vs ACO", color="#009e73", ls="-.", marker="D", ms=4.8, lw=1.5, mfc="white", mec="#009e73"),
}


def apply_plot_style():
    mpl.rcParams.update({
        "font.family": "serif",
        "font.serif": ["Times New Roman", "DejaVu Serif"],
        "mathtext.fontset": "stix",
        "font.size": 9.5,
        "axes.titlesize": 10.0,
        "axes.labelsize": 9.5,
        "xtick.labelsize": 8.5,
        "ytick.labelsize": 8.5,
        "legend.fontsize": 8.5,
        "axes.linewidth": 0.8,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "grid.color": "#D6D6D6",
        "grid.linestyle": ":",
        "grid.linewidth": 0.6,
        "savefig.dpi": 600,
        "savefig.bbox": "tight",
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
    })


def save_figure(fig, out_dir: Path, stem: str):
    out_dir.mkdir(parents=True, exist_ok=True)
    png_path = out_dir / f"{stem}.png"
    pdf_path = out_dir / f"{stem}.pdf"
    fig.savefig(png_path, dpi=600)
    fig.savefig(pdf_path)
    plt.close(fig)
    return png_path, pdf_path
