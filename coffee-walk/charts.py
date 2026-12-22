"""data/sweep.csv -> spill_map.png, cups.png   (static images; every value is a simulation result)"""
import csv, os, math
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.colors import LinearSegmentedColormap
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE)
font_manager.fontManager.addfont("/System/Library/Fonts/Helvetica.ttc")
plt.rcParams["font.family"] = font_manager.FontProperties(fname="/System/Library/Fonts/Helvetica.ttc").get_name()
BG = "#F4F2EE"; INK = "#111111"; INK2 = "#5E5A55"; GRID = "#DAD6CF"; RED = "#E8452C"
CUP_COL = {"narrow": "#257de0", "standard": "#00a888", "wide": "#E8452C"}     # validated on #F4F2EE (dataviz validator)
CUP_LABEL = {"narrow": "narrow 6 x 10 cm", "standard": "standard 7 x 10 cm", "wide": "wide 9 x 8 cm"}
SEQ = LinearSegmentedColormap.from_list("spill", ["#FBEDE8", "#F2A898", RED, "#8E1F10"])
G = 9.81

def rows():
    R = []
    for r in csv.DictReader(open("data/sweep.csv")):
        for k in ("fill_pct", "step_freq", "spilled_ml", "slosh_analytic_hz", "deficit_ml"): r[k] = float(r[k])
        r["first_spill_step"] = int(r["first_spill_step"]); r["crossed_wall"] = int(r["crossed_wall"]); R.append(r)
    return R

FILLS = [70.0, 80.0, 85.0, 90.0, 95.0]
FREQS = [1.4, 1.6, 1.8, 2.0, 2.2, 2.4]
PALE = "#F7DDD6"

def spill_map(R, sim_freq_factor, noise_ml):
    cups = ["narrow", "standard", "wide"]
    S = [r for r in R if r["noise"] == "low" and r["seed"] == "1" and r["phase"] in ("A", "B")]
    vmax = max([r["spilled_ml"] for r in S] + [noise_ml * 2])
    fig, axs = plt.subplots(1, 3, figsize=(15, 6.4), dpi=140, facecolor=BG, sharey=True)
    xpos = lambda f: (f - 1.4) / 0.2
    for ax, cup in zip(axs, cups):
        C = [r for r in S if r["cup"] == cup]
        ax.set_facecolor(BG)
        for r in C:
            x = xpos(r["step_freq"]); y = FILLS.index(r["fill_pct"]); v = r["spilled_ml"]; c = r["spill_class"]
            col = "#FFFFFF" if c == "none" else (PALE if c == "small" else SEQ(0.25 + 0.75 * min(1.0, (v - noise_ml) / max(1e-9, vmax - noise_ml))))
            ax.add_patch(plt.Rectangle((x - 0.47, y - 0.45), 0.94, 0.90, facecolor=col, edgecolor="none"))
            dark = c == "clear" and (v - noise_ml) / max(1e-9, vmax - noise_ml) > 0.35
            txt = "0" if c == "none" else (f"<{noise_ml:.0f}" if c == "small" else f"{v:.0f}")
            ax.text(x, y + 0.08, txt, ha="center", va="center", fontsize=12.5, color="#FFFFFF" if dark else INK, fontweight="bold")
            if r["first_spill_step"] > 0:
                ax.text(x, y - 0.27, f"step {r['first_spill_step']}", ha="center", va="center", fontsize=7.5, color="#FFFFFF" if dark else INK2)
        f_an = np.mean([r["slosh_analytic_hz"] for r in C if r["fill_pct"] == 85.0])
        # markers above the grid: the step rate at which the step rhythm is half the slosh rhythm
        xr, xs = xpos(f_an / 2), xpos(f_an * sim_freq_factor / 2)
        ax.plot([xr], [4.6], marker="v", ms=9, color=INK, clip_on=False); ax.plot([xs], [4.6], marker="v", ms=9, mfc=BG, mec=INK, mew=1.4, clip_on=False)
        ax.text(xr + 0.14, 4.66, f"real cup: step = half the slosh\n{f_an / 2:.2f} steps/s", fontsize=7.8, color=INK, va="bottom", ha="left")
        ax.text(xs - 0.14, 4.66, f"simulated cup\n{f_an * sim_freq_factor / 2:.2f} steps/s", fontsize=7.8, color=INK2, va="bottom", ha="right")
        ax.set_xlim(-1.35, 5.6); ax.set_ylim(-0.55, 5.25)
        ax.set_xticks(range(6)); ax.set_xticklabels([f"{f:.1f}" for f in FREQS]); ax.set_yticks(range(5)); ax.set_yticklabels([f"{f:.0f} %" for f in FILLS])
        ax.set_title(CUP_LABEL[cup], fontsize=13, color=INK, loc="left", pad=10, fontweight="bold")
        ax.set_xlabel("steps per second", fontsize=10.5, color=INK2)
        for sp in ax.spines.values(): sp.set_visible(False)
        ax.tick_params(colors=INK2, length=0, labelsize=10)
    axs[0].set_ylabel("how full the cup is", fontsize=10.5, color=INK2)
    fig.suptitle("SIM: coffee spilled in 20 steps, mL   (small text: step of the first drop over the rim)", fontsize=15, color=INK, x=0.012, ha="left", y=0.985, fontweight="bold")
    fig.text(0.012, 0.012, f"{len(S)} Mantaflow runs (noise low, seed 1). 0 = nothing crossed the rim.  <{noise_ml:.0f} = coffee crossed the rim, but the amount is below what this simulation can measure "
             f"(its own volume drift is up to {noise_ml:.0f} mL).  Empty = not simulated.", fontsize=8.5, color=INK2, ha="left")
    fig.tight_layout(rect=(0, 0.03, 1, 0.95))
    fig.savefig("spill_map.png", facecolor=BG); plt.close(fig)

