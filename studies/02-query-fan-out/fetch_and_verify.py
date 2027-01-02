"""
Download and independently verify Study 02:
"Same First Query, Different Next Steps: How AI Agents Diverge Across 12 Search APIs"

Source: cloro-dev/web-search-api-benchmark (MIT license, runs/agent-2026-11/results)
Run: python fetch_and_verify.py
"""
import json
import re
import statistics
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

RAW_BASE = "https://raw.githubusercontent.com/cloro-dev/web-search-api-benchmark/main/runs/agent-2026-11/results"
FILES = [
    "brave.jsonl",
    "cloro-noaio.jsonl",
    "cloro.jsonl",
    "exa.jsonl",
    "firecrawl.jsonl",
    "keenable.jsonl",
    "parallel.jsonl",
    "perplexity.jsonl",
    "serpapi-index.jsonl",
    "serpapi.jsonl",
    "tavily.jsonl",
    "youcom.jsonl",
]

DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)


def norm(q: str) -> str:
    return re.sub(r"\s+", " ", q.strip().lower())


def words(q: str) -> set:
    return set(re.findall(r"[a-z0-9]+", q.lower()))


def jaccard(a: str, b: str) -> float:
    wa, wb = words(a), words(b)
    if not wa and not wb:
        return 1.0
    if not wa or not wb:
        return 0.0
    return len(wa & wb) / len(wa | wb)


