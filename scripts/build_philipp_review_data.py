"""Freeze the T4 review bundle and audit existing-case similarity. No LLM calls.

Run from repository root: .venv/bin/python scripts/build_philipp_review_data.py
"""

from __future__ import annotations

import csv
import argparse
import importlib.metadata
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import random
import shutil
import sys

os.environ["LEX_DRL_SIMILARITY"] = "embedding"
os.environ["LEX_DRL_RULE_ALIGN"] = "combined"
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

import numpy as np
from scipy import stats
from lex_drl.alignment import _get_embed_model
from lex_drl.cases import load_all_cases
from lex_drl.checklist import Cluster, Item, Gap, match_pairs, rank
from lex_drl.loop import score
from lex_drl.schema import LegalReasoningGraph
from lex_drl.statute_index import load_statute_index
from demo.review_data import (
    DEV_CASES,
    canonical_sections,
    citation_details,
    clean_question,
    jaccard,
    mask_names,
)

OUT = ROOT / "demo/data"
REPORT = ROOT / "docs/philipp_review"
RUN = ROOT / "results/loop/checklist_t4"
SOURCES = {}


def read(path):
    path = Path(path)
    SOURCES[str(path.relative_to(ROOT))] = hashlib.sha256(path.read_bytes()).hexdigest()
    return json.loads(path.read_text())


def save(name, data):
    (OUT / name).parent.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n")


def bootstrap_mean(x):
    rng = random.Random(0)
    ms = sorted(sum(rng.choices(x, k=len(x))) / len(x) for _ in range(10000))
    return [ms[250], ms[9749]]