def cups_chart(R, noise_ml):
    S = [r for r in R if r["seed"] == "1" and r["phase"] in ("A", "B")]
    panels = [(85.0, "low"), (95.0, "low"), (95.0, "high")]
    ymax = max([r["spilled_ml"] for r in S if (r["fill_pct"], r["noise"]) in panels] + [noise_ml * 2]) * 1.1
    fig, axs = plt.subplots(1, 3, figsize=(15, 5.8), dpi=140, facecolor=BG, sharey=True)
    for ax, (fill, noise) in zip(axs, panels):
        ax.set_facecolor(BG)
        ax.axhspan(0, noise_ml, color="#E9E5DE", lw=0)
        if (fill, noise) == panels[-1]:
            ax.text(2.68, noise_ml * 0.5, "grey band:\ntoo small to measure", ha="right", va="center", fontsize=8.5, color=INK2)
        ends = []
        for cup in ("narrow", "standard", "wide"):
            C = sorted([r for r in S if r["cup"] == cup and r["fill_pct"] == fill and r["noise"] == noise], key=lambda r: r["step_freq"])
            if not C: continue
            x = [r["step_freq"] for r in C]; y = [r["spilled_ml"] for r in C]
            ax.plot(x, y, color=CUP_COL[cup], lw=2, zorder=3, label=CUP_LABEL[cup])
            for r in C:
                ax.plot([r["step_freq"]], [r["spilled_ml"]], marker="o", ms=8, mec=CUP_COL[cup], mew=1.8, mfc=(CUP_COL[cup] if r["spill_class"] == "clear" else BG), zorder=4)
            ends.append([y[-1], cup, x[-1]])
        ends.sort(); gap = ymax * 0.06
        for k in range(1, len(ends)):
            if ends[k][0] - ends[k - 1][0] < gap: ends[k][0] = ends[k - 1][0] + gap
        for yv, cup, xe in ends:
            ax.text(xe + 0.07, yv, cup, fontsize=10, color=INK, va="center", ha="left")
        ax.set_xlim(1.32, 2.72); ax.set_ylim(-ymax * 0.03, ymax)
        ax.set_xticks(FREQS)
        ax.set_title(f"{fill:.0f} % full, {'steady hand' if noise == 'low' else 'shaky hand'} (noise {noise})", fontsize=12.5, color=INK, loc="left", pad=8, fontweight="bold")
        ax.set_xlabel("steps per second", fontsize=10.5, color=INK2)
        ax.grid(axis="y", color=GRID, lw=0.8); ax.set_axisbelow(True)
        for sp in ax.spines.values(): sp.set_visible(False)
        ax.tick_params(colors=INK2, length=0, labelsize=10)
    axs[0].set_ylabel("spilled in 20 steps, mL (SIM)", fontsize=10.5, color=INK2)
    axs[0].legend(loc="upper left", frameon=False, fontsize=9.5, labelcolor=INK)
    fig.suptitle("SIM: which cup spills more", fontsize=15, color=INK, x=0.012, ha="left", y=0.985, fontweight="bold")
    fig.text(0.012, 0.012, f"Mantaflow runs, seed 1, 20 steps from standstill. Filled dot = measurable spill; open dot = nothing crossed the rim (0) or the amount is below the simulation's volume drift ({noise_ml:.0f} mL).",
             fontsize=8.5, color=INK2, ha="left")
    fig.tight_layout(rect=(0, 0.03, 1, 0.95))
    fig.savefig("cups.png", facecolor=BG); plt.close(fig)

if __name__ == "__main__":
    import json
    R = rows()
    v = json.load(open("data/step1/validation.json"))
    k = v["f_sim_hz"] / v["f_analytic_hz"]
    noise_ml = json.load(open("data/noise.json"))["noise"]["noise_ml"]
    spill_map(R, k, noise_ml); cups_chart(R, noise_ml)
    print("charts written from", len(R), "rows; sim/analytic slosh factor", round(k, 3), "noise", noise_ml)
