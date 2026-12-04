"""Replay the retrospective lysozyme teaching cohort from unchanged legacy PDB files."""

import hashlib
import json
import sys
from collections import defaultdict
from math import dist
from pathlib import Path

CODES = dict(
    zip(
        "ALA ARG ASN ASP CYS GLN GLU GLY HIS ILE LEU LYS MET PHE PRO SER THR TRP TYR VAL".split(),
        "ARNDCQEGHILKMFPSTWYV",
        strict=True,
    )
)


def read_case(path):
    raw = path.read_bytes()
    lines = raw.decode("ascii").splitlines()
    roles = {}
    evidence = []
    name = ""
    for number, line in enumerate(lines, 1):
        if not line.startswith("COMPND"):
            continue
        field = line[10:].strip().rstrip(";")
        if field.startswith("MOLECULE:"):
            name = field.partition(":")[2].strip()
        elif field.startswith("CHAIN:"):
            chains = field.partition(":")[2].strip().split(", ")
            roles.update(dict.fromkeys(chains, name))
        else:
            continue
        evidence.append([number, field])
    result = {
        "source": f"https://files.rcsb.org/download/{path.name}",
        "sha256": hashlib.sha256(raw).hexdigest(),
        "compound_lines": evidence,
    }
    partners = {c for c, n in roles.items() if "LYSOZYME" in n}
    antibodies = {c for c, n in roles.items() if "HEAVY CHAIN" in n or "LIGHT CHAIN" in n}
    if not antibodies or not partners:
        return result | {
            "status": "unnamed molecule" if "" in roles.values() else "missing partner"
        }
    residues = defaultdict(dict)
    for number, line in enumerate(lines, 1):
        if line.startswith("ENDMDL"):
            break
        if not line.startswith("ATOM  ") or line[16] not in " A":
            continue
        chain, residue, atom = line[21], line[17:20], line[12:16].strip()
        occ = float(line[54:60])
        if residue not in CODES or occ <= 0 or line[76:78].strip() in {"H", "D"}:
            continue
        key = (chain, line[22:27].strip(), residue)
        xyz = tuple(float(line[i : i + 8]) for i in (30, 38, 46))
        if atom not in residues[key] or occ > residues[key][atom][0]:
            residues[key][atom] = (occ, xyz, number)
    target = [a for k, atoms in residues.items() if k[0] in partners for a in atoms.values()]
    runs = []
    for chain in sorted(antibodies):
        run = []
        previous_c = None
        for (c, pos, aa), atoms in residues.items():
            if c != chain:
                continue
            pairs = [
                (dist(x, y), a, b)
                for _, x, a in atoms.values()
                for _, y, b in target
                if dist(x, y) <= 4.5
            ]
            connected = (
                previous_c and "N" in atoms and 1.1 <= dist(previous_c, atoms["N"][1]) <= 1.8
            )
            if not pairs or not connected:
                if len(run) >= 2:
                    runs.append(run)
                run = []
            if pairs:
                d, a, b = min(pairs)
                run.append(
                    dict(
                        chain=c,
                        position=pos,
                        aa=CODES[aa],
                        atom_lines=[a, b],
                        distance=round(d, 3),
                        contacts=len(pairs),
                    )
                )
            previous_c = atoms["C"][1] if "C" in atoms else None
        if len(run) >= 2:
            runs.append(run)
    longest = max(map(len, runs), default=0)
    return result | {
        "status": "read" if runs else "no continuous fragment",
        "longest_runs": [r for r in runs if len(r) == longest],
    }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    print(
        json.dumps(
            {i: read_case(root / f"{i}.pdb") for i in ("2HFL", "3HFM", "1REI", "1JHL")}, indent=2
        )
    )
