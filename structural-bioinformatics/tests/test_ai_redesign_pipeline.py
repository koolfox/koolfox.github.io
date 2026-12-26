"""Deterministic checks for the AI-redesign pipeline (PDB context, links, verifier)."""

import importlib.util
import json
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

PROJECT = Path(__file__).resolve().parents[1]
RECORD = json.loads(
    (PROJECT / "assets" / "research-teaser-record.json").read_text(encoding="utf-8")
)

_spec = importlib.util.spec_from_file_location(
    "ai_redesign_pipeline", PROJECT / "scripts" / "ai_redesign_pipeline.py"
)
pipeline = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = pipeline
_spec.loader.exec_module(pipeline)


def _run_cli(*args):
    return subprocess.run(
        [sys.executable, str(PROJECT / "scripts" / "ai_redesign_pipeline.py"), *args],
        cwd=PROJECT,
        check=True,
        capture_output=True,
        text=True,
    )


def test_pinned_manifest_verifies_six_inputs_and_record_sources():
    result = pipeline.verify_manifest()
    assert result["source_run"] == "2026-12-19"
    assert set(result["files"]) == set(pipeline.MANIFEST_PATHS)
    assert len(result["files"]) == 6
    assert RECORD["records"]["ai_redesign"]["manifest_files_verified"] == 6
    expected = {
        "design_sft.jsonl": "data/processed/qwen-seed/design_sft.jsonl",
        "design_preference.jsonl": "data/processed/qwen-seed/design_preference.jsonl",
        "position_scores.csv": "data/processed/qwen-seed/position_scores.csv",
        "top_candidates.csv": "data/processed/qwen-seed/top_candidates.csv",
        "manifest.json": "data/processed/qwen-seed/manifest.json",
        "03-qwen-peptide-lora.ipynb": "notebooks/03-qwen-peptide-lora.ipynb",
        "3wd5-context.json": "data/processed/ai-redesign/3wd5-context.json",
        "m21-prompt.txt": "data/processed/ai-redesign/m21-prompt.txt",
    }
    for key, rel in expected.items():
        path = PROJECT / rel
        assert RECORD["sources"][key]["sha256"] == pipeline.sha256(path), key
        assert RECORD["sources"][key]["bytes"] == path.stat().st_size, key


def test_manifest_rejects_tampered_or_missing_inputs(tmp_path):
    source = PROJECT / "data/processed/qwen-seed/position_scores.csv"
    copied = tmp_path / "position_scores.csv"
    shutil.copyfile(source, copied)
    manifest = {
        "source_run": "test",
        "files": {
            "position_scores.csv": {
                "sha256": pipeline.sha256(copied),
                "bytes": copied.stat().st_size,
            }
        },
    }
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    verified = pipeline.verify_manifest(manifest_path, base_dir=tmp_path, require_all=False)
    assert verified["files"]["position_scores.csv"]["sha256"] == pipeline.sha256(copied)

    copied.write_bytes(copied.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="Manifest mismatch for position_scores.csv"):
        pipeline.verify_manifest(manifest_path, base_dir=tmp_path, require_all=False)

    with pytest.raises(ValueError, match="Manifest entries changed"):
        pipeline.verify_manifest(manifest_path, require_all=True)

    missing = tmp_path / "missing.json"
    missing.write_text(
        json.dumps({"files": {"absent.txt": {"sha256": "0" * 64, "bytes": 1}}}),
        encoding="utf-8",
    )
    with pytest.raises(FileNotFoundError, match="Missing pinned input"):
        pipeline.verify_manifest(missing, base_dir=tmp_path, require_all=False)


