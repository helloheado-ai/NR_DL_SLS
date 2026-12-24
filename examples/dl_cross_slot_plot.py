"""Figures and Markdown tables for docs/results-dl-cross-slot.md.

    python examples/dl_cross_slot_plot.py --lls results/dl_cross_slot \
        --system results/dl_cross_slot/system --out docs
"""

from __future__ import annotations

import argparse
import glob
import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

# categorical palette of the UL long-PUSCH figures, plus a sixth slot
C = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#7c5cd6"]
TEXT, GRID = "#191919", "#e6e6e6"
REF = "Rep x2, pos1"
KEY = ["1 slot, pos1", "Rep x2, pos1, chase", "Rep x2, pos1",
       "Rep x2, pos1, joint CE", "Cross 24, 3 DM-RS", "Cross 26, 2 DM-RS"]
ORDER = ["1 slot, pos1", "Rep x2, pos1", "Rep x2, pos1, chase",
         "Rep x2, pos1, joint CE", "Cross 24, 3 DM-RS", "Cross 26, 2 DM-RS"]


def load(d, name):
    p = os.path.join(d, name + ".json")
    return json.load(open(p)) if os.path.exists(p) else None


def style(ax):
    ax.grid(True, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#999999")
    ax.tick_params(colors=TEXT, labelsize=9)


# ---------------------------------------------------------------- link level

def bler_figure(d, out):
    fig, grid = plt.subplots(2, 3, figsize=(13, 8.2), sharey=True)
    for (ax, sp, mcs) in [(grid[i, j], sp, m) for i, m in enumerate((5, 9))
                          for j, sp in enumerate((3, 30, 120))]:
        r = load(d, f"mcs{mcs}_{sp}kmh")
        if r is None:
            continue
        by = {c["scheme"]: c for c in r["curves"]}
        for col, name in zip(C, KEY):
            c = by[name]
            ax.semilogy(c["snr_db"], [max(b, 1e-3) for b in c["bler"]], color=col,
                        lw=2, marker="o", ms=4, label=name)
        ax.axhline(0.1, color="#999999", lw=1, ls="--")
        ax.set_title(f"MCS {mcs} (TBS {r['tbs']}), {sp} km/h "
                     f"(f_D = {r['doppler_hz']:.0f} Hz)", color=TEXT, fontsize=10)
        ax.set_xlabel("SNR per UE receive antenna (dB)", color=TEXT, fontsize=9)
        ax.set_ylim(1e-3, 1)
        style(ax)
    for ax in grid[:, 0]:
        ax.set_ylabel("BLER", color=TEXT, fontsize=9)
    grid[0, 0].legend(frameon=False, fontsize=8, loc="lower left")
    fig.suptitle("Fixed TBS on 10 PRB over two slots (PDSCH, QPSK, CP-OFDM, 1 layer, "
                 "4 UE Rx, TDL-C 300 ns, 3.5 GHz, 30 kHz)", color=TEXT, fontsize=11)
    fig.tight_layout()
    fig.savefig(os.path.join(out, "dl-cross-slot-bler.png"), dpi=150)


def gain_table(d, mcs):
    names = None
    head, rows = [], {}
    for s in ("3kmh_idealce", "3kmh", "30kmh", "120kmh"):
        r = load(d, f"mcs{mcs}_{s}")
        if r is None:
            continue
        by = {c["scheme"]: c for c in r["curves"]}
        names = names or list(by)
        head.append(s.replace("kmh", " km/h").replace("_idealce", ", ideal CE"))
        ref = by[REF]["snr10"]
        for n in by:
            v = by[n]["snr10"]
            rows.setdefault(n, []).append(
                f"{v:.2f}" if n == REF else f"{v:.2f} ({ref - v:+.2f})")
    lines = ["| Scheme | " + " | ".join(head) + " |", "| --- |" + " --- |" * len(head)]
    for n in names or []:
        lines.append(f"| {n} | " + " | ".join(rows[n]) + " |")
    return "\n".join(lines)


def rate_table(d):
    r = load(d, "mcs5_3kmh")
    lines = ["| Scheme | PDSCH symbols / 28 | DM-RS symbols | coded bits | "
             "effective code rate |", "| --- | --- | --- | --- | --- |"]
    from nrsls.lls.cross_slot_pdsch import scheme_by_name
    for c in r["curves"]:
        s = scheme_by_name(c["scheme"])
        lines.append(f"| {c['scheme']} | {s.n_symbols} | {c['n_dmrs']} | "
                     f"{c['coded_bits']} | {c['code_rate']:.3f} |")
    return "\n".join(lines)


# -------------------------------------------------------------- system level

def load_system(d):
    out = {}
    for p in glob.glob(os.path.join(d, "*.json")):
        r = json.load(open(p))
        out[r["scheme"]] = r
    return out


def _per_drop(r):
    nd = r["drops"]
    return (np.array(r["ue_se"]).reshape(nd, -1),
            np.array(r["coverage_ue"], bool).reshape(nd, -1))


def bootstrap_gain(runs, n, stat, ref=REF, b=2000, seed=0):
    """Paired bootstrap over drops: 90 % interval of stat(scheme) -
    stat(ref) (``stat`` maps the coverage-UE SE samples to a number); the
    same resampled drops for both."""
    rng = np.random.default_rng(seed)
    ta, ca = _per_drop(runs[n])
    tr, cr = _per_drop(runs[ref])
    nd = ta.shape[0]
    g = []
    for _ in range(b):
        i = rng.integers(0, nd, nd)
        g.append(stat(ta[i][ca[i]]) - stat(tr[i][cr[i]]))
    return np.percentile(g, [5, 95])


def system_table(runs):
    ref = runs.get(REF)
    bw = next(iter(runs.values()))["bandwidth_hz"]
    lines = ["| Scheme | Cell throughput (Mbit/s) | Other UEs, mean (kbit/s) | "
             "Coverage UEs 10th pct | 20th pct | median | mean | "
             "TBS per grant (bits) | RBs per grant | first-tx BLER | residual BLER |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    rt = np.array(ref["ue_se"]) * bw / 1e3 if ref else None
    rcu = np.array(ref["coverage_ue"], bool) if ref else None
    for n in ORDER:
        if n not in runs:
            continue
        r = runs[n]
        t = np.array(r["ue_se"]) * bw / 1e3
        cu = np.array(r["coverage_ue"], bool)
        tc = t[cu]

        def fmt(v, base):
            if base is None or n == REF or base == 0:
                return f"{v:.0f}"
            return f"{v:.0f} ({100 * (v / base - 1):+.0f} %)"

        def pct(p):
            return fmt(np.percentile(tc, p), np.percentile(rt[rcu], p) if ref else None)

        lines.append(
            f"| {n} | {r['cell_se'] * bw / 1e6:.2f} | "
            f"{fmt(t[~cu].mean(), rt[~rcu].mean() if ref else None)} | "
            f"{pct(10)} | {pct(20)} | {pct(50)} | "
            f"{fmt(tc.mean(), rt[rcu].mean() if ref else None)} | "
            f"{r['coverage_mean_tbs']:.0f} | {r['coverage_mean_rbs']:.1f} | "
            f"{r['coverage_bler_first']:.3f} | {r['coverage_residual']:.4f} |")
    return "\n".join(lines)


def outage_table(runs):
    bw = next(iter(runs.values()))["bandwidth_hz"]
    lines = ["| Scheme | < 1 kbit/s | < 10 kbit/s | < 50 kbit/s | < 100 kbit/s |",
             "| --- | --- | --- | --- | --- |"]
    for n in ORDER:
        if n not in runs:
            continue
        r = runs[n]
        tc = (np.array(r["ue_se"]) * bw / 1e3)[np.array(r["coverage_ue"], bool)]
        lines.append(f"| {n} | " + " | ".join(f"{100 * np.mean(tc < x):.1f} %"
                                              for x in (1, 10, 50, 100)) + " |")
    return "\n".join(lines)


def cdf_figure(runs, out, name="dl-cross-slot-system-cdf.png", note=""):
    bw = next(iter(runs.values()))["bandwidth_hz"]
    fig, (a0, a1) = plt.subplots(1, 2, figsize=(10, 4.4))
    n_ue = 0
    for col, n in zip(C, KEY):
        if n not in runs:
            continue
        r = runs[n]
        cu = np.array(r["coverage_ue"], bool)
        n_ue = int(cu.sum())
        t = np.sort(np.array(r["ue_se"])[cu] * bw / 1e3)
        y = np.arange(1, t.size + 1) / t.size
        a0.step(np.r_[0, t], np.r_[0, y], where="post", color=col, lw=1.8, label=n)
        a1.step(np.r_[1, np.maximum(t, 1)], np.r_[0, y], where="post", color=col,
                lw=1.8, label=n)
    a0.set_xlim(0, 1000)
    a0.set_ylim(0, 1)
    a0.set_xlabel("UE throughput (kbit/s)", color=TEXT, fontsize=9)
    a0.set_title("Full CDF", color=TEXT, fontsize=10)
    a1.set_xscale("log")
    a1.set_xlim(1, 300)
    a1.set_ylim(0, 0.4)
    a1.set_xlabel("UE throughput (kbit/s), log scale (UEs below 1 kbit/s at 1)",
                  color=TEXT, fontsize=9)
    a1.set_title("Cell-edge tail (lowest 40 %)", color=TEXT, fontsize=10)
    for ax in (a0, a1):
        ax.set_ylabel("CDF", color=TEXT, fontsize=9)
        style(ax)
    a0.legend(frameon=False, fontsize=8, loc="lower right")
    r0 = next(iter(runs.values()))
    fig.suptitle(f"Downlink throughput of the UEs in coverage mode ({r0['drops']} drops, "
                 f"about {n_ue} UEs per scheme){note}", color=TEXT, fontsize=10)
    fig.tight_layout()
    fig.savefig(os.path.join(out, name), dpi=150)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lls", default="results/dl_cross_slot")
    ap.add_argument("--system", default="results/dl_cross_slot/system")
    ap.add_argument("--out", default="docs")
    ap.add_argument("--cdf-name", default="dl-cross-slot-system-cdf.png")
    ap.add_argument("--cdf-note", default="")
    a = ap.parse_args()
    bler_figure(a.lls, a.out)
    print(rate_table(a.lls))
    for m in (2, 5, 9):
        print(f"\nMCS {m}\n")
        print(gain_table(a.lls, m))
    runs = load_system(a.system)
    if runs:
        print()
        print(system_table(runs))
        print()
        print(outage_table(runs))
        print()
        bw = next(iter(runs.values()))["bandwidth_hz"]
        stats = {"outage < 1 kbit/s (points)": lambda x: 100 * np.mean(x * bw < 1e3),
                 "p20 (kbit/s)": lambda x: np.percentile(x, 20) * bw / 1e3,
                 "mean (kbit/s)": lambda x: x.mean() * bw / 1e3}
        for n in ORDER:
            if n in runs and n != REF and REF in runs:
                for k, f in stats.items():
                    lo, hi = bootstrap_gain(runs, n, f)
                    print(f"{n:24s} {k}: 90 % interval of the change {lo:+.1f} .. {hi:+.1f}")
        cdf_figure(runs, a.out, a.cdf_name, a.cdf_note)
        r = next(iter(runs.values()))
        print("coverage share", np.mean(r["coverage_ue"]))


if __name__ == "__main__":
    main()
