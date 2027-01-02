"""
Independent verification script for Study 01:
"If AI links to your website, does it recommend your brand?"

Source: esizemore/ai-visibility-ladder-study (Hugging Face, ODC-By 1.0).
DOI: 10.5281/zenodo.25029614
Run: python verify.py
Outputs verified metrics to stdout and writes verified_summary.json.
"""
import csv
import gzip
import json
from collections import Counter, defaultdict
from pathlib import Path

DATA_DIR = Path(__file__).parent / "data"


def load_csv(filename: str):
    path = DATA_DIR / filename
    if filename.endswith(".gz"):
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    with open(path, "r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def ans_key(row):
    return (row["run"], row["prompt_id"], row["engine"])


def main():
    industries = {r["industry"]: r for r in load_csv("industries.csv")}
    prompts = {r["prompt_id"]: r for r in load_csv("prompts.csv")}
    runs = load_csv("runs.csv")
    answers = load_csv("answers.csv")
    brand_cells = load_csv("brand_cells.csv.gz")

    print("=== DATASET OVERVIEW ===")
    print(f"Industries: {len(industries)}")
    print("Industry kinds:", Counter(r["kind"] for r in industries.values()))
    print(f"Prompts: {len(prompts)}")
    print(f"Runs: {len(runs)} ({[r['capture_date'] for r in runs]})")
    print(f"Total answer rows: {len(answers)}")
    print(f"Answer statuses: {dict(Counter(a['status'] for a in answers))}")

    ans_map = {ans_key(a): a for a in answers}
    judged_keys = {ans_key(a) for a in answers if a["status"] == "judged"}
    print(f"Judged answers: {len(judged_keys)}")
    print("Engines in judged answers:", dict(Counter(a["engine_name"] for a in answers if a["status"] == "judged")))

    cells_by_ans = defaultdict(list)
    for c in brand_cells:
        k = ans_key(c)
        if k in judged_keys:
            cells_by_ans[k].append(c)

    ans_with_clean_link = []
    ans_linked_passed_over = []  # >=1 clean-linked brand NOT rec AND >=1 other tracked brand rec
    ans_linked_none_rec = []  # >=1 clean-linked brand, NONE of the linked brands rec

    by_engine = defaultdict(lambda: {
        "with_link": 0, "passed_over": 0, "recs_total": 0, "recs_no_link": 0,
        "clean_links": 0, "clean_links_not_rec": 0, "clean_links_neg": 0,
        "named_clean_links": 0, "named_clean_links_not_rec": 0,
    })
    by_kind = defaultdict(lambda: {"with_link": 0, "passed_over": 0, "recs_total": 0, "recs_no_link": 0, "clean_links": 0, "clean_links_not_rec": 0})
    by_prompt_type = defaultdict(lambda: {
        "clean_links": 0, "clean_links_not_rec": 0,
        "named_clean_links": 0, "named_clean_links_not_rec": 0,
        "recs_total": 0, "recs_no_link": 0,
        "by_engine": defaultdict(lambda: {"clean_links": 0, "clean_links_not_rec": 0}),
    })
    b2b_best_options = {"clean_links": 0, "clean_links_not_rec": 0, "recs_total": 0, "recs_no_link": 0}

    total_clean_links = 0
    clean_links_not_rec = 0
    clean_links_ghost = 0
    clean_links_neg = 0
    total_named_clean_links = 0
    named_clean_links_not_rec = 0
    total_recs = 0
    recs_without_link = 0

    for k in judged_keys:
        a = ans_map[k]
        eng = a["engine_name"]
        kind = industries[a["industry"]]["kind"]
        ptype = prompts[a["prompt_id"]]["prompt_type"]
        cells = cells_by_ans[k]

        clean_linked = [c for c in cells if c["linked"] == "1" and c.get("linked_via_named_sibling") != "1"]
        recommended = [c for c in cells if c["recommended"] == "1"]

        for c in recommended:
            total_recs += 1
            by_engine[eng]["recs_total"] += 1
            by_kind[kind]["recs_total"] += 1
            by_prompt_type[ptype]["recs_total"] += 1
            if kind == "B2B software" and ptype == "best_options":
                b2b_best_options["recs_total"] += 1
            if c["linked"] != "1":
                recs_without_link += 1
                by_engine[eng]["recs_no_link"] += 1
                by_kind[kind]["recs_no_link"] += 1
                by_prompt_type[ptype]["recs_no_link"] += 1
                if kind == "B2B software" and ptype == "best_options":
                    b2b_best_options["recs_no_link"] += 1

        for c in clean_linked:
            total_clean_links += 1
            by_engine[eng]["clean_links"] += 1
            by_kind[kind]["clean_links"] += 1
            by_prompt_type[ptype]["clean_links"] += 1
            by_prompt_type[ptype]["by_engine"][eng]["clean_links"] += 1
            if kind == "B2B software" and ptype == "best_options":
                b2b_best_options["clean_links"] += 1
            if c["recommended"] != "1":
                clean_links_not_rec += 1
                by_engine[eng]["clean_links_not_rec"] += 1
                by_kind[kind]["clean_links_not_rec"] += 1
                by_prompt_type[ptype]["clean_links_not_rec"] += 1
                by_prompt_type[ptype]["by_engine"][eng]["clean_links_not_rec"] += 1
                if kind == "B2B software" and ptype == "best_options":
                    b2b_best_options["clean_links_not_rec"] += 1
            if c["named"] != "1":
                clean_links_ghost += 1
            else:
                total_named_clean_links += 1
                by_engine[eng]["named_clean_links"] += 1
                by_prompt_type[ptype]["named_clean_links"] += 1
                if c["recommended"] != "1":
                    named_clean_links_not_rec += 1
                    by_engine[eng]["named_clean_links_not_rec"] += 1
                    by_prompt_type[ptype]["named_clean_links_not_rec"] += 1
            if c["rung"] == "1":
                clean_links_neg += 1
                by_engine[eng]["clean_links_neg"] += 1

        if clean_linked:
            ans_with_clean_link.append(k)
            by_engine[eng]["with_link"] += 1
            by_kind[kind]["with_link"] += 1

            linked_not_rec = [c for c in clean_linked if c["recommended"] != "1"]
            if linked_not_rec and recommended:
                ans_linked_passed_over.append(k)
                by_engine[eng]["passed_over"] += 1
                by_kind[kind]["passed_over"] += 1
            if all(c["recommended"] != "1" for c in clean_linked):
                ans_linked_none_rec.append(k)

    print("\n=== CORE METRICS (INDEPENDENTLY VERIFIED) ===")
    n_link_ans = len(ans_with_clean_link)
    n_passed = len(ans_linked_passed_over)
    pct_passed = (n_passed / n_link_ans * 100) if n_link_ans else 0
    print(f"Judged answers with >=1 clean tracked-brand link: {n_link_ans:,}")
    print(f"Of those, >=1 linked brand passed over while another brand recommended: {n_passed:,} ({pct_passed:.1f}%)")
    print(f"Of those, NO linked brand was recommended at all: {len(ans_linked_none_rec):,} ({len(ans_linked_none_rec)/n_link_ans*100:.1f}%)")

    print("\nBrand-cell level (clean links, excl. sibling domain artefacts):")
    print(f"  Total clean brand-link cells: {total_clean_links:,}")
    print(f"  Clean links NOT recommended: {clean_links_not_rec:,} ({clean_links_not_rec/total_clean_links*100:.1f}%)")
    print(f"  Ghost citations (linked, never named): {clean_links_ghost:,} ({clean_links_ghost/total_clean_links*100:.1f}%)")
    print(f"  Named + linked NOT recommended (excl. ghosts): {named_clean_links_not_rec:,} / {total_named_clean_links:,} ({named_clean_links_not_rec/total_named_clean_links*100:.1f}%)")
    print(f"  Linked with negative sentiment (rung 1): {clean_links_neg:,} ({clean_links_neg/total_clean_links*100:.2f}%)")
    print(f"  Total brand recommendations: {total_recs:,}")
    print(f"  Recommendations WITHOUT link to brand site: {recs_without_link:,} ({recs_without_link/total_recs*100:.1f}%)")

    print("\n=== BY ENGINE ===")
    engine_summary = {}
    for eng, d in sorted(by_engine.items()):
        p_over = (d["passed_over"] / d["with_link"] * 100) if d["with_link"] else 0
        p_nolink = (d["recs_no_link"] / d["recs_total"] * 100) if d["recs_total"] else 0
        p_link_not_rec = (d["clean_links_not_rec"] / d["clean_links"] * 100) if d["clean_links"] else 0
        p_named_not_rec = (d["named_clean_links_not_rec"] / d["named_clean_links"] * 100) if d["named_clean_links"] else 0
        p_neg = (d["clean_links_neg"] / d["clean_links"] * 100) if d["clean_links"] else 0
        print(f"  {eng:20s} | link_ans={d['with_link']:4d} | passed_over={d['passed_over']:3d} ({p_over:5.1f}%) | link_not_rec={p_link_not_rec:5.1f}% | named_not_rec={p_named_not_rec:5.1f}% | neg={d['clean_links_neg']} ({p_neg:.2f}%) | rec_no_link={p_nolink:5.1f}%")
        engine_summary[eng] = {
            "answers_with_brand_link": d["with_link"],
            "passed_over_answers": d["passed_over"],
            "passed_over_pct": round(p_over, 1),
            "clean_links": d["clean_links"],
            "clean_links_not_recommended": d["clean_links_not_rec"],
            "clean_links_not_recommended_pct": round(p_link_not_rec, 1),
            "named_clean_links": d["named_clean_links"],
            "named_clean_links_not_recommended": d["named_clean_links_not_rec"],
            "named_clean_links_not_recommended_pct": round(p_named_not_rec, 1),
            "linked_with_negative_sentiment": d["clean_links_neg"],
            "linked_with_negative_sentiment_pct": round(p_neg, 2),
            "recommendations_total": d["recs_total"],
            "recommendations_without_link": d["recs_no_link"],
            "recommendations_without_link_pct": round(p_nolink, 1),
        }

    print("\n=== BY PROMPT TYPE (INTENT) ===")
    prompt_type_summary = {}
    for ptype, d in sorted(by_prompt_type.items()):
        p_link_not_rec = (d["clean_links_not_rec"] / d["clean_links"] * 100) if d["clean_links"] else 0
        p_named_not_rec = (d["named_clean_links_not_rec"] / d["named_clean_links"] * 100) if d["named_clean_links"] else 0
        p_nolink = (d["recs_no_link"] / d["recs_total"] * 100) if d["recs_total"] else 0
        print(f"  {ptype:15s} | links_not_rec={d['clean_links_not_rec']:4d}/{d['clean_links']:4d} ({p_link_not_rec:5.1f}%) | named_not_rec={p_named_not_rec:5.1f}% | rec_no_link={d['recs_no_link']:5d}/{d['recs_total']:5d} ({p_nolink:5.1f}%)")
        eng_breakdown = {}
        for eng, ed in sorted(d["by_engine"].items()):
            ep = (ed["clean_links_not_rec"] / ed["clean_links"] * 100) if ed["clean_links"] else 0
            eng_breakdown[eng] = {
                "clean_links": ed["clean_links"],
                "clean_links_not_recommended": ed["clean_links_not_rec"],
                "clean_links_not_recommended_pct": round(ep, 1),
            }
        prompt_type_summary[ptype] = {
            "clean_links": d["clean_links"],
            "clean_links_not_recommended": d["clean_links_not_rec"],
            "clean_links_not_recommended_pct": round(p_link_not_rec, 1),
            "named_clean_links": d["named_clean_links"],
            "named_clean_links_not_recommended": d["named_clean_links_not_rec"],
            "named_clean_links_not_recommended_pct": round(p_named_not_rec, 1),
            "recommendations_total": d["recs_total"],
            "recommendations_without_link": d["recs_no_link"],
            "recommendations_without_link_pct": round(p_nolink, 1),
            "by_engine": eng_breakdown,
        }

    b2b_bo_summary = {
        "clean_links": b2b_best_options["clean_links"],
        "clean_links_not_recommended": b2b_best_options["clean_links_not_rec"],
        "clean_links_not_recommended_pct": round(b2b_best_options["clean_links_not_rec"] / b2b_best_options["clean_links"] * 100, 1),
        "recommendations_total": b2b_best_options["recs_total"],
        "recommendations_without_link": b2b_best_options["recs_no_link"],
        "recommendations_without_link_pct": round(b2b_best_options["recs_no_link"] / b2b_best_options["recs_total"] * 100, 1),
    }
    print(f"  B2B best_options| links_not_rec={b2b_bo_summary['clean_links_not_recommended']}/{b2b_bo_summary['clean_links']} ({b2b_bo_summary['clean_links_not_recommended_pct']}%) | rec_no_link={b2b_bo_summary['recommendations_without_link']}/{b2b_bo_summary['recommendations_total']} ({b2b_bo_summary['recommendations_without_link_pct']}%)")

    print("\n=== BY INDUSTRY KIND ===")
    kind_summary = {}
    for kind, d in sorted(by_kind.items()):
        p_over = (d["passed_over"] / d["with_link"] * 100) if d["with_link"] else 0
        p_nolink = (d["recs_no_link"] / d["recs_total"] * 100) if d["recs_total"] else 0
        p_link_not_rec = (d["clean_links_not_rec"] / d["clean_links"] * 100) if d["clean_links"] else 0
        print(f"  {kind:22s} | link_ans={d['with_link']:4d} | passed_over={d['passed_over']:3d} ({p_over:5.1f}%) | link_not_rec={p_link_not_rec:5.1f}% | recs={d['recs_total']:5d} | rec_no_link={p_nolink:5.1f}%")
        kind_summary[kind] = {
            "answers_with_brand_link": d["with_link"],
            "passed_over_answers": d["passed_over"],
            "passed_over_pct": round(p_over, 1),
            "clean_links": d["clean_links"],
            "clean_links_not_recommended": d["clean_links_not_rec"],
            "clean_links_not_recommended_pct": round(p_link_not_rec, 1),
            "recommendations_total": d["recs_total"],
            "recommendations_without_link": d["recs_no_link"],
            "recommendations_without_link_pct": round(p_nolink, 1),
        }

    # Verify Salesforce vs HubSpot Perplexity example
    print("\n=== VERIFYING SALESFORCE vs HUBSPOT EXAMPLES ===")
    sf_hs_cases = []
    crm_both_named = {"both": 0, "hs_only": 0, "sf_only": 0, "neither": 0}
    crm_both_linked = {"both": 0, "hs_only": 0, "sf_only": 0, "neither": 0}
    for k in judged_keys:
        a = ans_map[k]
        if a["industry"] != "crm":
            continue
        cells = {c["brand_key"]: c for c in cells_by_ans[k]}
        sf = cells.get("salesforce")
        hs = cells.get("hubspot")
        if not (sf and hs):
            continue
        if sf["linked"] == "1" and sf["recommended"] != "1" and hs["recommended"] == "1":
            sf_hs_cases.append((k, a, sf, hs))
        if sf["named"] == "1" and hs["named"] == "1":
            if sf["recommended"] == "1" and hs["recommended"] == "1":
                crm_both_named["both"] += 1
            elif hs["recommended"] == "1":
                crm_both_named["hs_only"] += 1
            elif sf["recommended"] == "1":
                crm_both_named["sf_only"] += 1
            else:
                crm_both_named["neither"] += 1
        if sf["linked"] == "1" and hs["linked"] == "1":
            if sf["recommended"] == "1" and hs["recommended"] == "1":
                crm_both_linked["both"] += 1
            elif hs["recommended"] == "1":
                crm_both_linked["hs_only"] += 1
            elif sf["recommended"] == "1":
                crm_both_linked["sf_only"] += 1
            else:
                crm_both_linked["neither"] += 1

    print("CRM where both named:", crm_both_named, "total:", sum(crm_both_named.values()))
    print("CRM where both linked:", crm_both_linked, "total:", sum(crm_both_linked.values()))
    print(f"Found {len(sf_hs_cases)} CRM cases where Salesforce linked (not rec) & HubSpot recommended:")

    answer_texts = {ans_key(r): r["answer_text"] for r in load_csv("answer_text.csv.gz")}
    saved_examples = []
    for k, a, sf, hs in sf_hs_cases:
        p = prompts[a["prompt_id"]]
        txt = answer_texts.get(k, "")
        print(f"\n  Key: {k} | Date: {a['capture_date']} | Engine: {a['engine_name']}")
        print(f"  Prompt ({a['prompt_id']}): {p['prompt']}")
        print(f"  SF: named={sf['named']}, linked={sf['linked']}, rec={sf['recommended']}, sent={sf['sentiment']}, rung={sf['rung']}, link={sf['brand_link']}")
        print(f"      evidence: {sf['judge_evidence']}")
        print(f"  HS: named={hs['named']}, linked={hs['linked']}, rec={hs['recommended']}, sent={hs['sentiment']}, rung={hs['rung']}, link={hs['brand_link']}")
        print(f"      evidence: {hs['judge_evidence']}")
        print(f"  Excerpt:\n{txt[:1100]}\n  ---")
        saved_examples.append({
            "run": a["run"],
            "capture_date": a["capture_date"],
            "prompt_id": a["prompt_id"],
            "prompt": p["prompt"],
            "engine": a["engine_name"],
            "salesforce": {
                "named": sf["named"] == "1",
                "linked": sf["linked"] == "1",
                "recommended": sf["recommended"] == "1",
                "sentiment": sf["sentiment"],
                "rung": int(sf["rung"]),
                "brand_link": sf["brand_link"],
                "judge_evidence": sf["judge_evidence"],
            },
            "hubspot": {
                "named": hs["named"] == "1",
                "linked": hs["linked"] == "1",
                "recommended": hs["recommended"] == "1",
                "sentiment": hs["sentiment"],
                "rung": int(hs["rung"]),
                "brand_link": hs["brand_link"],
                "judge_evidence": hs["judge_evidence"],
            },
            "answer_excerpt": txt[:1400],
        })

    summary = {
        "dataset": "esizemore/ai-visibility-ladder-study",
        "doi": "10.5281/zenodo.25029614",
        "license": "ODC-By 1.0",
        "capture_dates": [r["capture_date"] for r in runs],
        "industries_count": len(industries),
        "prompts_count": len(prompts),
        "judged_answers": len(judged_keys),
        "answers_with_clean_brand_link": n_link_ans,
        "answers_linked_brand_passed_over_for_another": n_passed,
        "answers_linked_brand_passed_over_pct": round(pct_passed, 1),
        "answers_no_linked_brand_recommended": len(ans_linked_none_rec),
        "answers_no_linked_brand_recommended_pct": round(len(ans_linked_none_rec) / n_link_ans * 100, 1),
        "clean_brand_link_cells": total_clean_links,
        "clean_brand_links_not_recommended": clean_links_not_rec,
        "clean_brand_links_not_recommended_pct": round(clean_links_not_rec / total_clean_links * 100, 1),
        "ghost_citations": clean_links_ghost,
        "ghost_citations_pct": round(clean_links_ghost / total_clean_links * 100, 1),
        "named_clean_brand_link_cells": total_named_clean_links,
        "named_clean_brand_links_not_recommended": named_clean_links_not_rec,
        "named_clean_brand_links_not_recommended_pct": round(named_clean_links_not_rec / total_named_clean_links * 100, 1),
        "linked_with_negative_sentiment": clean_links_neg,
        "linked_with_negative_sentiment_pct": round(clean_links_neg / total_clean_links * 100, 2),
        "total_recommendations": total_recs,
        "recommendations_without_link": recs_without_link,
        "recommendations_without_link_pct": round(recs_without_link / total_recs * 100, 1),
        "by_engine": engine_summary,
        "by_prompt_type": prompt_type_summary,
        "b2b_best_options": b2b_bo_summary,
        "by_industry_kind": kind_summary,
        "crm_both_named_overlap": crm_both_named,
        "crm_both_linked_overlap": crm_both_linked,
        "sf_linked_hs_recommended_examples": saved_examples,
    }
    out_path = Path(__file__).parent / "verified_summary.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(f"\nSaved verified summary to {out_path}")


if __name__ == "__main__":
    main()