def test_3wd5_geometry_and_atom_selection_are_deterministic():
    parsed = pipeline.parse_pdb(PROJECT / "assets" / "3wd5.pdb")
    assert parsed["pdb_id"] == "3WD5"
    assert parsed["sha256"] == RECORD["sources"]["3WD5.pdb"]["sha256"]
    assert parsed["title"] == (
        "CRYSTAL STRUCTURE OF TNFALPHA IN COMPLEX WITH ADALIMUMAB FAB FRAGMENT"
    )
    assert parsed["method"] == "X-RAY DIFFRACTION"
    assert {k: v["atoms"] for k, v in parsed["chains"].items()} == {
        "A": 1187,
        "H": 1593,
        "L": 1622,
    }
    assert {k: v["modelled_residues"] for k, v in parsed["chains"].items()} == {
        "A": 152,
        "H": 214,
        "L": 213,
    }
    assert {k: v["seqres_residues"] for k, v in parsed["chains"].items()} == {
        "A": 157,
        "H": 219,
        "L": 213,
    }
    assert sum(v["atoms"] for v in parsed["chains"].values()) == 4402

    interface = pipeline.analyse_interface(parsed["atoms"])
    assert interface["residue_pairs"] == 40
    assert interface["atom_pairs"] == 252
    assert interface["target_contact_residues"] == 17
    assert interface["binder_contact_residues"] == 20
    assert len(interface["pairs"]) == 40
    assert interface["closest_pair"] == {"pair": "A:LYS65–L:ARG30", "distance_A": 2.34}
    assert interface["target_hotspots_by_contact_count"][:6] == [
        {"residue": "A:ALA145", "contact_residues": 7, "min_distance_A": 3.05},
        {"residue": "A:LYS65", "contact_residues": 4, "min_distance_A": 2.34},
        {"residue": "A:GLN67", "contact_residues": 4, "min_distance_A": 2.58},
        {"residue": "A:GLU146", "contact_residues": 4, "min_distance_A": 2.66},
        {"residue": "A:GLU23", "contact_residues": 3, "min_distance_A": 3.14},
        {"residue": "A:ALA111", "contact_residues": 3, "min_distance_A": 3.11},
    ]
    assert pipeline.analyse_interface(parsed["atoms"]) == interface


def test_4twt_link_records_and_digest_pin(tmp_path):
    parsed = pipeline.parse_pdb(PROJECT / "assets" / "4twt.pdb")
    assert parsed["pdb_id"] == "4TWT"
    assert parsed["sha256"] == RECORD["sources"]["4TWT.pdb"]["sha256"]
    links = parsed["links"]
    assert len(links) == 6
    assert all(x["atom1"] == "SG" and x["resname1"] == "CYS" for x in links)
    got = [
        (x["chain1"], x["resseq1"], x["atom2"], x["chain2"], x["resseq2"], x["distance_A"])
        for x in links
    ]
    expected = [
        ("E", "2", "CAK", "E", "103", 1.66),
        ("E", "5", "CAJ", "E", "103", 1.68),
        ("E", "11", "CAL", "E", "103", 1.66),
        ("F", "2", "CAK", "F", "101", 1.60),
        ("F", "5", "CAJ", "F", "101", 1.65),
        ("F", "11", "CAL", "F", "101", 1.63),
    ]
    assert len(got) == len(expected)
    for row, want in zip(got, expected, strict=True):
        assert row[:5] == want[:5]
        assert row[5] == pytest.approx(want[5], abs=1e-9)

    tampered = tmp_path / "4twt.pdb"
    shutil.copyfile(PROJECT / "assets" / "4twt.pdb", tampered)
    tampered.write_bytes(tampered.read_bytes().replace(b"1.66", b"1.67", 1))
    with pytest.raises(ValueError, match="Unexpected SHA-256 for 4twt.pdb"):
        pipeline.parse_pdb(tampered)


def test_context_and_prompt_match_checked_in_outputs():
    context = pipeline.build_context()
    stored_context = json.loads(
        (PROJECT / "data/processed/ai-redesign/3wd5-context.json").read_text(encoding="utf-8")
    )
    assert context == stored_context
    prompt = pipeline.render_prompt(context)
    stored_prompt = (PROJECT / "data/processed/ai-redesign/m21-prompt.txt").read_text(
        encoding="utf-8"
    )
    assert prompt == stored_prompt
    assert stored_context["source"]["sha256"] == RECORD["sources"]["3WD5.pdb"]["sha256"]
    assert stored_context["interface"]["residue_pairs"] == 40
    assert stored_context["interface"]["atom_pairs"] == 252
    assert stored_context["verified_bsa_reference"]["delta_bsa_total_A2"] == 1563.7
    assert stored_context["verified_bsa_reference"]["top_buried_target"][0] == {
        "residue": "GLN67",
        "area_A2": 127.8,
    }
    scaffold = stored_context["ai_handoff"]["m21_scaffold"]
    assert scaffold["wild_type"] == "ACPPCLWQVLCG"
    assert scaffold["space_size"] == 2_476_099
    assert scaffold["options_per_variable_position"] == 19
    for needle in (
        "3WD5 با SHA-256 fae6eee1b06b8cba0a466280dbc32563efaa54ec639afd921cb610d17debd216",
        "40 جفت باقی مانده، 20 باقی مانده Fab و 17 باقی مانده TNF",
        "A:ALA145 (7 تماس)",
        "2C,3P,4P,5C,8Q,11C,12G",
        "نامزد محاسباتی نیازمند اعتبارسنجی تجربی",
    ):
        assert needle in prompt, needle


