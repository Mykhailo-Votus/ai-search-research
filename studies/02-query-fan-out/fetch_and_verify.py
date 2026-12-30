"""
Download and independently verify Study 02:
"Same Question, Different Search Paths: How Stable Is AI Query Fan-Out?"

Source: cloro-dev/web-search-api-benchmark (MIT license, runs/agent-2026-11/results)
Run: python fetch_and_verify.py
"""
import json
import re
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
    total_queries = 0
    task_ids = set()
    datasets = Counter()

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
                ds = rec.get("dataset") or rec.get("benchmark") or "unknown"
                datasets[ds] += 1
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
                providers[pname][tid] = {
                    "dataset": ds,
                    "question": rec.get("question") or rec.get("prompt") or "",
                    "queries": qs,
                    "correct": rec.get("correct") if "correct" in rec else rec.get("is_correct"),
                }

    print(f"\n=== OVERVIEW ===")
    print(f"Providers: {len(providers)}")
    print(f"Unique tasks: {len(task_ids):,}")
    print(f"Total runs: {total_runs:,}")
    print(f"Total non-empty queries extracted: {total_queries:,}")
    print(f"Benchmarks/datasets (run counts): {dict(datasets)}")

    if total_queries == 0:
        print("First row preview for schema debugging:")
        print(json.dumps(first_row, indent=2)[:1500])
        return

    # Compare Perplexity Search API vs Google via SerpApi (same agent, same tasks!)
    p_a = providers["perplexity"]
    p_b = providers["serpapi"]
    common_tids = sorted(set(p_a.keys()) & set(p_b.keys()))

    with_q1 = 0
    same_q1 = 0
    both_have_q2_after_same_q1 = 0
    same_q2 = 0
    diff_q2 = 0
    jaccard_lt_half = 0
    zero_overlap_q2 = 0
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
                both_have_q2_after_same_q1 += 1
                if norm(qa[1]) == norm(qb[1]):
                    same_q2 += 1
                else:
                    diff_q2 += 1
                j = jaccard(qa[1], qb[1])
                if j < 0.5:
                    jaccard_lt_half += 1
                if j == 0.0:
                    zero_overlap_q2 += 1
                    if len(examples) < 5 and p_a[tid]["question"]:
                        examples.append({
                            "task_id": tid,
                            "dataset": p_a[tid]["dataset"],
                            "question": p_a[tid]["question"],
                            "step1_same": qa[0],
                            "perplexity_step2": qa[1],
                            "serpapi_step2": qb[1],
                            "perplexity_all": qa[:4],
                            "serpapi_all": qb[:4],
                        })

    print(f"\n=== PERPLEXITY vs SERPAPI (CLAUDE AGENT) ===")
    print(f"Common tasks with >=1 query in both: {with_q1:,}")
    print(f"Identical Step-1 query: {same_q1:,} ({same_q1/with_q1*100:.1f}%)")
    print(f"Of those, both ran a Step-2 query: {both_have_q2_after_same_q1:,}")
    if both_have_q2_after_same_q1:
        print(f"  Identical Step-2 query: {same_q2:,} ({same_q2/both_have_q2_after_same_q1*100:.1f}%)")
        print(f"  Different Step-2 query: {diff_q2:,} ({diff_q2/both_have_q2_after_same_q1*100:.1f}%)")
        print(f"  Jaccard < 0.5 on Step-2: {jaccard_lt_half:,} ({jaccard_lt_half/both_have_q2_after_same_q1*100:.1f}%)")
        print(f"  Zero word overlap on Step-2: {zero_overlap_q2:,} ({zero_overlap_q2/both_have_q2_after_same_q1*100:.1f}%)")

    # Also compute overall pairwise query overlap across ALL 12 providers for same tasks
    out = {
        "source": "cloro-dev/web-search-api-benchmark (runs/agent-2026-11/results)",
        "license": "MIT",
        "providers": len(providers),
        "unique_tasks": len(task_ids),
        "total_runs": total_runs,
        "total_queries": total_queries,
        "perplexity_vs_serpapi": {
            "tasks_with_q1_both": with_q1,
            "same_step1": same_q1,
            "same_step1_pct": round(same_q1 / with_q1 * 100, 1) if with_q1 else 0,
            "both_step2_after_same_step1": both_have_q2_after_same_q1,
            "same_step2": same_q2,
            "same_step2_pct": round(same_q2 / both_have_q2_after_same_q1 * 100, 1) if both_have_q2_after_same_q1 else 0,
            "diff_step2": diff_q2,
            "diff_step2_pct": round(diff_q2 / both_have_q2_after_same_q1 * 100, 1) if both_have_q2_after_same_q1 else 0,
            "jaccard_lt_half": jaccard_lt_half,
            "jaccard_lt_half_pct": round(jaccard_lt_half / both_have_q2_after_same_q1 * 100, 1) if both_have_q2_after_same_q1 else 0,
            "zero_overlap_step2": zero_overlap_q2,
            "zero_overlap_step2_pct": round(zero_overlap_q2 / both_have_q2_after_same_q1 * 100, 1) if both_have_q2_after_same_q1 else 0,
        },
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
