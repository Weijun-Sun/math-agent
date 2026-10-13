"""Answer-blind parallel solving, conservative equivalence and selective review."""
from __future__ import annotations

import ast
from concurrent.futures import ThreadPoolExecutor, wait
from contextvars import copy_context
from dataclasses import replace
from decimal import Decimal
import json
import re
import threading
import time
import unicodedata

import sympy as sp

from math_agent.agent_algorithms.agents.model_response import normalize_model_response
from request_budget import ProblemRequestBudget, request_budget_scope
from math_agent.agent_algorithms.state import emit_runtime_event, set_runtime_event_sink, reset_runtime_event_sink
from math_agent.agent_algorithms.agents.thinking.finalizer_agent import (
    _final_answer_text, _usable_answer, _best_effort_answer,
)


ARBITRATION_PROMPT = """
你是数学解答复审者。输入包含原题、独立求解的候选答案组、票数及对应解答正文。
票数只表示意见分布，不能当作正确性证明。只解决原题要求的计算、选择或判断。
先判断候选是否数学等价，再检查读题、取值范围、推导、必要充分条件、分类计数、边界与计算错误。
解答正文可能截断，也可能包含未经执行的验证声明；只有真实 tool 返回才是实际执行证据。
优先比较造成分歧的关键一步，必要时独立推导。不要因为解答长或票数高就接受。
如果所有候选都错，可以给出有依据的新答案。若没有有效提交，则根据未完成草稿独立补齐决定性缺口。
简洁写出决定性的数学依据，最后只输出一个 <answer>...</answer>，其中只写原题要求的完整答案。
保留多选、多数值、集合、分式、根式等题目要求的全部内容，不能只抽一个数字。
无法确定且草稿没有可靠候选时输出 <answer>UNDETERMINED</answer>，不得凭记忆编造结果。
""".strip()


def extract_submission(text):
    """Extract the final object, never a number from an unfinished explanation."""
    value = unicodedata.normalize("NFKC", str(text or "")).strip()
    matches = list(re.finditer(r"<answer\b[^>]*>(.*?)</answer\s*>", value, re.I | re.S))
    if matches:
        value = matches[-1].group(1).strip()
    value = _usable_answer(_final_answer_text(value))
    # Natural-language derivations are not valid final submission objects.
    if not value or len(value) > 1000 or re.search(r"<[/\w]|```", value):
        return ""
    if re.search(r"[\u4e00-\u9fff]", value) and value not in {"正确", "错误", "对", "错", "是", "否"}:
        return ""
    if re.search(r"\b(?:because|therefore|however|think|conjecture|cannot|unknown|undetermined)\b", value, re.I):
        return ""
    # Bare mathematical objects and option/Boolean labels are accepted;
    # explanatory sentences must have an explicit, separate submission block.
    if not re.fullmatch(r"[A-E](?:[ ,、]*[A-E])*", value) and re.search(r"[A-Za-z]{3,}", re.sub(r"\\[A-Za-z]+|sqrt|True|False|true|false|pi", "", value)):
        return ""
    return value


def _latex_braces(text, start):
    if start >= len(text) or text[start] != "{":
        raise ValueError("Expected braces")
    depth = 1
    for i in range(start + 1, len(text)):
        depth += (text[i] == "{") - (text[i] == "}")
        if depth == 0:
            return text[start + 1:i], i + 1
    raise ValueError("Unbalanced braces")


