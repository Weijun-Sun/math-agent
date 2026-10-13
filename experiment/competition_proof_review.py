"""Blind mathematical process review, independent of benchmark answer grading."""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from llm_client import InternChatClient, configure_request_controller
from math_agent.agent_algorithms.config import load_agent_config
from math_agent.agent_algorithms.agents.model_response import normalize_model_response

PROMPT = """你是独立的数学过程审查者。你只看到题面和一次求解的真实记录，没看到标准答案。
检查提交值是否真的由正确的数学过程推出，不能因为最终值看起来合理就通过。
区分候选发现与完备证明，必要条件与充分条件，小规模试验与一般证明，数值近似与精确结论。
对支撑答案最关键的一个等式、反例排除、边界或双向论证独立做具体核对；在 reason 中写出你的核对。
计算工具输出可以作为有限计算证据，但必须检查计算模型是否符合原题。
分类/全体解需要完备性；极值需要上/下界及可达构造；计数需要无遗漏无重复；选择题须核对选项。
推理有明确修正时采用修正后的路线。只依照记录，不自行补齐证明，也不要求超出原题的理论。
纯数值计算题的可靠数值工具与题面精度相符即可。不把很长、反复自证或审计自称通过视为正确的证据。
只输出 JSON：
{"verdict":"sound|incomplete|invalid|uncertain", "decisive_check":"你独立重算/核对的内容",
 "issue":"NONE 或一个最小决定性缺口/明确数学错误", "reason":"具体依据"}。
sound 要求既有完整依据又通过决定性核对。明确错误是 invalid；记录不足是 incomplete；无法判断是 uncertain。
"""


async def run(args):
    # Gold answers are discarded before the reviewer is even constructed.
    problems = {str(r["idx"]): r["problem"] for r in
                [json.loads(l) for l in args.input.read_text(encoding="utf-8-sig").splitlines() if l.strip()]}
    config = load_agent_config()
    configure_request_controller(max_concurrency=args.concurrency)
    client = InternChatClient(api_key=config.intern_api_key, base_url=config.intern_base_url,
                              model=config.intern_model, timeout=150, max_retries=1)
    gate = asyncio.Semaphore(args.concurrency)
    jobs = []
    for arm in args.arms:
        for path in (args.root / arm).glob("*.json"):
            if not path.stem.isdigit():
                continue
            jobs.append((arm, path))
    async def review(arm, path):
        target = args.root / arm / "proof_reviews" / path.name
        record = json.loads(path.read_text(encoding="utf-8"))
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if target.exists() and json.loads(target.read_text(encoding="utf-8")).get("result_sha256") == digest:
            return
        payload = {"problem": problems[str(record["idx"])],
                   "submitted": record.get("final_response"),
                   "conversation": record.get("reasoning_messages", []),
                   "tool_trace": record.get("tool_trace", [])}
        async with gate:
            def ask():
                response = normalize_model_response(client.chat(
                    messages=[{"role": "system", "content": PROMPT},
                              {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}],
                    thinking_mode=False, temperature=0, max_tokens=2400, request_label="blind_proof_review"))
                raw = str(response.content or "").strip()
                left, right = raw.find("{"), raw.rfind("}")
                result = json.loads(raw[left:right + 1])
                if result.get("verdict") not in {"sound", "incomplete", "invalid", "uncertain"}:
                    raise ValueError("Invalid process verdict")
                result["raw"] = raw
                return result
            try:
                assessed = await asyncio.to_thread(ask)
            except Exception as exc:
                assessed = {"verdict": "uncertain", "error": f"{type(exc).__name__}: {exc}"}
            assessed.update(idx=record["idx"], arm=arm, result_sha256=digest,
                            gold_answer_seen=False, reviewed_at=time.time(), model=config.intern_model)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(assessed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(f"[proof] {arm} idx={record['idx']} {assessed['verdict']}", flush=True)
    await asyncio.gather(*(review(*job) for job in jobs))
    summary = {}
    from collections import Counter
    for arm in args.arms:
        files = list((args.root / arm / "proof_reviews").glob("*.json"))
        verdicts = [json.loads(p.read_text(encoding="utf-8"))["verdict"] for p in files]
        summary[arm] = dict(Counter(verdicts))
    report = {"arms": summary,
              "limitation": "Blind model review is supplementary evidence; a sound verdict is not a formal proof certificate."}
    (args.root / "proof_comparison.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--arms", nargs="+", default=["baseline", "single_fast", "single_fast_long"])
    parser.add_argument("--concurrency", type=int, default=3)
    args = parser.parse_args()
    asyncio.run(run(args))