def test_m21_verifier_accepts_and_rejects_examples():
    scores, deltas = pipeline.load_position_tables()
    winner = pipeline.verify_m21("NCPPCIYQIICG", scores, deltas)
    assert winner["valid"] is True
    assert winner["violations"] == []
    assert winner["mutations"] == ["A1N", "L6I", "W7Y", "V9I", "L10I"]
    assert winner["h_score"] == pytest.approx(5.4110, abs=1e-9)
    assert winner["delta_h_vs_wt"] == pytest.approx(1.1944, abs=1e-9)
    assert winner["gravy"] == pytest.approx(0.7583, abs=1e-9)
    assert winner["net_charge"] == 0.0
    assert "heuristic score in arbitrary units" in winner["note"]
    assert "not free energy or Kd" in winner["note"]
    assert "experimental validation is required" in winner["note"]
    assert pipeline.verify_m21("NCPPCIYQIICG", scores, deltas) == winner

    wt = pipeline.verify_m21("ACPPCLWQVLCG", scores, deltas)
    assert wt["valid"] is True
    assert wt["mutations"] == []
    assert wt["h_score"] == pytest.approx(4.2167, abs=1e-9)
    assert wt["delta_h_vs_wt"] == 0
    assert wt["gravy"] == pytest.approx(1.0917, abs=1e-9)

    bad_gravy = pipeline.verify_m21("VCPPCIFQIICG", scores, deltas)
    assert bad_gravy["valid"] is False
    assert bad_gravy["violations"] == ["GRAVY 1.7417 > 1.7"]
    assert bad_gravy["h_score"] == pytest.approx(4.1998, abs=1e-9)
    assert bad_gravy["delta_h_vs_wt"] == pytest.approx(-0.0169, abs=1e-9)

    bad_charge = pipeline.verify_m21("DCPPCEEQIICG", scores, deltas)
    assert bad_charge["valid"] is False
    assert bad_charge["violations"] == ["net charge -3.0 outside [-2.5, +2.5]"]
    assert bad_charge["h_score"] == pytest.approx(2.7518, abs=1e-9)
    assert bad_charge["delta_h_vs_wt"] == pytest.approx(-1.4649, abs=1e-9)
    assert bad_charge["gravy"] == pytest.approx(-0.0917, abs=1e-9)
    assert bad_charge["net_charge"] == -3.0

    bad_fixed = pipeline.verify_m21("ASPPCLWQVLCG", scores, deltas)
    assert bad_fixed["valid"] is False
    assert "fixed position 2 must be C" in bad_fixed["violations"]

    bad_variable = pipeline.verify_m21("CCPPCLWQVLCG", scores, deltas)
    assert bad_variable["valid"] is False
    assert "variable position 1 cannot be C" in bad_variable["violations"]

    short = pipeline.verify_m21("ACPPCLWQVLC", scores, deltas)
    assert short["valid"] is False
    assert "length 11 != 12" in short["violations"]
    assert short["h_score"] is None


