#!/usr/bin/env python3
"""Deterministic PDB-to-context and candidate-verifier utilities for the teaser.

This is the small, auditable part of the AI-redesigned workflow that runs locally:
  * read a deposited PDB file and check its SHA-256;
  * select protein heavy atoms (first model, highest-occupancy altloc);
  * extract a geometric interface at a fixed cutoff;
  * write the structured context handed to candidate generators;
  * verify M21-scaffold variants and recompute H_score from position_scores.csv.

It does not run a neural network, fold a peptide, or measure binding. A valid
candidate is still a computational candidate that needs experimental validation.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
DEFAULT_RECORD = ASSETS / "research-teaser-record.json"
DEFAULT_MANIFEST = ROOT / "data/processed/qwen-seed/manifest.json"
DEFAULT_POSITIONS = ROOT / "data/processed/qwen-seed/position_scores.csv"
DEFAULT_CONTEXT = ROOT / "data/processed/ai-redesign/3wd5-context.json"
DEFAULT_PROMPT = ROOT / "data/processed/ai-redesign/m21-prompt.txt"

MANIFEST_PATHS = {
    "design_sft.jsonl": ROOT / "data/processed/qwen-seed/design_sft.jsonl",
    "design_preference.jsonl": ROOT / "data/processed/qwen-seed/design_preference.jsonl",
    "position_scores.csv": ROOT / "data/processed/qwen-seed/position_scores.csv",
    "top_candidates.csv": ROOT / "data/processed/qwen-seed/top_candidates.csv",
    "kaggle_qwen_peptide_design_template.ipynb": ROOT / "notebooks/03-qwen-peptide-lora.ipynb",
    "4TWT.pdb": ROOT / "assets" / "4twt.pdb",
}

EXPECTED_SHA256 = {
    "3wd5.pdb": "fae6eee1b06b8cba0a466280dbc32563efaa54ec639afd921cb610d17debd216",
    "4twt.pdb": "4d8c79cb4903999840a7f6f808e30df0815b143c6be04f997ed1a024761a796f",
}
CUTOFF_A = 4.5
TARGET_CHAINS = ("A",)
BINDER_CHAINS = ("L", "H")

AA3_TO_1 = {
    "ALA": "A",
    "ARG": "R",
    "ASN": "N",
    "ASP": "D",
    "CYS": "C",
    "GLN": "Q",
    "GLU": "E",
    "GLY": "G",
    "HIS": "H",
    "ILE": "I",
    "LEU": "L",
    "LYS": "K",
    "MET": "M",
    "PHE": "F",
    "PRO": "P",
    "SER": "S",
    "THR": "T",
    "TRP": "W",
    "TYR": "Y",
    "VAL": "V",
}
# Standard Kyte-Doolittle hydropathy (1982).
KD = {
    "A": 1.8,
    "R": -4.5,
    "N": -3.5,
    "D": -3.5,
    "C": 2.5,
    "Q": -3.5,
    "E": -3.5,
    "G": -0.4,
    "H": -3.2,
    "I": 4.5,
    "L": 3.8,
    "K": -3.9,
    "M": 1.9,
    "F": 2.8,
    "P": -1.6,
    "S": -0.8,
    "T": -0.7,
    "W": -0.9,
    "Y": -1.3,
    "V": 4.2,
}
# Side-chain charge only; histidine is treated as +0.1 as in the fragment audit.
CHARGE = {"D": -1.0, "E": -1.0, "K": 1.0, "R": 1.0, "H": 0.1}

M21_WT = "ACPPCLWQVLCG"
M21_FIXED = {2: "C", 3: "P", 4: "P", 5: "C", 8: "Q", 11: "C", 12: "G"}
M21_VARIABLE = (1, 6, 7, 9, 10)
M21_WT_H = 4.2167


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_manifest(
    manifest_path: Path = DEFAULT_MANIFEST,
    base_dir: Path | None = None,
    require_all: bool = True,
) -> dict:
    """Verify pinned input files against manifest SHA-256 digests and byte counts."""
    manifest_path = Path(manifest_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    files = manifest.get("files")
    if not isinstance(files, dict) or not files:
        raise ValueError("Manifest has no files")
    if require_all and base_dir is None:
        missing = set(MANIFEST_PATHS) - set(files)
        extra = set(files) - set(MANIFEST_PATHS)
        if missing or extra:
            raise ValueError(
                f"Manifest entries changed: missing={sorted(missing)} extra={sorted(extra)}"
            )
    verified = {}
    for name, meta in sorted(files.items()):
        if base_dir is not None:
            path = Path(base_dir) / name
        elif name in MANIFEST_PATHS:
            path = MANIFEST_PATHS[name]
        else:
            raise ValueError(f"Unknown manifest entry: {name}")
        if not path.is_file():
            raise FileNotFoundError(f"Missing pinned input: {name}")
        actual = sha256(path)
        size = path.stat().st_size
        if actual != meta.get("sha256") or size != meta.get("bytes"):
            raise ValueError(
                f"Manifest mismatch for {name}: sha256={actual} bytes={size}; "
                f"expected sha256={meta.get('sha256')} bytes={meta.get('bytes')}"
            )
        verified[name] = {"sha256": actual, "bytes": size}
    return {"source_run": manifest.get("source_run"), "files": verified}


@dataclass(frozen=True)
class Atom:
    chain: str
    resseq: int
    icode: str
    resname: str
    name: str
    x: float
    y: float
    z: float
    occupancy: float
    element: str


def _element(line: str) -> str:
    element = line[76:78].strip().upper()
    if element:
        return element
    name = line[12:16].strip()
    return next((ch for ch in name if ch.isalpha()), "")


def parse_pdb(path: Path) -> dict:
    """Parse the first model and return metadata, sequence records and selected atoms."""
    path = Path(path)
    digest = sha256(path)
    expected = EXPECTED_SHA256.get(path.name.lower())
    if expected and digest != expected:
        raise ValueError(f"Unexpected SHA-256 for {path.name}: {digest}")

    title: list[str] = []
    header = ""
    expdta = ""
    seqres: dict[str, list[str]] = defaultdict(list)
    seqres_counts: dict[str, int] = {}
    links: list[dict] = []
    raw_atoms: list[tuple[tuple[str, int, str, str], str, Atom]] = []
    in_model = True
    saw_model = False

    for line in path.read_text(encoding="ascii", errors="replace").splitlines():
        record = line[:6].strip()
        if record == "HEADER":
            header = line[10:50].strip()
        elif record == "TITLE":
            title.append(line[10:80].strip())
        elif record == "EXPDTA":
            expdta = line[10:80].strip()
        elif record == "SEQRES":
            chain = line[11]
            seqres_counts[chain] = int(line[13:17])
            seqres[chain].extend(line[19:70].split())
        elif record == "LINK":
            parts = line.split()
            if len(parts) >= 12:
                links.append(
                    {
                        "atom1": parts[1],
                        "resname1": parts[2],
                        "chain1": parts[3],
                        "resseq1": parts[4],
                        "atom2": parts[5],
                        "resname2": parts[6],
                        "chain2": parts[7],
                        "resseq2": parts[8],
                        "distance_A": float(parts[-1]),
                    }
                )
        elif record == "MODEL":
            saw_model = True
            in_model = int(line[10:14]) == 1
        elif record == "ENDMDL" and saw_model and in_model:
            in_model = False
        elif record == "ATOM" and in_model:
            altloc = line[16]
            try:
                occupancy = float(line[54:60])
            except ValueError:
                continue
            element = _element(line)
            if element in {"H", "D"} or not math.isfinite(occupancy) or occupancy <= 0:
                continue
            try:
                atom = Atom(
                    chain=line[21],
                    resseq=int(line[22:26]),
                    icode=line[26],
                    resname=line[17:20].strip(),
                    name=line[12:16].strip(),
                    x=float(line[30:38]),
                    y=float(line[38:46]),
                    z=float(line[46:54]),
                    occupancy=occupancy,
                    element=element,
                )
            except ValueError:
                continue
            key = (atom.chain, atom.resseq, atom.icode, atom.name)
            raw_atoms.append((key, altloc, atom))

    # Choose one altloc per atom: highest occupancy, ties favour blank then A, B, ...
    grouped: dict[tuple[str, int, str, str], list[tuple[str, Atom]]] = defaultdict(list)
    for key, altloc, atom in raw_atoms:
        grouped[key].append((altloc, atom))
    atoms: list[Atom] = []
    for alternatives in grouped.values():
        alternatives.sort(
            key=lambda item: (-item[1].occupancy, {" ": 0, "A": 1, "B": 2}.get(item[0], 9), item[0])
        )
        atoms.append(alternatives[0][1])

    chains: dict[str, dict] = {}
    for chain in sorted({a.chain for a in atoms}):
        chain_atoms = [a for a in atoms if a.chain == chain]
        residue_keys = sorted(
            {(a.resseq, a.icode) for a in chain_atoms}, key=lambda x: (x[0], x[1])
        )
        chains[chain] = {
            "atoms": len(chain_atoms),
            "modelled_residues": len(residue_keys),
            "modelled_sequence": "".join(
                AA3_TO_1.get(
                    next(a.resname for a in chain_atoms if (a.resseq, a.icode) == key), "X"
                )
                for key in residue_keys
            ),
            "seqres_residues": seqres_counts.get(chain),
            "seqres_sequence": "".join(AA3_TO_1.get(name, "X") for name in seqres.get(chain, [])),
        }

    return {
        "path": path.name,
        "sha256": digest,
        "pdb_id": path.stem.upper(),
        "header": header,
        "title": " ".join(title),
        "method": expdta,
        "chains": chains,
        "atoms": atoms,
        "links": links,
    }


def _label(atom: Atom) -> str:
    return f"{atom.resname}{atom.resseq}{atom.icode.strip()}"


def analyse_interface(
    atoms: list[Atom],
    target_chains: tuple[str, ...] = TARGET_CHAINS,
    binder_chains: tuple[str, ...] = BINDER_CHAINS,
    cutoff: float = CUTOFF_A,
) -> dict:
    """Heavy-atom contact geometry; no energy or binding claim."""
    target = [a for a in atoms if a.chain in target_chains]
    binder = [a for a in atoms if a.chain in binder_chains]
    cutoff2 = cutoff * cutoff
    residue_min: dict[tuple, float] = {}
    residue_meta: dict[tuple, Atom] = {}
    atom_pairs = 0
    closest: tuple[float, Atom, Atom] | None = None
    for a in target:
        for b in binder:
            dx, dy, dz = a.x - b.x, a.y - b.y, a.z - b.z
            d2 = dx * dx + dy * dy + dz * dz
            if d2 > cutoff2:
                continue
            atom_pairs += 1
            key = (a.chain, a.resseq, a.icode, b.chain, b.resseq, b.icode)
            d = math.sqrt(d2)
            if d < residue_min.get(key, math.inf):
                residue_min[key] = d
                residue_meta[key] = (a, b)
            if closest is None or d < closest[0]:
                closest = (d, a, b)

    target_residues = {(t, r, i) for t, r, i, _, _, _ in residue_min}
    binder_residues = {(b, r, i) for _, _, _, b, r, i in residue_min}
    target_counts: Counter = Counter()
    binder_counts: Counter = Counter()
    for tc, tr, ti, bc, br, bi in residue_min:
        target_counts[(tc, tr, ti)] += 1
        binder_counts[(bc, br, bi)] += 1

    residue_name = {}
    for a in target + binder:
        residue_name[(a.chain, a.resseq, a.icode)] = a.resname

    def hotspots(counts: Counter) -> list[dict]:
        rows = []
        for (chain, resseq, icode), count in counts.items():
            sub = [
                v
                for k, v in residue_min.items()
                if (k[0], k[1], k[2]) == (chain, resseq, icode)
                or (k[3], k[4], k[5]) == (chain, resseq, icode)
            ]
            residue = f"{chain}:{residue_name[(chain, resseq, icode)]}{resseq}{icode.strip()}"
            rows.append(
                {
                    "residue": residue,
                    "contact_residues": count,
                    "min_distance_A": round(min(sub), 2),
                }
            )
        rows.sort(
            key=lambda r: (
                -r["contact_residues"],
                int("".join(ch for ch in r["residue"] if ch.isdigit()) or 0),
                r["residue"],
            )
        )
        return rows

    pairs = []
    for (tc, tr, ti, bc, br, bi), d in sorted(residue_min.items(), key=lambda kv: (-kv[1], kv[0])):
        a, b = residue_meta[(tc, tr, ti, bc, br, bi)]
        pairs.append(
            {
                "target": f"{tc}:{_label(a)}",
                "binder": f"{bc}:{_label(b)}",
                "min_distance_A": round(d, 2),
            }
        )

    closest_pair = None
    if closest is not None:
        distance, a, b = closest
        closest_pair = {
            "pair": f"{a.chain}:{_label(a)}–{b.chain}:{_label(b)}",
            "distance_A": round(distance, 2),
        }
    return {
        "cutoff_A": cutoff,
        "atom_definition": "protein heavy atoms; first model; highest-occupancy altloc",
        "residue_pairs": len(residue_min),
        "atom_pairs": atom_pairs,
        "target_contact_residues": len(target_residues),
        "binder_contact_residues": len(binder_residues),
        "closest_pair": closest_pair,
        "target_hotspots_by_contact_count": hotspots(target_counts),
        "binder_hotspots_by_contact_count": hotspots(binder_counts),
        "pairs": pairs,
    }


def build_context(pdb_path: Path = ASSETS / "3wd5.pdb", record_path: Path = DEFAULT_RECORD) -> dict:
    parsed = parse_pdb(Path(pdb_path))
    if parsed["pdb_id"] != "3WD5":
        raise ValueError("This context builder is pinned to 3WD5")
    interface = analyse_interface(parsed["atoms"])
    if (
        interface["residue_pairs"],
        interface["atom_pairs"],
        interface["target_contact_residues"],
        interface["binder_contact_residues"],
    ) != (40, 252, 17, 20):
        raise ValueError(
            "Interface counts changed; review the atom-selection rules before proceeding"
        )

    bsa_reference = {}
    record_path = Path(record_path)
    if record_path.exists():
        record = json.loads(record_path.read_bytes())
        fab = record["records"]["fab_3wd5_interface"]
        bsa_reference = {
            "source": "assets/research-teaser-record.json › records.fab_3wd5_interface",
            "delta_bsa_total_A2": fab["delta_bsa_total_A2"],
            "delta_bsa_tnf_A2": fab["delta_bsa_tnf_A2"],
            "delta_bsa_fab_A2": fab["delta_bsa_fab_A2"],
            "top_buried_target": fab["top_buried_target"],
            "top_buried_binder": fab["top_buried_binder"],
            "note": (
                "Buried area is from the previously verified SASA calculation, not recomputed here."
            ),
        }

    return {
        "schema": "bioml-ai-redesign-context/v1",
        "source": {
            "pdb_id": parsed["pdb_id"],
            "file": parsed["path"],
            "sha256": parsed["sha256"],
            "title": parsed["title"],
            "method": parsed["method"],
            "record": record_path.name,
        },
        "chains": {
            chain: {
                "role": "target" if chain in TARGET_CHAINS else "binder",
                "modelled_residues": data["modelled_residues"],
                "atoms": data["atoms"],
                "seqres_residues": data["seqres_residues"],
                "modelled_sequence": data["modelled_sequence"],
            }
            for chain, data in parsed["chains"].items()
        },
        "interface": interface,
        "verified_bsa_reference": bsa_reference,
        "ai_handoff": {
            "purpose": (
                "Structured, verified context for candidate generators "
                "(sequence models or structure-generative models)."
            ),
            "hypotheses_kept_separate": [
                (
                    "M21_scaffold_optimization: mutate M21 variable positions within "
                    "its fixed crosslinked scaffold; control is M21 WT."
                ),
                (
                    "Fab_epitope_mimicry: propose constrained peptides around the "
                    "3WD5 contact patch; control is adalimumab Fab and competition assay."
                ),
            ],
            "m21_scaffold": {
                "wild_type": M21_WT,
                "fixed_positions_1based": {str(k): v for k, v in M21_FIXED.items()},
                "variable_positions_1based": list(M21_VARIABLE),
                "options_per_variable_position": 19,
                "space_size": 19**5,
                "developability_filters": {
                    "gravy_max": 1.7,
                    "net_charge_range": [-2.5, 2.5],
                    "max_hydrophobic_run_kd_ge_1_8": 3,
                },
            },
            "required_verifier": {
                "tool": "scripts/ai_redesign_pipeline.py verify --sequence <SEQ>",
                "position_table": "data/processed/qwen-seed/position_scores.csv",
                "recompute": ["fixed positions", "filters", "H_score from position deltas"],
            },
            "claim_boundary": (
                "Candidate generators propose; the deterministic verifier accepts or rejects; "
                "binding, Kd and TNF neutralization require experimental assays."
            ),
        },
    }


def render_prompt(context: dict) -> str:
    interface = context["interface"]
    top = "، ".join(
        f"{r['residue']} ({r['contact_residues']} تماس)"
        for r in interface["target_hotspots_by_contact_count"][:6]
    )
    bsa = context.get("verified_bsa_reference", {})
    buried = "، ".join(
        f"{r['residue']} ({r['area_A2']} Å²)" for r in bsa.get("top_buried_target", [])[:5]
    )
    return (
        "نقش: دستیار طراحی پپتید. فقط از زمینه ساختاری داده شده استفاده کن و هیچ ادعای "
        "اتصال یا Kd نساز.\n"
        f"منبع: {context['source']['pdb_id']} با SHA-256 {context['source']['sha256']}.\n"
        f"نقشه تماس هندسی (آستانه {interface['cutoff_A']} Å): "
        f"{interface['residue_pairs']} جفت باقی مانده، "
        f"{interface['binder_contact_residues']} باقی مانده Fab و "
        f"{interface['target_contact_residues']} باقی مانده TNF.\n"
        f"هات اسپات های TNF بر اساس تعداد تماس: {top}.\n"
        f"سطح مدفون تأییدشده TNF (از سابقه SASA): {buried}.\n"
        f"داربست M21: توالی وحشی {M21_WT}؛ جایگاه های ثابت "
        "2C,3P,4P,5C,8Q,11C,12G؛ "
        "جایگاه های متغیر 1,6,7,9,10 هر کدام ۱۹ گزینه به جز سیستئین.\n"
        "قیدها: GRAVY حداکثر 1.7؛ بار خالص بین منفی 2.5 و مثبت 2.5؛ "
        "بدون رشته آبگریز چهارتایی؛ طول ۱۲.\n"
        "خروجی: توالی ۱۲ حرفی، جهش ها، H_score بازمحاسبه شده توسط بازبین، "
        "وضعیت فیلترها، و جمله «نامزد محاسباتی نیازمند اعتبارسنجی تجربی».\n"
        "هر پیشنهاد بدون عبور از بازبین قطعی رد می شود.\n"
    )


def load_position_tables(
    path: Path = DEFAULT_POSITIONS,
) -> tuple[dict[tuple[int, str], float], dict[tuple[int, str], float]]:
    scores: dict[tuple[int, str], float] = {}
    deltas: dict[tuple[int, str], float] = {}
    with Path(path).open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            key = (int(row["pos"]), AA3_TO_1.get(row["aa"], row["aa"]))
            scores[key] = float(row["score"])
            deltas[key] = float(row["delta_vs_wt"])
    return scores, deltas


def load_position_scores(path: Path = DEFAULT_POSITIONS) -> dict[tuple[int, str], float]:
    return load_position_tables(path)[0]


def _longest_hydrophobic_run(sequence: str) -> int:
    best = current = 0
    for letter in sequence:
        if KD.get(letter, -99) >= 1.8:
            current += 1
            best = max(best, current)
        else:
            current = 0
    return best


def verify_m21(
    sequence: str,
    scores: dict[tuple[int, str], float],
    deltas: dict[tuple[int, str], float] | None = None,
) -> dict:
    sequence = sequence.strip().upper()
    violations: list[str] = []
    if len(sequence) != len(M21_WT):
        violations.append(f"length {len(sequence)} != {len(M21_WT)}")
    if any(letter not in KD for letter in sequence):
        violations.append("non-standard amino acid letter")
    for position, expected in M21_FIXED.items():
        if len(sequence) < position or sequence[position - 1] != expected:
            violations.append(f"fixed position {position} must be {expected}")
    for position in M21_VARIABLE:
        if len(sequence) >= position and sequence[position - 1] == "C":
            violations.append(f"variable position {position} cannot be C")
    if len(sequence) == len(M21_WT) and all(letter in KD for letter in sequence):
        gravy = sum(KD[letter] for letter in sequence) / len(sequence)
        charge = sum(CHARGE.get(letter, 0.0) for letter in sequence)
        run = _longest_hydrophobic_run(sequence)
        if gravy > 1.7:
            violations.append(f"GRAVY {gravy:.4f} > 1.7")
        if not (-2.5 <= charge <= 2.5):
            violations.append(f"net charge {charge:+.1f} outside [-2.5, +2.5]")
        if run >= 4:
            violations.append(f"hydrophobic run of {run} residues")
        mutations = []
        for position, (wt, mutant) in enumerate(zip(M21_WT, sequence, strict=False), 1):
            if wt != mutant:
                if (position, mutant) not in scores:
                    violations.append(f"no position score for {position}{mutant}")
                mutations.append(f"{wt}{position}{mutant}")
        h_score = None
        if not any(item.startswith("no position score") for item in violations):
            h_score = round(sum(scores[(i + 1, aa)] for i, aa in enumerate(sequence)), 4)
    else:
        gravy = charge = None
        mutations = []
        h_score = None
    if h_score is None:
        delta_h = None
    elif deltas is not None:
        delta_h = round(
            sum(
                deltas.get((i + 1, aa), 0.0)
                for i, (wt, aa) in enumerate(zip(M21_WT, sequence, strict=False))
                if wt != aa
            ),
            4,
        )
    else:
        delta_h = round(h_score - M21_WT_H, 4)
    return {
        "sequence": sequence,
        "valid": not violations,
        "violations": violations,
        "mutations": mutations,
        "h_score": h_score,
        "delta_h_vs_wt": delta_h,
        "gravy": None if gravy is None else round(gravy, 4),
        "net_charge": None if charge is None else round(charge, 1),
        "note": (
            "H_score is a heuristic score in arbitrary units, not free energy or Kd; "
            "experimental validation is required."
        ),
    }


def write_json(data: dict, path: Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def selftest() -> None:
    manifest = verify_manifest()
    context = build_context()
    interface = context["interface"]
    checks = {
        "atoms": sum(c["atoms"] for c in context["chains"].values()),
        "residue_pairs": interface["residue_pairs"],
        "atom_pairs": interface["atom_pairs"],
        "fab_contact_residues": interface["binder_contact_residues"],
        "tnf_contact_residues": interface["target_contact_residues"],
        "closest": interface["closest_pair"],
    }
    assert checks["atoms"] == 4402, checks
    assert checks["residue_pairs"] == 40, checks
    assert checks["atom_pairs"] == 252, checks
    assert checks["fab_contact_residues"] == 20, checks
    assert checks["tnf_contact_residues"] == 17, checks
    scores, deltas = load_position_tables()
    winner = verify_m21("NCPPCIYQIICG", scores, deltas)
    assert winner["valid"] and abs(winner["h_score"] - 5.4110) < 1e-9, winner
    assert abs(winner["delta_h_vs_wt"] - 1.1944) < 1e-9, winner
    assert abs(winner["gravy"] - 0.7583) < 1e-9, winner
    assert verify_m21("VCPPCIFQIICG", scores, deltas)["valid"] is False
    assert verify_m21("DCPPCEEQIICG", scores, deltas)["valid"] is False
    print(
        json.dumps(
            {
                "ok": True,
                "manifest_files": len(manifest["files"]),
                "checks": checks,
                "winner": winner,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_context = sub.add_parser("context", help="extract verified 3WD5 interface context and prompt")
    p_context.add_argument("--pdb", type=Path, default=ASSETS / "3wd5.pdb")
    p_context.add_argument("--record", type=Path, default=DEFAULT_RECORD)
    p_context.add_argument("--output", type=Path, default=DEFAULT_CONTEXT)
    p_context.add_argument("--prompt-output", type=Path, default=DEFAULT_PROMPT)

    p_verify = sub.add_parser(
        "verify", help="verify an M21-scaffold candidate and recompute H_score"
    )
    p_verify.add_argument("--sequence", required=True)
    p_verify.add_argument("--positions", type=Path, default=DEFAULT_POSITIONS)

    p_links = sub.add_parser("links", help="list LINK records in a deposited PDB")
    p_links.add_argument("--pdb", type=Path, default=ASSETS / "4twt.pdb")

    sub.add_parser("selftest", help="check pinned PDB geometry and candidate examples")

    args = parser.parse_args()
    manifest = verify_manifest()
    if args.command == "context":
        context = build_context(args.pdb, args.record)
        write_json(context, args.output)
        args.prompt_output.parent.mkdir(parents=True, exist_ok=True)
        args.prompt_output.write_text(render_prompt(context), encoding="utf-8")
        print(
            json.dumps(
                {
                    "output": str(args.output),
                    "prompt": str(args.prompt_output),
                    "atoms": sum(c["atoms"] for c in context["chains"].values()),
                    "residue_pairs": context["interface"]["residue_pairs"],
                    "atom_pairs": context["interface"]["atom_pairs"],
                    "target_contact_residues": context["interface"]["target_contact_residues"],
                    "binder_contact_residues": context["interface"]["binder_contact_residues"],
                    "closest_pair": context["interface"]["closest_pair"],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    elif args.command == "verify":
        scores, deltas = load_position_tables(args.positions)
        result = verify_m21(args.sequence, scores, deltas)
        result["manifest_files_verified"] = len(manifest["files"])
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.command == "links":
        parsed = parse_pdb(args.pdb)
        print(
            json.dumps(
                {
                    "pdb_id": parsed["pdb_id"],
                    "sha256": parsed["sha256"],
                    "manifest_files_verified": len(manifest["files"]),
                    "links": parsed["links"],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    elif args.command == "selftest":
        selftest()


if __name__ == "__main__":
    main()
