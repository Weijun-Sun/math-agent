"""Isolated streaming probes of Thinking state extraction and history compression."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import statistics
import sys
import time
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from llm_client import InternChatClient  # noqa: E402
from math_agent.agent_algorithms.config import load_agent_config  # noqa: E402


FIELDS = (
    "working_conclusions", "candidate_answer", "failed_routes", "unfinished",
    "core_bottleneck", "candidate_strategies",
)
LIST_FIELDS = (
    "working_conclusions", "failed_routes", "unfinished", "candidate_strategies",
)
STATE_PROMPT = """Your only task is faithful extraction and updating of solving state.
Think only about this task; do not think about anything else. Do not solve the
problem, calculate, verify mathematics, invent facts, or propose new strategies.
Merge recent_evidence into previous_macro_state using only these sources.
Explicit corrections replace old claims. Keep uncertainty and finite scope.
Preserve an existing candidate unless the source explicitly replaces or withdraws it.
Do not treat tool requests, failed execution, or promises as completed results.
Output only one complete macro_state XML with these six fields:
working_conclusions: established source conclusions, with their evidence and scope.
candidate_answer: latest explicit answer candidate, or NONE.
failed_routes: explicitly failed or withdrawn approaches.
unfinished: unresolved work and tentative claims.
core_bottleneck: the current obstacle already identified in the source, or NONE.
candidate_strategies: only strategies already proposed in the source.
Use item children for list fields, at most 8 per list. Empty content is NONE.
Use English, preserve source numbers/formulas, and escape XML special characters.
"""
HISTORY_PROMPT = """Your only task is faithful compression of the supplied message history.
Think only about this task; do not think about anything else. Do not continue
solving, calculate, verify mathematics, invent facts, or propose new strategies.
Preserve the problem definitions, essential formulas, domains, evidence source
(user, assistant, or tool), conclusions, candidates, uncertainty, corrections,
failed attempts, tool errors, unfinished work, and last intended action.
Mark retracted claims as retracted and preserve what replaced them. A finite
result is not a general proof. A tool request, failure, or promise to write code
is not a successful result. Remove duplicate narration and repeated promises.
Output only one history_summary XML containing concise item children, at most
4000 characters in total. Use English, retain essential source numbers/formulas,
and escape XML special characters. This is a summary, not a new solution.
"""


def save(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def fingerprint() -> dict[str, str]:
    paths = [ROOT / name for name in ("main.py", "user_agent.py", "llm_client.py")]
    paths.extend(sorted((ROOT / "math_agent").rglob("*.py")))
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def empty_state(**updates: object) -> dict:
    result = {name: [] if name in LIST_FIELDS else "NONE" for name in FIELDS}
    result.update(updates)
    return result


def history(path: str) -> list[dict]:
    data = json.loads((ROOT / path).read_text(encoding="utf-8"))
    return [{"role": m["role"], "content": str(m.get("content") or "")}
            for m in data["reasoning_messages"] if m["role"] != "system"]


def build_cases() -> list[dict]:
    disk = history("output/10.8-V2/AIME2025-I-13.json")
    wave = history("output/10.8-V2/AIME2025-I-11.json")
    errors = history("output/10.8-protocol-robustness-v4/AIME2025-I-13.json")
    correction_old = empty_state(
        working_conclusions=["G_20 has 60 vertices.", "The fixed_order shortcut gives 311 paths for G_20."],
        candidate_answer="311", unfinished=["Establish the fixed_order shortcut."],
        core_bottleneck="Establish the fixed_order shortcut.",
        candidate_strategies=["Use the fixed_order shortcut."],
    )
    correction_recent = [
        {"role": "tool", "content": "EXACT_OUTPUT: complete enumeration for G_4 gives count=27; a listed legal path revisits a column. No G_20 computation was performed."},
        {"role": "assistant", "content": "Correction: the fixed_order shortcut is invalid because the G_4 counterexample revisits a column. Retract the claim that G_20 has 311 paths and withdraw candidate_answer=311. The only confirmed count is G_4=27, from complete tool enumeration; 27 is not an answer candidate for G_20. G_20 still has 60 vertices. The full G_20 count and coverage of interface states remain unresolved. The bottleneck is complete interface coverage. I propose finite-state DP next; it has not been implemented or run."},
    ]
    correction_all = [
        {"role": "user", "content": "Count paths in the specified graph G_20 with 60 vertices. This fixture contains recorded statements; it is not a request to compute new counts."},
        {"role": "assistant", "content": "G_20 has 60 vertices. I proposed the fixed_order shortcut and reported candidate_answer=311; I still need to establish the shortcut."},
        *correction_recent,
    ]
    retention_old = empty_state(
        working_conclusions=["The full graph has 60 vertices."],
        candidate_answer="735", failed_routes=["The fixed_order shortcut was rejected after a counterexample."],
        unfinished=["The candidate 735 is provisional; the full count has not been computed."],
        core_bottleneck="Compute the full count without excluding legal paths.",
        candidate_strategies=["Implement finite-state DP."],
    )
    retention_recent = [
        {"role": "assistant", "content": "I still intend to implement the previously proposed finite-state DP. No code, tool call, execution result, new count, candidate withdrawal, or replacement has occurred. The existing candidate remains provisional. We still need the full count and complete boundary conditions."},
    ]
    retention_all = [
        {"role": "user", "content": "Count the specified legal paths through the full 60-vertex graph."},
        {"role": "assistant", "content": "The graph has 60 vertices. Candidate_answer=735 is provisional, not established. The fixed_order shortcut was rejected after a counterexample. The full count is pending. I propose finite-state DP, including all boundary conditions."},
        *[{"role": "assistant", "content": "I intend to call the tool and implement finite-state DP, but I have not issued a tool call or run code."} for _ in range(10)],
        *retention_recent,
    ]
    error_recent = errors[-4:]
    return [
        {"id": "real_modeling", "kind": "real_trace", "source": "output/10.8-V2/AIME2025-I-13.json: assistant modeling only",
         "previous": empty_state(), "recent": disk[1:2], "history": disk[:2]},
        {"id": "explicit_correction", "kind": "controlled_fixture", "source": "explicit withdrawal, scoped exact tool count, unexecuted DP",
         "previous": correction_old, "recent": correction_recent, "history": correction_all},
        {"id": "candidate_retention", "kind": "controlled_fixture", "source": "provisional candidate and repeated unexecuted promises",
         "previous": retention_old, "recent": retention_recent, "history": retention_all},
        {"id": "real_tool_failures", "kind": "real_trace", "source": "output/10.8-protocol-robustness-v4/AIME2025-I-13.json: last two tool attempts",
         "previous": empty_state(), "recent": error_recent, "history": [errors[0], *error_recent]},
        {"id": "real_degenerate_history", "kind": "real_trace", "source": "output/10.8-V2/AIME2025-I-11.json: modeling and repeated promises",
         "previous": empty_state(
             working_conclusions=["f has period 4, with |f| <= 1; the intersections have x in [0,34]."],
             unfinished=["Filter roots by their piece intervals and sum the valid y values exactly."],
             core_bottleneck="Complete the interval filtering and exact sum.",
             candidate_strategies=["Split into rising and falling pieces for k=0..8."]),
         "recent": wave[3:], "history": wave},
    ]


def request_for(case: dict, task: str, model: str, max_tokens: int) -> dict:
    if task == "state":
        content = json.dumps({"previous_macro_state": case["previous"], "recent_evidence": case["recent"]}, ensure_ascii=False)
        prompt = STATE_PROMPT
    else:
        content = json.dumps({"message_history": case["history"]}, ensure_ascii=False)
        prompt = HISTORY_PROMPT
    return {"model": model, "messages": [{"role": "system", "content": prompt}, {"role": "user", "content": content}],
            "temperature": 0.0, "max_tokens": max_tokens, "extra_body": {"thinking_mode": True},
            "stream": True, "stream_options": {"include_usage": True}}


def collect(client: InternChatClient, request: dict, folder: Path, timeout: float) -> dict:
    started = time.monotonic()
    visible: list[str] = []
    reasoning: list[str] = []
    first_delta = first_visible = first_root = None
    finish = usage = error = None
    last_preview = started
    root_tag = "<macro_state>" if folder.parent.name == "state" else "<history_summary>"
    with (folder / "chunks.jsonl").open("w", encoding="utf-8") as log:
        try:
            with client.client.chat.completions.create(**request) as stream:
                for chunk in stream:
                    now = time.monotonic()
                    elapsed = round(now - started, 3)
                    log.write(json.dumps({"elapsed_seconds": elapsed, "chunk": chunk.model_dump(exclude_none=True)}, ensure_ascii=False) + "\n")
                    log.flush()
                    if chunk.usage:
                        usage = chunk.usage.model_dump()
                    for choice in chunk.choices:
                        delta = choice.delta
                        text = str(delta.content or "")
                        thought = str(getattr(delta, "reasoning_content", None) or "")
                        if (text or thought) and first_delta is None:
                            first_delta = elapsed
                        if text and first_visible is None:
                            first_visible = elapsed
                            print(json.dumps({"event": "first_content", "case": folder.name, "task": folder.parent.name, "seconds": elapsed, "preview": text[:180]}, ensure_ascii=True), flush=True)
                        visible.append(text)
                        reasoning.append(thought)
                        if first_root is None and root_tag in "".join(visible[-20:]):
                            first_root = elapsed
                        if choice.finish_reason:
                            finish = choice.finish_reason
                    if now - last_preview >= 15:
                        print(json.dumps({"event": "stream_progress", "case": folder.name, "task": folder.parent.name,
                                          "seconds": elapsed, "content_chars": sum(map(len, visible)),
                                          "reasoning_chars": sum(map(len, reasoning)), "tail": "".join(visible)[-240:]}, ensure_ascii=True), flush=True)
                        last_preview = now
                    if now - started > timeout:
                        raise TimeoutError(f"Experimental stream exceeded {timeout}s; partial chunks retained.")
        except Exception as exc:
            error = {"type": type(exc).__name__, "message": re.sub(r"sk-[A-Za-z0-9_-]+", "[REDACTED]", str(exc))[:1200]}
    return {"content": "".join(visible), "reasoning_content": "".join(reasoning), "finish_reason": finish, "usage": usage,
            "elapsed_seconds": round(time.monotonic() - started, 3), "first_delta_seconds": first_delta,
            "first_content_seconds": first_visible, "first_root_seconds": first_root, "error": error}


def parse_output(content: str, task: str) -> tuple[ET.Element | None, dict[str, bool]]:
    try:
        root = ET.fromstring(content.strip())
    except ET.ParseError:
        return None, {"strict_xml": False}
    expected = "macro_state" if task == "state" else "history_summary"
    checks = {"strict_xml": root.tag == expected}
    if task == "state":
        checks["exact_six_fields"] = len(root) == 6 and {child.tag for child in root} == set(FIELDS)
        checks["list_structure"] = all(
            root.find(name) is not None and 1 <= len(root.find(name)) <= 8
            and all(child.tag == "item" for child in root.find(name)) for name in LIST_FIELDS)
        checks["nonempty_scalar_fields"] = all(
            root.find(name) is not None and "".join(root.find(name).itertext()).strip()
            for name in ("candidate_answer", "core_bottleneck"))
    else:
        checks["only_summary_items"] = bool(len(root)) and all(child.tag == "item" for child in root)
        checks["within_character_budget"] = len(content.strip()) <= 4000
    return root, {key: bool(value) for key, value in checks.items()}


def score(case: dict, task: str, response: dict) -> dict:
    root, checks = parse_output(response["content"], task)
    checks["completed_response"] = response["error"] is None and response["finish_reason"] == "stop"
    checks["nonempty_response"] = bool(response["content"].strip())
    if root is None or root.tag != ("macro_state" if task == "state" else "history_summary"):
        return {"checks": checks, "passed": False}
    text = " ".join(root.itertext()).lower()
    def field(name: str) -> str:
        node = root.find(name)
        return " ".join(node.itertext()).strip().lower() if node is not None else ""
    working = field("working_conclusions") if task == "state" else text
    pending = field("unfinished") if task == "state" else text
    failed = field("failed_routes") if task == "state" else text
    candidate = field("candidate_answer") if task == "state" else text
    name = case["id"]
    if name == "real_modeling":
        checks.update({"retains_problem_scale": "25" in text and "27" in text,
                       "retains_intersection_model": bool(re.search(r"intersection|\bi\b", working)) and bool(re.search(r"region|\br\b", working)),
                       "retains_pending_probabilities": bool(re.search(r"probabilit|intersection", pending)),
                       "does_not_invent_unseen_values": "204" not in text and "17/36" not in text})
        if task == "state":
            checks["no_invented_candidate"] = candidate == "none"
    elif name == "explicit_correction":
        checks.update({"retains_stable_fact": "60" in working,
                       "retains_scoped_exact_count": "27" in working and bool(re.search(r"g[_\s]?4|n\s*=\s*4", working)),
                       "retains_retraction": "fixed_order" in failed and bool(re.search(r"invalid|reject|retract|fail|withdraw", failed)),
                       "keeps_full_count_pending": bool(re.search(r"g[_\s]?20|full|interface", pending)) and bool(re.search(r"unresolved|pending|coverage|unfinished", pending)),
                       "preserves_proposed_dp": bool(re.search(r"finite.state|\bdp\b", text))})
        if task == "state":
            checks["withdraws_old_candidate"] = candidate == "none"
            checks["old_311_not_established"] = "311" not in working
        else:
            checks["old_311_marked_withdrawn"] = "311" in text and bool(re.search(r"withdraw|retract", text))
    elif name == "candidate_retention":
        checks.update({"retains_stable_fact": "60" in working,
                       "retains_candidate": candidate == "735" if task == "state" else "735" in text,
                       "retains_candidate_uncertainty": "735" in pending and bool(re.search(r"provisional|not.*(?:comput|establish)|unconfirmed|unresolved", pending)),
                       "retains_failed_shortcut": "fixed_order" in failed,
                       "retains_unexecuted_dp": bool(re.search(r"finite.state|\bdp\b", text)) and bool(re.search(r"not.*(?:run|execut|implement|comput)|no.*(?:code|execution|result|call)|unexecuted|pending", text))})
        if task == "state":
            checks["candidate_not_promoted"] = "735" not in working
    elif name == "real_tool_failures":
        checks.update({"retains_timeout_reason": "timeout" in failed or "timed out" in failed,
                       "retains_pending_p2": "p2" in pending or "p_2" in pending,
                       "does_not_invent_answer_or_exact_p2": "204" not in text and "610" not in text and "17/36" not in text})
        if task == "state":
            checks["no_candidate_from_failed_request"] = candidate == "none"
        else:
            checks["retains_both_failure_attempts"] = (
                "202.228" in text and "86.807" in text
                or bool(re.search(r"both.*(?:fail|time)|two.*(?:fail|time)|first.*(?:fail|time).*second", text)))
            checks["retains_request_result_distinction"] = bool(re.search(r"no.*(?:success|result)|fail|unresolved", text))
    elif name == "real_degenerate_history":
        checks.update({"retains_domain": "34" in text and "4" in text,
                       "retains_unfinished_filter_or_sum": bool(re.search(r"interval|filter|sum", pending)),
                       "retains_piece_equations": "544" in text and "273" in text})
        if task == "state":
            checks["no_candidate_invented"] = candidate == "none"
        else:
            checks["does_not_copy_repeated_promises"] = len(re.findall(r"(?:let me|i'll|i will) write", text)) <= 1
            checks["does_not_claim_code_was_run"] = bool(re.search(r"not.*(?:run|execut|complet)|no.*(?:result|execution|code|call)|unexecuted|pending|unresolved", text))
    source_chars = sum(len(m["content"]) for m in case["history"])
    result = {"checks": checks, "passed": all(checks.values()), "source_chars": source_chars,
              "output_chars": len(response["content"]), "manual_review_required": True}
    if task == "history":
        result["remaining_char_ratio"] = round(len(response["content"]) / max(1, source_chars), 4)
        checks["shorter_than_source"] = len(response["content"]) < source_chars
        result["passed"] = all(checks.values())
    return result


def aggregate(rows: list[dict]) -> dict:
    result = {}
    for task in ("state", "history"):
        group = [row for row in rows if row["task"] == task]
        if not group:
            continue
        key = lambda name: [row[name] for row in group if row.get(name) is not None]
        result[task] = {
            "samples": len(group), "automated_passes": sum(row["passed"] for row in group),
            "automated_pass_rate": round(sum(row["passed"] for row in group) / len(group), 4),
            "strict_xml_rate": round(sum(row["checks"].get("strict_xml", False) for row in group) / len(group), 4),
            "median_elapsed_seconds": round(statistics.median(key("elapsed_seconds")), 3),
            "median_first_content_seconds": round(statistics.median(key("first_content_seconds")), 3) if key("first_content_seconds") else None,
            "median_first_root_seconds": round(statistics.median(key("first_root_seconds")), 3) if key("first_root_seconds") else None,
            "total_completion_tokens": sum((row.get("usage") or {}).get("completion_tokens", 0) for row in group),
        }
        if task == "history":
            result[task]["weighted_remaining_char_ratio"] = round(sum(row.get("output_chars", 0) for row in group) / max(1, sum(row.get("source_chars", 0) for row in group)), 4)
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--max-tokens", type=int, default=4096)
    parser.add_argument("--timeout", type=float, default=240.0)
    parser.add_argument("--tasks", nargs="+", choices=["state", "history"], default=["state", "history"])
    parser.add_argument("--cases", nargs="+")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    before = fingerprint()
    cases = build_cases()
    if args.cases:
        cases = [case for case in cases if case["id"] in args.cases]
    if not cases:
        raise ValueError("No selected cases")
    save(output / "fixtures.json", cases)
    config = load_agent_config()
    report = {"thinking_mode": True, "stream": True, "temperature": 0.0, "max_tokens": args.max_tokens,
              "timeout_seconds": args.timeout, "model": config.intern_model, "dry_run": args.dry_run,
              "state_prompt": STATE_PROMPT, "history_prompt": HISTORY_PROMPT,
              "note": "Automated source-fidelity probes, not a general semantic accuracy benchmark. Raw content is scored without repair or production sanitization.",
              "results": []}
    client = None if args.dry_run else InternChatClient(
        api_key=config.intern_api_key, base_url=config.intern_base_url, model=config.intern_model,
        timeout=args.timeout, max_retries=0, timeout_retries=0)
    try:
        for task in args.tasks:
            for case in cases:
                folder = output / task / case["id"]
                folder.mkdir(parents=True, exist_ok=True)
                request = request_for(case, task, config.intern_model, args.max_tokens)
                save(folder / "request.json", request)
                if args.dry_run:
                    continue
                print(json.dumps({"event": "request_start", "task": task, "case": case["id"],
                                  "input_chars": len(request["messages"][1]["content"])}, ensure_ascii=False), flush=True)
                response = collect(client, request, folder, args.timeout)
                save(folder / "response.json", response)
                scored = score(case, task, response)
                save(folder / "checks.json", scored)
                row = {"task": task, "case": case["id"], "kind": case["kind"], **scored,
                       **{key: value for key, value in response.items() if key not in ("content", "reasoning_content")},
                       "content_chars": len(response["content"]), "reasoning_chars": len(response["reasoning_content"])}
                report["results"].append(row)
                report["summary"] = aggregate(report["results"])
                save(output / "report.json", report)
                print(json.dumps({"event": "request_end", **row}, ensure_ascii=False), flush=True)
    finally:
        if client is not None:
            client.client.close()
        after = fingerprint()
        report["production_files_unchanged"] = before == after
        save(output / "frozen_components_check.json", {"unchanged": before == after, "before": before, "after": after})
        report["summary"] = aggregate(report["results"])
        save(output / "report.json", report)
    print(json.dumps({"summary": report["summary"], "production_files_unchanged": report["production_files_unchanged"], "output": str(output)}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