def main():
    for fname in FILES:
        dest = DATA_DIR / fname
        if not dest.exists():
            url = f"{RAW_BASE}/{fname}"
            print(f"[download] {fname} ...", end=" ", flush=True)
            urllib.request.urlretrieve(url, dest)
            print(f"OK ({dest.stat().st_size:,} bytes)")

    # Inspect schema from first row of perplexity.jsonl
    first_row = json.loads((DATA_DIR / "perplexity.jsonl").read_text(encoding="utf-8").splitlines()[0])
    print("Sample keys:", list(first_row.keys()))

    # Load all providers
    providers = {}
    total_runs = 0
    total_search_calls = 0
    total_queries = 0
    task_ids = set()
    datasets = Counter()
    queries_by_benchmark = Counter()
    missing_query_runs = Counter()

    for fname in FILES:
        pname = fname.replace(".jsonl", "")
        providers[pname] = {}
        with open(DATA_DIR / fname, encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                rec = json.loads(line)
                total_runs += 1
                tid = rec.get("id") or rec.get("task_id") or rec.get("question_id")
                task_ids.add(tid)
                ds = rec.get("set") or rec.get("dataset") or rec.get("benchmark") or "unknown"
                datasets[ds] += 1
                searches_n = int(rec.get("searches") or 0)
                total_search_calls += searches_n
                # Extract search queries list
                qs = rec.get("queries") or rec.get("search_queries") or []
                if not qs and isinstance(rec.get("tool_calls"), list):
                    qs = [tc.get("query") for tc in rec["tool_calls"] if isinstance(tc, dict) and tc.get("query")]
                if not qs and isinstance(rec.get("steps"), list):
                    for s in rec["steps"]:
                        if isinstance(s, dict) and s.get("query"):
                            qs.append(s["query"])
                qs = [q for q in qs if isinstance(q, str) and q.strip()]
                total_queries += len(qs)
                queries_by_benchmark[ds] += len(qs)
                if not qs and searches_n > 0:
                    missing_query_runs[ds] += 1
                providers[pname][tid] = {
                    "dataset": ds,
                    "question": rec.get("question") or rec.get("prompt") or "",
                    "queries": qs,
                    "searches": searches_n,
                    "correct": rec.get("correct") if "correct" in rec else rec.get("is_correct"),
                    "answer": rec.get("answer") or "",
                }

    print(f"\n=== OVERVIEW ===")
    print(f"Providers: {len(providers)}")
    print(f"Unique tasks: {len(task_ids):,}")
    print(f"Total runs: {total_runs:,}")
    print(f"Total search calls logged (incl. benchmarks without public query text): {total_search_calls:,}")
    print(f"Total non-empty query strings available: {total_queries:,}")
    print(f"Benchmarks/datasets (run counts): {dict(datasets)}")
    print(f"Available query strings by benchmark: {dict(queries_by_benchmark)}")
    print(f"Runs with searches>0 but omitted query text: {dict(missing_query_runs)}")

    if total_queries == 0:
        print("First row preview for schema debugging:")
        print(json.dumps(first_row, indent=2)[:1500])
        return

    # Helper to compare any two search backend configs on the same Claude agent & tasks
    def compare_pair(name_a: str, name_b: str, collect_examples: bool = False):
        p_a = providers[name_a]
        p_b = providers[name_b]
        common_tids = sorted(set(p_a.keys()) & set(p_b.keys()))

        with_q1 = 0
        same_q1 = 0
        both_q2 = 0
        same_q2 = 0
        diff_q2 = 0
        same_wordset_diff_str = 0
        jaccard_ge_80_diff_str = 0
        jaccard_lt_half = 0
        zero_overlap_q2 = 0
        by_bench = defaultdict(lambda: {"both_q2": 0, "diff_q2": 0, "jaccard_lt_half": 0, "zero_overlap": 0})
        examples = []

        for tid in common_tids:
            qa = p_a[tid]["queries"]
            qb = p_b[tid]["queries"]
            if not qa or not qb:
                continue
            with_q1 += 1
            if norm(qa[0]) == norm(qb[0]):
                same_q1 += 1
                if len(qa) >= 2 and len(qb) >= 2:
                    both_q2 += 1
                    ds = p_a[tid]["dataset"]
                    by_bench[ds]["both_q2"] += 1
                    j = jaccard(qa[1], qb[1])
                    if norm(qa[1]) == norm(qb[1]):
                        same_q2 += 1
                    else:
                        diff_q2 += 1
                        by_bench[ds]["diff_q2"] += 1
                        if words(qa[1]) == words(qb[1]):
                            same_wordset_diff_str += 1
                        if j >= 0.8:
                            jaccard_ge_80_diff_str += 1
                    if j < 0.5:
                        jaccard_lt_half += 1
                        by_bench[ds]["jaccard_lt_half"] += 1
                    if j == 0.0:
                        zero_overlap_q2 += 1
                        by_bench[ds]["zero_overlap"] += 1
                        if collect_examples and len(examples) < 5 and p_a[tid]["question"]:
                            examples.append({
                                "task_id": tid,
                                "dataset": ds,
                                "question": p_a[tid]["question"],
                                "step1_same": qa[0],
                                f"{name_a}_step2": qa[1],
                                f"{name_b}_step2": qb[1],
                                f"{name_a}_search_count": p_a[tid]["searches"],
                                f"{name_b}_search_count": p_b[tid]["searches"],
                                f"{name_a}_correct": p_a[tid]["correct"],
                                f"{name_b}_correct": p_b[tid]["correct"],
                                f"{name_a}_all": qa,
                                f"{name_b}_all": qb,
                            })

        bench_out = {}
        for ds, bd in sorted(by_bench.items()):
            n = bd["both_q2"]
            bench_out[ds] = {
                "both_step2_after_same_step1": n,
                "diff_step2": bd["diff_q2"],
                "diff_step2_pct": round(bd["diff_q2"] / n * 100, 1) if n else 0,
                "jaccard_lt_half": bd["jaccard_lt_half"],
                "jaccard_lt_half_pct": round(bd["jaccard_lt_half"] / n * 100, 1) if n else 0,
                "zero_overlap_step2": bd["zero_overlap"],
                "zero_overlap_step2_pct": round(bd["zero_overlap"] / n * 100, 1) if n else 0,
            }

        metrics = {
            "provider_a": name_a,
            "provider_b": name_b,
            "tasks_with_q1_both": with_q1,
            "same_step1": same_q1,
            "same_step1_pct": round(same_q1 / with_q1 * 100, 1) if with_q1 else 0,
            "both_step2_after_same_step1": both_q2,
            "same_step2": same_q2,
            "same_step2_pct": round(same_q2 / both_q2 * 100, 1) if both_q2 else 0,
            "diff_step2": diff_q2,
            "diff_step2_pct": round(diff_q2 / both_q2 * 100, 1) if both_q2 else 0,
            "same_wordset_diff_string": same_wordset_diff_str,
            "same_wordset_diff_string_pct": round(same_wordset_diff_str / both_q2 * 100, 1) if both_q2 else 0,
            "jaccard_ge_0_8_diff_string": jaccard_ge_80_diff_str,
            "jaccard_ge_0_8_diff_string_pct": round(jaccard_ge_80_diff_str / both_q2 * 100, 1) if both_q2 else 0,
            "jaccard_lt_half": jaccard_lt_half,
            "jaccard_lt_half_pct": round(jaccard_lt_half / both_q2 * 100, 1) if both_q2 else 0,
            "zero_overlap_step2": zero_overlap_q2,
            "zero_overlap_step2_pct": round(zero_overlap_q2 / both_q2 * 100, 1) if both_q2 else 0,
            "by_benchmark": bench_out,
        }
        return metrics, examples

    # Featured pair: Perplexity Search API vs Google via SerpApi
    p_vs_s, examples = compare_pair("perplexity", "serpapi", collect_examples=True)

    print(f"\n=== PERPLEXITY vs SERPAPI (CLAUDE AGENT) ===")
    print(f"Common tasks with >=1 query in both: {p_vs_s['tasks_with_q1_both']:,}")
    print(f"Identical Step-1 query: {p_vs_s['same_step1']:,} ({p_vs_s['same_step1_pct']}%)")
    print(f"Of those, both ran a Step-2 query: {p_vs_s['both_step2_after_same_step1']:,}")
    print(f"  Identical Step-2 wording: {p_vs_s['same_step2']:,} ({p_vs_s['same_step2_pct']}%)")
    print(f"  Different Step-2 wording: {p_vs_s['diff_step2']:,} ({p_vs_s['diff_step2_pct']}%)")
    print(f"    (Exact same word set, punctuation/duplicate diff only: {p_vs_s['same_wordset_diff_string']:,}, {p_vs_s['same_wordset_diff_string_pct']}%)")
    print(f"  Jaccard < 0.5 on Step-2: {p_vs_s['jaccard_lt_half']:,} ({p_vs_s['jaccard_lt_half_pct']}%)")
    print(f"  Zero word overlap on Step-2: {p_vs_s['zero_overlap_step2']:,} ({p_vs_s['zero_overlap_step2_pct']}%)")
    print("  By benchmark:", p_vs_s["by_benchmark"])

    # Compute ALL 66 provider pairs
    pnames = sorted(providers.keys())
    all_pairs = []
    for i in range(len(pnames)):
        for j in range(i + 1, len(pnames)):
            m, _ = compare_pair(pnames[i], pnames[j], collect_examples=False)
            all_pairs.append({
                "pair": f"{pnames[i]} vs {pnames[j]}",
                "both_step2": m["both_step2_after_same_step1"],
                "diff_step2": m["diff_step2"],
                "diff_step2_pct": m["diff_step2_pct"],
                "jaccard_lt_half_pct": m["jaccard_lt_half_pct"],
                "zero_overlap_step2_pct": m["zero_overlap_step2_pct"],
            })
    all_pairs.sort(key=lambda x: x["diff_step2_pct"])
    median_diff = round(statistics.median([x["diff_step2_pct"] for x in all_pairs]), 1)
    median_jlt5 = round(statistics.median([x["jaccard_lt_half_pct"] for x in all_pairs]), 1)
    median_zero = round(statistics.median([x["zero_overlap_step2_pct"] for x in all_pairs]), 1)

    print(f"\n=== ALL 66 SEARCH PROVIDER PAIRS ===")
    print(f"  Min:    {all_pairs[0]['pair']} -> {all_pairs[0]['diff_step2_pct']}% ({all_pairs[0]['diff_step2']}/{all_pairs[0]['both_step2']})")
    print(f"  Median: {median_diff}% (Jaccard < 0.5 median: {median_jlt5}%, zero overlap median: {median_zero}%)")
    print(f"  Max:    {all_pairs[-1]['pair']} -> {all_pairs[-1]['diff_step2_pct']}% ({all_pairs[-1]['diff_step2']}/{all_pairs[-1]['both_step2']})")

    out = {
        "source": "cloro-dev/web-search-api-benchmark (runs/agent-2026-11/results)",
        "license": "MIT",
        "providers": len(providers),
        "unique_tasks": len(task_ids),
        "total_runs": total_runs,
        "total_search_calls": total_search_calls,
        "total_queries": total_queries,
        "queries_by_benchmark": dict(queries_by_benchmark),
        "missing_query_runs_by_benchmark": dict(missing_query_runs),
        "all_66_pairs_summary": {
            "pair_count": len(all_pairs),
            "min_diff_step2": all_pairs[0],
            "median_diff_step2_pct": median_diff,
            "median_jaccard_lt_half_pct": median_jlt5,
            "median_zero_overlap_pct": median_zero,
            "max_diff_step2": all_pairs[-1],
        },
        "perplexity_vs_serpapi": p_vs_s,
        "all_66_pairs": all_pairs,
        "zero_overlap_examples": examples,
    }
    out_path = Path(__file__).parent / "verified_summary.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"\nSaved verified summary to {out_path}")
    if examples:
        print("\nSample zero-overlap divergence:")
        print(json.dumps(examples[0], indent=2))


if __name__ == "__main__":
    main()
