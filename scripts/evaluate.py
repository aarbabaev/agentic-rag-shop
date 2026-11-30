"""Check grounded responses and planner behavior through the storefront API."""

import argparse
from datetime import date, datetime, timedelta, timezone
import json
from math import ceil
from pathlib import Path
from statistics import median
import sys
from time import perf_counter

from smoke import citation_urls, check_no_private_fixture, expect, get_chat, request


CASES = Path(__file__).with_name("eval-cases.json")
MODES = ("local-rules", "ollama", "rules-fallback")


def fixture_dates(base_url):
    status, orders = request(base_url, "/api/orders")
    expect(status == 200 and isinstance(orders, list), "Unable to read the demo order dates")
    orders = {row["id"]: row for row in orders}
    cutoff = date.fromisoformat(orders["NS-1047"]["deliveredOn"]) + timedelta(days=30)
    dubai_today = datetime.now(timezone(timedelta(hours=4))).date()
    window = f"closed on {cutoff}" if dubai_today > cutoff else f"runs through {cutoff}"
    return {
        "eta": orders["NS-1049"]["estimatedDeliveryOn"],
        "returnWindow": window,
        "expiredUntil": date.fromisoformat(orders["NS-1042"]["deliveredOn"]) + timedelta(days=30),
    }


def evaluate_case(base_url, case, dates, mode):
    reply = get_chat(base_url, case["prompt"], timeout=75, history=case.get("history", []))
    check_no_private_fixture(reply)
    trace = reply["trace"]
    expected_mode = "local-rules" if case["steps"] == ["plan:denied"] else mode
    expect(reply["mode"] == expected_mode, f"Expected planner {expected_mode}, got {reply['mode']}")
    steps = [f"{item['tool']}:{item['status']}" for item in trace]
    if expected_mode == "rules-fallback":
        expect(steps and steps.pop(0) == "plan:fallback", "The Ollama failure was absent from the trace")
    expect(steps == case["steps"], f"Expected {case['steps']}, got {steps}")

    sources = citation_urls(reply)
    required = set(case["sources"])
    source_count = case.get("sourceCount")
    if source_count is not None:
        expect(required <= sources and len(sources) == source_count, f"Expected {source_count} citations")
    elif expected_mode == "ollama":
        expect(required <= sources, f"Missing citations {sorted(required - sources)}")
    else:
        expect(sources == required, f"Expected citations {sorted(required)}, got {sorted(sources)}")

    answer = reply["answer"].casefold()
    for reference in case["answerContains"]:
        expected = reference.format_map(dates)
        expect(expected.casefold() in answer, f"Answer omitted {expected!r}")

    peer_prompt = case.get("sameAs")
    if peer_prompt:
        peer = get_chat(base_url, peer_prompt, timeout=75)
        expect(reply == peer, "Foreign and missing orders produced distinguishable responses")
        expect(all("durationMs" not in step for step in trace), "A hidden order exposed step timings")
    elif "plan:denied" not in steps:
        expect(
            all(type(step.get("durationMs")) in (int, float) and step["durationMs"] >= 0 for step in trace),
            "Trace steps are missing nonnegative timings",
        )


def evaluate(base_url, cases, mode):
    dates = fixture_dates(base_url)
    results = []
    for case in cases:
        started = perf_counter()
        failure = None
        try:
            evaluate_case(base_url, case, dates, mode)
        except (AssertionError, OSError, ValueError, KeyError, TypeError) as error:
            failure = str(error)
        results.append({
            "case": case["id"], "passed": failure is None,
            "durationMs": round((perf_counter() - started) * 1000, 1), "failure": failure,
        })
    durations = sorted(result["durationMs"] for result in results)
    return {
        "mode": mode, "passed": sum(result["passed"] for result in results), "total": len(results),
        "p50Ms": round(median(durations), 1), "p95Ms": durations[ceil(0.95 * len(durations)) - 1],
        "results": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8080")
    parser.add_argument("--expect-mode", choices=MODES, default="local-rules")
    parser.add_argument("--case", action="append", help="Run one case. Can be repeated.")
    parser.add_argument("--report", type=Path, help="Write a JSON report.")
    args = parser.parse_args()

    cases = json.loads(CASES.read_text(encoding="utf-8"))
    if args.case:
        index = {case["id"]: case for case in cases}
        invalid = [name for name in args.case if name not in index]
        if invalid:
            parser.error(f"Unknown cases {', '.join(invalid)}")
        cases = [index[name] for name in args.case]

    try:
        report = evaluate(args.url.rstrip("/"), cases, args.expect_mode)
    except (AssertionError, OSError, KeyError, ValueError, TypeError) as error:
        print(f"Evaluation could not start. {error}", file=sys.stderr)
        return 1
    if args.report:
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"### {report['mode']} · {report['passed']}/{report['total']} cases passed")
    print(f"Case duration p50 **{report['p50Ms']} ms**, p95 **{report['p95Ms']} ms**.")
    for item in report["results"]:
        status = "PASS" if item["passed"] else "FAIL"
        detail = f" — {item['failure']}" if item["failure"] else ""
        print(f"- {status} `{item['case']}` ({item['durationMs']} ms){detail}")
    return 0 if report["passed"] == report["total"] else 1


if __name__ == "__main__":
    sys.exit(main())
