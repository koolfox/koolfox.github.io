"""Figures for the teaser deck, drawn only from data/processed/full-epitope.json.

usage: python scripts/teaser_figures.py
No structure file is read and nothing is recomputed; every value is already recorded there
with its input hashes. Output: assets/teaser-fab-regions.png.
"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
d = json.loads((ROOT / "data/processed/full-epitope.json").read_text())
area, contacts = d["buried_surface"]["fab_by_region_angstrom2"], d["fab_contacts_by_region"]
order = ["CDR-H2", "CDR-L1", "CDR-H3", "CDR-L3", "CDR-L2", "framework", "CDR-H1"]
assert set(order) == set(area) == set(contacts)
BLUE, GRAY, INK = "#2563eb", "#8a94a6", "#172134"
plt.rcParams.update({"font.size": 15, "axes.spines.top": False, "axes.spines.right": False})
fig, axes = plt.subplots(1, 2, figsize=(12, 4.6), sharey=True)
for ax, data, title, xlabel in (
    (axes[0], contacts, "Heavy-atom contacts", "Number of contacts"),
    (axes[1], area, "Buried surface (rigid)", "Surface lost on binding (Å²)"),
):
    vals = [data[k] for k in order]
    colors = [GRAY if k == "framework" else BLUE for k in order]
    ax.barh(order, vals, color=colors)
    for y, v in enumerate(vals):
        ax.text(v + max(vals) * 0.02, y, f"{v:g}", va="center")
    ax.set_title(title)
    ax.set_xlabel(xlabel)
    ax.set_xlim(0, max(vals) * 1.16)
axes[0].invert_yaxis()
fig.suptitle("3WD5: where the adalimumab Fab touches TNF", fontsize=16)
fig.tight_layout()
fig.savefig(ROOT / "assets/teaser-fab-regions.png", dpi=150)
print("saved; total contacts", sum(contacts.values()), "total area", round(sum(area.values()), 1))