def test_cli_outputs_match_record_and_never_claim_binding(tmp_path):
    verify = json.loads(_run_cli("verify", "--sequence", "NCPPCIYQIICG").stdout)
    assert verify["valid"] is True
    assert verify["h_score"] == pytest.approx(5.4110, abs=1e-9)
    assert verify["delta_h_vs_wt"] == pytest.approx(1.1944, abs=1e-9)
    assert verify["manifest_files_verified"] == 6

    rejected = json.loads(_run_cli("verify", "--sequence", "DCPPCEEQIICG").stdout)
    assert rejected["valid"] is False
    assert rejected["violations"] == ["net charge -3.0 outside [-2.5, +2.5]"]
    assert rejected["manifest_files_verified"] == 6

    links = json.loads(_run_cli("links").stdout)
    assert links["pdb_id"] == "4TWT"
    assert links["manifest_files_verified"] == 6
    assert len(links["links"]) == 6
    assert {x["atom1"] for x in links["links"]} == {"SG"}

    context_out = tmp_path / "context.json"
    prompt_out = tmp_path / "prompt.txt"
    context = json.loads(
        _run_cli(
            "context", "--output", str(context_out), "--prompt-output", str(prompt_out)
        ).stdout
    )
    assert context["atoms"] == 4402
    assert context["residue_pairs"] == 40
    assert context["atom_pairs"] == 252
    assert context_out.read_bytes() == (
        PROJECT / "data/processed/ai-redesign/3wd5-context.json"
    ).read_bytes()
    assert prompt_out.read_bytes() == (
        PROJECT / "data/processed/ai-redesign/m21-prompt.txt"
    ).read_bytes()

    record = RECORD["records"]["ai_redesign"]
    assert record["verifier"]["valid_example"]["sequence"] == verify["sequence"]
    assert record["verifier"]["valid_example"]["h_score"] == verify["h_score"]
    assert record["links_4twt"]["count"] == len(links["links"])
    assert record["geometry"]["closest_pair"] == {
        "pair": "A:LYS65–L:ARG30",
        "distance_A": 2.34,
    }


def test_training_seed_data_notebook_and_record_are_consistent():
    seed = PROJECT / "data/processed/qwen-seed"
    sft = [
        json.loads(line)
        for line in (seed / "design_sft.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    dpo = [
        json.loads(line)
        for line in (seed / "design_preference.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(sft) == 43
    assert Counter(row["meta"]["split"] for row in sft) == {"train": 34, "val": 9}
    assert Counter(row["meta"]["task"] for row in sft) == {
        "m21_design_proposal": 24,
        "fab_chimera_proposal": 10,
        "fab_loop_proposal": 5,
        "reject_failed_filter": 4,
    }
    assert len(dpo) == 16
    assert Counter(row["meta"]["split"] for row in dpo) == {"train": 11, "val": 5}
    assert Counter(row["meta"]["task"] for row in dpo) == {
        "prefer_higher_h_within_tier": 12,
        "hard_filter_overrides_h_score": 4,
    }

    qwen = RECORD["records"]["qwen_data"]
    assert (qwen["sft_total"], qwen["sft_train"], qwen["sft_val"]) == (43, 34, 9)
    assert qwen["sft_tasks"] == {
        "m21_design_proposal": 24,
        "fab_loop_proposal": 5,
        "fab_chimera_proposal": 10,
        "reject_failed_filter": 4,
    }
    assert (qwen["dpo_total"], qwen["dpo_train"], qwen["dpo_val"]) == (16, 11, 5)
    assert qwen["dpo_tasks"] == {
        "prefer_higher_h_within_tier": 12,
        "hard_filter_overrides_h_score": 4,
    }
    template = RECORD["records"]["ai_redesign"]["training_template"]
    assert template["executed"] is False
    assert template["data"] == {
        "sft_samples": 43,
        "sft_train": 34,
        "sft_val": 9,
        "dpo_pairs": 16,
        "dpo_train": 11,
        "dpo_val": 5,
    }

    notebook_path = PROJECT / "notebooks" / "03-qwen-peptide-lora.ipynb"
    assert RECORD["sources"]["03-qwen-peptide-lora.ipynb"]["sha256"] == pipeline.sha256(
        notebook_path
    )
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    code_cells = [cell for cell in notebook["cells"] if cell["cell_type"] == "code"]
    assert len(notebook["cells"]) == template["cells"] == 16
    assert len(code_cells) == template["code_cells"] == 7
    assert all(cell.get("outputs") == [] for cell in code_cells)
    assert all(cell.get("execution_count") is None for cell in code_cells)
    source = "\n".join(
        "".join(cell.get("source", [])) for cell in notebook["cells"] if cell["cell_type"] == "code"
    )
    for needle in (
        'MODEL_ID = "Qwen/Qwen2.5-1.5B-Instruct"',
        "r=16",
        "lora_alpha=32",
        "lora_dropout=0.05",
        "SFT_STEPS = 60",
        "GRAD_ACC = 4",
        "LR = 2e-4",
        "torch.optim.AdamW",
        "BETA = 0.1",
        "DPO_STEPS = 30",
        "DPO_BATCH = 2",
        "DPO_GRAD_ACC = 2",
        "DPO_LR = 1e-4",
        "temperature=0.85",
        "top_p=0.95",
    ):
        assert needle in source, needle