def correlation(x, y):
    x, y = np.asarray(x), np.asarray(y)
    valid = np.isfinite(x) & np.isfinite(y)
    x, y = x[valid], y[valid]
    if len(x) < 4 or len(set(x)) < 2 or len(set(y)) < 2:
        return {"n": len(x), "rho": None, "ci": None, "p": None}
    rho, p = stats.spearmanr(x, y)
    rng = np.random.default_rng(0)
    bs = []
    for _ in range(2000):
        i = rng.integers(0, len(x), len(x))
        if len(set(x[i])) > 1 and len(set(y[i])) > 1:
            bs.append(float(stats.spearmanr(x[i], y[i]).statistic))
    return {
        "n": len(x),
        "rho": float(rho),
        "ci": np.quantile(bs, [0.025, 0.975]).tolist(),
        "p": float(p),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--bundle-only",
        action="store_true",
        help="Rebuild from the public graphs and saved checklist text, without local raw outputs.",
    )
    args = ap.parse_args()
    os.chdir(ROOT)
    OUT.mkdir(parents=True, exist_ok=True)
    REPORT.mkdir(parents=True, exist_ok=True)
    previous_manifest = (
        json.loads((OUT / "manifest.json").read_text()) if (OUT / "manifest.json").exists() else {}
    )
    cases = load_all_cases()
    assert len(cases) == 30
    for c in cases:
        p = next((ROOT / "data/cases").glob(f"{c.case_id}_*.md"))
        SOURCES[str(p.relative_to(ROOT))] = hashlib.sha256(p.read_bytes()).hexdigest()
    published = list(csv.DictReader((RUN / "rounds.csv").open()))
    summaries = list(csv.DictReader((RUN / "summary.csv").open()))
    for p in (RUN / "rounds.csv", RUN / "summary.csv", RUN / "LOOP_RESULTS.md"):
        SOURCES[str(p.relative_to(ROOT))] = hashlib.sha256(p.read_bytes()).hexdigest()
    store = read(RUN / "store_round_1.json")
    saved_provenance = read(OUT / "provenance.json") if (OUT / "provenance.json").exists() else {}
    read(ROOT / "data/statutes/index/statute_index.json")
    clusters = []
    for r in store:
        items = [Item(**(i | {"sections": frozenset(i["sections"])})) for i in r["items"]]
        rep = next(
            i
            for i, it in enumerate(items)
            if it.label == r["shown"]["label"] and it.source_case == r["shown"]["from"]
        )
        clusters.append(
            Cluster(
                kind=r["kind"],
                sections=frozenset(items[0].sections),
                jurisdiction=r["jurisdiction"],
                items=items,
                rep=rep,
            )
        )
    model = _get_embed_model()

    def embed(texts):
        return model.encode(texts, normalize_embeddings=True, show_progress_bar=False)

    def document_embed(texts):
        # Audit the full fact pattern, including the latter half of hard cases.
        # The historical retrieval/scoring embedding path above stays unchanged.
        chunks, spans = [], []
        for text in texts:
            ids = model.tokenizer.encode(
                text, add_special_tokens=False, truncation=False, verbose=False
            )
            start = len(chunks)
            for offset in range(0, max(1, len(ids)), 320):
                chunks.append(
                    model.tokenizer.decode(ids[offset : offset + 384], skip_special_tokens=True)
                )
                if offset + 384 >= len(ids):
                    break
            spans.append((start, len(chunks)))
        enc = embed(chunks)
        means = np.stack([enc[a:b].mean(axis=0) for a, b in spans])
        return means / np.linalg.norm(means, axis=1, keepdims=True)

    comparisons, graphs, public_cases, provenance, citation_audit = {}, {}, [], {}, []
    index = load_statute_index()
    for n, c in enumerate(cases, 1):
        cid = c.case_id
        public_cases.append(asdict(c) | {"used_in_development": cid in DEV_CASES})
        graphs[cid] = {}
        for stage in ("teacher", "baseline", "checklist"):
            p = (
                ROOT / f"data/outputs/graphs/{cid}_reference.json"
                if stage == "teacher"
                else ROOT
                / f"data/outputs/loop/checklist_t4/round_{0 if stage == 'baseline' else 1}/{cid}_agent_llama3_2b.json"
            )
            if args.bundle_only or not p.exists():
                p = OUT / f"graphs/{cid}_{stage}.json"
            g = read(p)
            LegalReasoningGraph.model_validate(g)
            graphs[cid][stage] = g
            save(f"graphs/{cid}_{stage}.json", g)
        teacher = LegalReasoningGraph.model_validate(graphs[cid]["teacher"])
        comparisons[cid] = {}
        for stage, rnd in (("baseline", 0), ("checklist", 1)):
            report, alignment = score(
                teacher, LegalReasoningGraph.model_validate(graphs[cid][stage])
            )
            expected = float(
                next(r["l_ged"] for r in published if r["case"] == cid and r["round"] == str(rnd))
            )
            if abs(report.l_ged - expected) > 1e-6:
                raise RuntimeError(
                    f"{cid}/{stage}: saved score {expected}, recomputed {report.l_ged}"
                )
            maps = {k: v for m in alignment.all_maps().values() for k, v in m.items()}
            comparisons[cid][stage] = {
                "l_ged": expected,
                "report": report.model_dump(),
                "teacher_to_student": maps,
            }
        npth = ROOT / f"data/outputs/loop/checklist_t4/round_1/{cid}_notes.txt"
        if args.bundle_only or not npth.exists():
            notes = saved_provenance[cid]["notes"]
        else:
            notes = npth.read_text()
            SOURCES[str(npth.relative_to(ROOT))] = hashlib.sha256(npth.read_bytes()).hexdigest()
        chosen = rank(clusters, c, "combined", embed=embed, support_weight=0.5)[:10]
        if not all(it.representative().label in notes for it in chosen):
            raise RuntimeError(f"{cid}: reconstructed selection differs from saved checklist")
        provenance[cid] = {
            "notes": notes,
            "items": [
                {
                    "key": cl.key,
                    "support": cl.support,
                    "representative": asdict(cl.representative())
                    | {"sections": sorted(cl.sections)},
                    "source_cases": sorted({i.source_case for i in cl.items}),
                }
                for cl in chosen
            ],
        }
        print(f"Validated {n}/30: {cid}; scores and inserted checklist match", flush=True)
    save("cases.json", public_cases)
    save("comparisons.json", comparisons)
    save("provenance.json", provenance)
    save("store.json", store)

    # Separate factual, question, jurisdiction, and legal similarities.
    raw_f = document_embed([c.facts for c in cases])
    masked_f = document_embed([mask_names(c.facts, c.parties) for c in cases])
    qs = document_embed([clean_question(c.question) for c in cases])
    mats = {"facts": masked_f @ masked_f.T, "facts_raw": raw_f @ raw_f.T, "questions": qs @ qs.T}
    mats = {k: np.clip(v, -1, 1) for k, v in mats.items()}
    regime = lambda c: frozenset(
        "nyc" if x.upper() == "NYC" else "colorado" if x.upper() == "CO" else "texas"
        for x in c.jurisdiction_tags
    )
    sections, targets, unresolved = {}, {}, {}
    for c in cases:
        g = graphs[c.case_id]["teacher"]
        rules = {r["rid"]: r for r in g["rules"]}
        sections[c.case_id], targets[c.case_id], unresolved[c.case_id] = set(), [], 0
        for kind, nodes in [("R", g["rules"]), ("O", g["obligations"])]:
            for node in nodes:
                cite = (
                    node["citation"]
                    if kind == "R"
                    else rules.get(node["required_by"], {}).get("citation", node["required_by"])
                )
                parsed = canonical_sections(cite)
                normalized = "; ".join(k.split(":", 1)[1] for k in sorted(parsed))
                verdict = index.classify_citation("§ " + normalized) if parsed else "unresolved"
                flagged = "nyc:20-875" in parsed or verdict == "fabricated"
                nid = node["rid" if kind == "R" else "oid"]
                citation_audit.append(
                    {
                        "case": c.case_id,
                        "node": nid,
                        "citation": cite,
                        "normalized_sections": sorted(parsed),
                        "parsed": bool(parsed),
                        "flagged_fabricated": flagged,
                        "index_verdict": verdict,
                        "subsections": citation_details(cite),
                    }
                )
                if not parsed:
                    unresolved[c.case_id] += 1
                    continue
                if flagged:
                    continue
                sections[c.case_id].update(parsed)
                targets[c.case_id].append(Gap(nid, kind, node["label"], 1.0, parsed))
    per_case, pairs = [], []
    train_idxs = [i for i, c in enumerate(cases) if c.role == "training"]
    for i, c in enumerate(cases):
        nearest = {}
        for key, mat in mats.items():
            nearest[key] = [
                {"case": cases[j].case_id, "similarity": float(mat[i, j])}
                for j in sorted((j for j in train_idxs if j != i), key=lambda j: -mat[i, j])[:3]
            ]
        law = [
            (j, jaccard(sections[c.case_id], sections[cases[j].case_id]))
            for j in train_idxs
            if j != i
        ]
        nearest["sections"] = [
            {"case": cases[j].case_id, "similarity": v}
            for j, v in sorted(law, key=lambda x: -(x[1] if x[1] is not None else -1))[:3]
        ]
        filled = match_pairs(clusters, targets[c.case_id], embed=embed, min_sim=0.5)
        coverage = len(filled) / len(targets[c.case_id]) if targets[c.case_id] else None
        delta = (
            comparisons[c.case_id]["baseline"]["l_ged"]
            - comparisons[c.case_id]["checklist"]["l_ged"]
        )
        per_case.append(
            {
                "case": c.case_id,
                "role": c.role,
                "tier": c.tier,
                "nearest": nearest,
                "duty_coverage": coverage,
                "covered_duties": len(filled),
                "eligible_duties": len(targets[c.case_id]),
                "unresolved_citations": unresolved[c.case_id],
                "improvement": delta,
                "seen_regime_combination": any(regime(c) == regime(cases[j]) for j in train_idxs),
                "used_in_development": c.case_id in DEV_CASES,
            }
        )
        for j, d in enumerate(cases):
            pairs.append(
                {
                    "case": c.case_id,
                    "other": d.case_id,
                    "other_role": d.role,
                    **{k: float(v[i, j]) for k, v in mats.items()},
                    "regimes": jaccard(regime(c), regime(d)),
                    "sections": jaccard(sections[c.case_id], sections[d.case_id]),
                }
            )
    test = [r for r in per_case if r["role"] == "test"]
    correlations = {}
    for metric in ("facts", "facts_raw", "questions", "sections", "duty_coverage"):
        x = [
            r["duty_coverage"]
            if metric == "duty_coverage"
            else r["nearest"][metric][0]["similarity"]
            for r in test
        ]
        correlations[metric] = correlation(
            [np.nan if v is None else v for v in x], [r["improvement"] for r in test]
        )
    ordered = sorted(test, key=lambda r: r["nearest"]["facts"][0]["similarity"])
    groups = []
    for k, label in enumerate(
        ("Relatively lower similarity", "Middle similarity", "Relatively higher similarity")
    ):
        group = ordered[k * 5 : (k + 1) * 5]
        groups.append(
            {
                "label": label,
                "cases": [r["case"] for r in group],
                "mean_improvement": sum(r["improvement"] for r in group) / 5,
            }
        )
    similarity = {
        "case_ids": [c.case_id for c in cases],
        "pairs": pairs,
        "per_case": per_case,
        "correlations": correlations,
        "groups": groups,
        "citation_audit": citation_audit,
        "method": {
            "embedding": "BAAI/bge-small-en-v1.5",
            "semantic_gap_threshold": 0.5,
            "document_pooling": "384-token windows; 320-token stride; normalized mean",
            "section_normalization": "analysis-only; base sections; subsection detail retained",
            "correlation_bootstrap_replicates": 2000,
            "seed": 0,
        },
    }
    save("similarity.json", similarity)
    for name, data in [
        ("case_pairs.csv", pairs),
        (
            "case_similarity.csv",
            [
                {
                    "case": r["case"],
                    "role": r["role"],
                    "tier": r["tier"],
                    "nearest_training_case": r["nearest"]["facts"][0]["case"],
                    "facts_similarity": r["nearest"]["facts"][0]["similarity"],
                    "question_similarity": r["nearest"]["questions"][0]["similarity"],
                    "section_similarity": r["nearest"]["sections"][0]["similarity"],
                    "duty_coverage": r["duty_coverage"],
                    "lged_improvement": r["improvement"],
                    "used_in_development": r["used_in_development"],
                }
                for r in per_case
            ],
        ),
    ]:
        with (OUT / name).open("w") as f:
            w = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(data)
    base = [comparisons[r["case"]]["baseline"]["l_ged"] for r in test]
    patch = [comparisons[r["case"]]["checklist"]["l_ged"] for r in test]
    changes = [b - p for b, p in zip(base, patch)]
    summary = {
        "run": "checklist_t4",
        "n_train": 15,
        "n_test": 15,
        "baseline": sum(base) / 15,
        "checklist": sum(patch) / 15,
        "reduction_percent": 100 * (sum(base) - sum(patch)) / sum(base),
        "mean_reduction": sum(changes) / 15,
        "bootstrap_reduction_ci": bootstrap_mean(changes),
        "improved": sum(d > 0 for d in changes),
        "wilcoxon_p": float(stats.wilcoxon(changes).pvalue),
        "rounds": summaries,
        "retrieval": {"bm25_k10_precision": 0.33, "combined_k10_precision": 0.52},
        "placebo_mean_reduction": 1.3,
        "placebo_wilcoxon_p": 0.66,
        "important": "L-GED excludes citation disagreements; references are not expert validated.",
    }
    save("results.json", summary)
    save(
        "manifest.json",
        {
            "version": "philipp-review-t4-v1",
            "as_of": "April 2026 case scenarios",
            "model_teacher": "Claude Opus 4.6",
            "model_student": "Llama-3.2-3B-Instruct @ colab-t4",
            "run": "checklist_t4",
            "graphs": 90,
            "cases": 30,
            "alignment": "embedding + combined; threshold 0.55",
            "public_read_only": True,
            "rebuild_inputs": "public bundle"
            if args.bundle_only
            else "original sources with public-bundle fallback",
            "embedding_revision": getattr(
                model._first_module().auto_model.config, "_commit_hash", None
            ),
            "audit_method": similarity["method"],
            "library_versions": {
                name: importlib.metadata.version(name)
                for name in ("sentence-transformers", "transformers", "numpy", "scipy")
            },
            "source_sha256": SOURCES,
            "original_source_sha256": previous_manifest.get(
                "original_source_sha256", previous_manifest.get("source_sha256", SOURCES)
            ),
            "artifacts": {
                str(p.relative_to(OUT)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted(OUT.rglob("*"))
                if p.is_file() and p.name != "manifest.json"
            },
        },
    )
    print(
        json.dumps({"results": summary, "correlations": correlations, "groups": groups}, indent=2)
    )


if __name__ == "__main__":
    main()