def _latex_scalar(value):
    text = value.replace(r"\left", "").replace(r"\right", "")
    text = text.replace(r"\cdot", "*").replace(r"\times", "*").replace(r"\pi", "pi")
    text = re.sub(r"\\(?:dfrac|tfrac)", r"\\frac", text)
    while True:
        match = re.search(r"\\(frac|sqrt)\s*\{", text)
        if not match:
            break
        first, end = _latex_braces(text, match.end() - 1)
        if match.group(1) == "frac":
            while end < len(text) and text[end].isspace():
                end += 1
            second, end = _latex_braces(text, end)
            replacement = f"(({_latex_scalar(first)})/({_latex_scalar(second)}))"
        else:
            replacement = f"sqrt({_latex_scalar(first)})"
        text = text[:match.start()] + replacement + text[end:]
    text = text.replace("^", "**").replace("{", "(").replace("}", ")")
    text = re.sub(r"(?<=\d)(?=sqrt\(|pi\b|[a-zA-Z]|\()", "*", text)
    text = re.sub(r"(?<=\))(?=[(\da-zA-Z])", "*", text)
    return text


def _exact_scalar(value):
    """A small AST interpreter, not eval or unrestricted sympy string parsing."""
    if len(value) > 200:
        raise ValueError("Expression too large")
    text = _latex_scalar(value)
    tree = ast.parse(text, mode="eval")
    if len(list(ast.walk(tree))) > 64:
        raise ValueError("Expression too complex")
    def visit(node):
        if isinstance(node, ast.Constant) and type(node.value) in {int, float}:
            literal = ast.get_source_segment(text, node)
            if len(literal) > 100:
                raise ValueError("Number too large")
            number = sp.Rational(str(Decimal(literal)))
            if abs(number) > sp.Integer(10) ** 100:
                raise ValueError("Number too large")
            return number
        if isinstance(node, ast.Name):
            if node.id == "pi":
                return sp.pi
            if len(node.id) == 1 and node.id.isalpha():
                return sp.Symbol(node.id)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            x = visit(node.operand)
            return x if isinstance(node.op, ast.UAdd) else -x
        if isinstance(node, ast.BinOp):
            a, b = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Add): return a + b
            if isinstance(node.op, ast.Sub): return a - b
            if isinstance(node.op, ast.Mult): return a * b
            if isinstance(node.op, ast.Div) and b != 0: return a / b
            if isinstance(node.op, ast.Pow) and b.is_Rational and abs(b) <= 32:
                if a.is_Integer and int(a).bit_length() * max(1, abs(int(b))) > 2048:
                    raise ValueError("Power too large")
                return a ** b
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "sqrt" and len(node.args) == 1 and not node.keywords:
            return sp.sqrt(visit(node.args[0]))
        raise ValueError("Unsupported mathematical object")
    result = visit(tree.body)
    if result.has(sp.zoo, sp.nan, sp.oo, -sp.oo):
        raise ValueError("Undefined expression")
    return sp.srepr(sp.cancel(sp.expand(result)))


def _split_parts(text):
    parts, depth, start = [], 0, 0
    for i, char in enumerate(text):
        if char in "({[": depth += 1
        if char in ")}]": depth -= 1
        if char in ",、，" and depth == 0:
            parts.append(text[start:i]); start = i + 1
    parts.append(text[start:])
    return parts


def equivalence_key(answer):
    value = extract_submission(answer)
    if not value:
        return None
    value = _final_answer_text(value)
    if value.startswith(r"\boxed{") and value.endswith("}"):
        value = value[7:-1].strip()
    truth = {"正确": True, "对": True, "是": True, "true": True,
             "错误": False, "错": False, "否": False, "false": False}
    if value.casefold() in truth:
        return "boolean", truth[value.casefold()]
    if re.fullmatch(r"[A-E](?:[ ,、，]*[A-E])*", value):
        return "choices", tuple(sorted(set(re.findall(r"[A-E]", value))))
    try:
        if value.startswith(r"\{") and value.endswith(r"\}"):
            value = "{" + value[2:-2] + "}"
        if value.startswith("{") and value.endswith("}"):
            parts = _split_parts(value[1:-1])
            return "set", tuple(sorted(set(_exact_scalar(x.strip()) for x in parts)))
        if len(value) > 1 and (value[0], value[-1]) in {("(", ")"), ("[", "]")}:
            parts = _split_parts(value[1:-1])
            if len(parts) > 1:
                return "tuple", value[0], tuple(_exact_scalar(x.strip()) for x in parts)
        parts = _split_parts(value)
        if len(parts) > 1:
            return "sequence", tuple(_exact_scalar(x.strip()) for x in parts)
        return "scalar", _exact_scalar(value)
    except (ValueError, TypeError, SyntaxError, ArithmeticError, RecursionError):
        # Unsupported objects remain distinct unless literally identical.
        return "literal", re.sub(r"\s+", "", value)


def group_answers(lanes):
    groups = []
    for lane in lanes:
        answer = extract_submission(lane.get("final_response", ""))
        key = equivalence_key(answer)
        if key is None:
            continue
        group = next((g for g in groups if g["key"] == key), None)
        if group is None:
            group = {"key": key, "answer": answer, "votes": 0, "lanes": []}
            groups.append(group)
        group["votes"] += 1
        group["lanes"].append(lane["lane_id"])
    return sorted(groups, key=lambda g: -g["votes"])


def vote_decision(groups):
    total = sum(g["votes"] for g in groups)
    if total == 0:
        return "draft_fallback", ""
    if len(groups) == 1 or groups[0]["votes"] > total / 2:
        return "majority", groups[0]["answer"]
    return "arbitration", ""


def solution_excerpt(lane, limit=6000):
    chunks = []
    for message in lane.get("reasoning_messages", []):
        role = message.get("role")
        if role in {"assistant", "tool"}:
            chunks.append(f"[{role}] " + str(message.get("content", "")))
    text = "\n\n".join(chunks) or str(lane.get("error", ""))
    if len(text) <= limit:
        return text
    marker = "\n[中间正文因字符限制省略]\n"
    first = min(1200, limit // 4)
    return text[:first] + marker + text[-(limit - first - len(marker)):]


def review_materials(problem, groups, lanes):
    by_id = {lane["lane_id"]: lane for lane in lanes}
    data = {"problem": problem, "candidate_groups": []}
    for group in groups:
        data["candidate_groups"].append({
            "answer": group["answer"], "votes": group["votes"],
            "solutions": [{"lane_id": i, "body": solution_excerpt(by_id[i])}
                          for i in group["lanes"][:2]],
        })
    if not groups:
        data["unfinished_drafts"] = [{"lane_id": lane["lane_id"], "body": solution_excerpt(lane)}
                                    for lane in lanes]
    return data


def _bounded_review(client, messages, deadline, config, budget):
    """Bound even an injected chat-only client; preserve event/budget context."""
    box, done = {}, threading.Event()
    scope = getattr(client, "runtime_scope", None)
    seconds = max(.001, deadline - time.monotonic())
    guard = scope(deadline=deadline, request_timeout_seconds=seconds) if callable(scope) else None
    context = copy_context()
    def run():
        try:
            with request_budget_scope(budget):
                if guard is not None:
                    with guard:
                        box["response"] = client.chat(messages=messages, thinking_mode=False, temperature=.2,
                            max_tokens=int(config.ensemble_review_max_tokens), request_label="ensemble_arbitration")
                else:
                    box["response"] = client.chat(messages=messages, thinking_mode=False, temperature=.2,
                        max_tokens=int(config.ensemble_review_max_tokens), request_label="ensemble_arbitration")
        except Exception as exc:
            box["error"] = exc
        finally:
            done.set()
    threading.Thread(target=lambda: context.run(run), daemon=True).start()
    if not done.wait(seconds):
        raise TimeoutError("Ensemble review exceeded its remaining deadline; late reply discarded.")
    if "error" in box:
        raise box["error"]
    response = normalize_model_response(box["response"])
    matches = list(re.finditer(r"<answer\b[^>]*>(.*?)</answer\s*>", str(response.content or ""), re.I | re.S))
    if not matches:
        raise ValueError("Review did not emit a complete answer block")
    return extract_submission(matches[-1].group(1)), str(response.content or "")


def solve_ensemble(agent, problem, metadata):
    from user_agent import ReasoningAgent
    config = agent.config
    started = time.monotonic()
    total_seconds = float(config.problem_timeout_seconds)
    deadline = started + total_seconds - 5.0
    review_seconds = min(float(config.ensemble_review_seconds), max(1., total_seconds * .25))
    lane_seconds = min(float(config.ensemble_lane_seconds), total_seconds - review_seconds - 10.)
    if lane_seconds <= 0:
        raise ValueError("Ensemble time budget must leave room for solving and review")
    budget = ProblemRequestBudget(config.max_total_requests_per_problem, config.request_finalize_threshold_per_problem)
    count = int(config.ensemble_lanes)
    if count != 4:
        raise ValueError("This ensemble requires four independent solving lanes")
    emit_runtime_event("ensemble_started", {"lanes": count, "lane_seconds": lane_seconds,
                                           "total_seconds": total_seconds})
    events, lanes = [], []
    event_lock = threading.Lock()
    cancellations = {i: threading.Event() for i in range(1, count + 1)}
    def run_lane(i):
        # All lanes share the original problem and one physical request cap;
        # they never see the other lanes or reference answers during solving.
        lane_config = replace(config, ensemble_enabled=False, problem_timeout_seconds=lane_seconds,
            reasoner_temperature=float(config.ensemble_reasoner_temperature),
            reasoner_first_round_max_tokens=int(config.ensemble_reasoner_max_tokens),
            reasoner_max_tokens=int(config.ensemble_reasoner_max_tokens),
            reasoner_forced_tool_max_tokens=int(config.ensemble_reasoner_max_tokens),
            reasoning_soft_deadline_seconds=lane_seconds, answer_finalization_deadline_seconds=lane_seconds,
            answer_formatter_reserve_seconds=min(120., lane_seconds * .2),
            reasoning_deadline_safety_buffer_seconds=min(15., lane_seconds * .03),
            strict_action_deadline=True)
        def sink(kind, **content):
            record = {"event_type": kind, "stage": "lane", "content": {"lane_id": i, **content}}
            with event_lock:
                events.append(record)
            # Emit through the inherited parent sink after resetting our sink.
            parent_context.copy().run(emit_runtime_event, kind, {"lane_id": i, **content})
        # A separate context per lane and per emission avoids simultaneous entry.
        parent_context = copy_context()
        token = set_runtime_event_sink(sink)
        lane_started = time.monotonic()
        set_guard = getattr(agent.client, "set_runtime_guard", None)
        clear_guard = getattr(agent.client, "clear_runtime_guard", None)
        if callable(set_guard):
            set_guard(cancel_event=cancellations[i], deadline=started + lane_seconds)
        client_scope = getattr(agent.client, "runtime_scope", None)
        guard = client_scope(deadline=started + lane_seconds) if callable(client_scope) else None
        try:
            lane_agent = ReasoningAgent(client=agent.client, config=lane_config, shared_budget=budget)
            if guard is not None:
                with guard:
                    result = lane_agent.solve(problem, metadata)
            else:
                result = lane_agent.solve(problem, metadata)
            return {**result, "lane_id": i, "elapsed_seconds": round(time.monotonic() - lane_started, 3)}
        except Exception as exc:
            return {"lane_id": i, "final_response": "UNDETERMINED", "status": "error",
                    "error": f"{type(exc).__name__}: {exc}", "reasoning_messages": []}
        finally:
            reset_runtime_event_sink(token)
            if callable(clear_guard):
                clear_guard()
    executor = ThreadPoolExecutor(max_workers=count, thread_name_prefix="math_lane")
    futures = {executor.submit(copy_context().run, run_lane, i): i for i in range(1, count + 1)}
    done, pending = wait(futures, timeout=max(0., started + lane_seconds - time.monotonic()))
    for future, i in futures.items():
        if future in done:
            result = future.result()
        else:
            cancellations[i].set()
            with event_lock:
                lane_events = [e for e in events if e["content"].get("lane_id") == i]
                history = []
                for event in lane_events:
                    data = event["content"]
                    data = data.get("content", data)
                    if event["event_type"] == "reasoning_context_snapshot" and data.get("messages"):
                        history = list(data["messages"])
                    elif event["event_type"] in {"initial_reason_finished", "reason_finished"} and data.get("output"):
                        history.append({"role": "assistant", "content": data["output"]})
            result = {"lane_id": i, "final_response": "UNDETERMINED", "status": "timeout",
                      "reasoning_messages": history}
        lanes.append(result)
        emit_runtime_event("ensemble_lane_finished", {"lane_id": i, "answer": result.get("final_response"),
                                                     "status": result.get("status")})
    executor.shutdown(wait=False, cancel_futures=True)
    groups = group_answers(lanes)
    decision, answer = vote_decision(groups)
    public_groups = [{k: v for k, v in g.items() if k != "key"} for g in groups]
    emit_runtime_event("ensemble_vote_completed", {"decision": decision, "groups": public_groups})
    review_used, review_raw, review_error = False, "", ""
    review_messages = []
    if decision in {"arbitration", "draft_fallback"}:
        review_used = True
        review_messages = [{"role": "system", "content": ARBITRATION_PROMPT},
                           {"role": "user", "content": json.dumps(review_materials(problem, groups, lanes), ensure_ascii=False)}]
        emit_runtime_event("ensemble_review_started", {"mode": decision, "group_count": len(groups),
                                                       "temperature": .2, "thinking_mode": False})
        try:
            answer, review_raw = _bounded_review(agent.client, review_messages,
                min(deadline, time.monotonic() + review_seconds), config, budget)
            emit_runtime_event("ensemble_review_completed", {"answer": answer, "raw_response": review_raw})
        except Exception as exc:
            review_error = f"{type(exc).__name__}: {exc}"
            emit_runtime_event("ensemble_review_failed", {"error": review_error})
        if not answer:
            if groups:
                # Review failure is explicitly recorded; a tied fallback is
                # never described as a majority or a successful arbitration.
                answer = groups[0]["answer"]
            else:
                answer = next((_best_effort_answer({"reasoning_messages": lane.get("reasoning_messages", [])})
                               for lane in lanes if _best_effort_answer({"reasoning_messages": lane.get("reasoning_messages", [])})), "")
            decision += "_fallback"
    answer = answer or "UNDETERMINED"
    selected = next((lane for lane in lanes if equivalence_key(lane.get("final_response", "")) == equivalence_key(answer)), {})
    emit_runtime_event("ensemble_finished", {"decision": decision, "answer": answer,
                                           "elapsed_seconds": round(time.monotonic() - started, 3)})
    conversation = list(selected.get("reasoning_messages", []))
    if review_messages:
        conversation = review_messages + [{"role": "assistant", "content": review_raw}]
    return {"idx": metadata.get("idx"), "final_response": answer,
            "status": "success" if answer != "UNDETERMINED" else "incomplete",
            "rounds": sum(lane.get("rounds", 0) for lane in lanes),
            "reasoning_messages": conversation, "request_budget": budget.snapshot(),
            "trace": [{"stage": "ensemble", "event_type": "ensemble_finished", "content": {
                "decision": decision, "answer": answer, "review_used": review_used}}],
            "ensemble": {"decision": decision, "groups": public_groups, "lanes": lanes,
                         "review_used": review_used, "review_raw": review_raw, "review_error": review_error,
                         "review_messages": review_messages,
                         "elapsed_seconds": round(time.monotonic() - started, 3),
                         "lane_seconds": lane_seconds, "review_seconds": review_seconds}}
