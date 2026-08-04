import argparse
import asyncio
import json
import os
from pathlib import Path
from typing import Dict, List

from llm_client import InternChatClient
from user_agent import AgentConfig, ReasoningAgent


# The provider rate-limits shared API keys aggressively. Keep batch solving
# sequential by default; experiments may opt into concurrency explicitly.
LOCAL_MAX_CONCURRENCY = int(os.environ.get("LOCAL_MAX_CONCURRENCY", "1"))


##读取一个 jsonl 文件，把每一行转换成一个 Python 字典，最后返回一个列表。
def load_jsonl(path: Path) -> List[Dict]:
    items = []
    with path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file):
            if not line.strip():
                continue
            item = json.loads(line)
            item.setdefault("idx", line_number)
            items.append(item)
    return items


##根据题目的 idx，生成这道题对应的输出文件路径。
def result_path(output_dir: Path, item: Dict) -> Path:
    return output_dir / f"{item['idx']}.json"


##判断某道题是不是已经处理过了。
def is_processed(path: Path) -> bool:
    return path.exists() and path.stat().st_size > 0


##把一道题的运行结果安全地写入 JSON 文件
def write_json(path: Path, record: Dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8") as file:
        json.dump(record, file, ensure_ascii=False, indent=2)
        file.write("\n")
    tmp_path.replace(path)


##输出顺序固定为答案、题目 idx、实际工具调用和完整事件 Trace。
def build_output_record(item: Dict, agent_result: Dict) -> Dict:
    # Keep the complete event stream in the public trace so every model/tool
    # interaction remains available for debugging. Older solver results can
    # still fall back to their compact trace.
    trace = agent_result.get("event_log") or agent_result.get("trace", [])
    final_answer = str(agent_result.get("final_response") or "").strip() or "UNKNOWN"
    events = trace if isinstance(trace, list) else [trace]
    tools = []
    seen_tool_ids = set()
    for event in events:
        if not isinstance(event, dict) or event.get("event_type") != "tools_executed":
            continue
        content = event.get("content", {})
        if not isinstance(content, dict):
            continue
        requests = content.get("requests", [])
        results = content.get("results", [])
        result_by_id = {
            str(result.get("request_id") or ""): result
            for result in results
            if isinstance(result, dict)
        }
        for request in requests if isinstance(requests, list) else []:
            if not isinstance(request, dict):
                continue
            tool_id = str(request.get("request_id") or request.get("id") or "").strip()
            tool_name = str(request.get("tool_name") or "").strip()
            if not tool_id or tool_id in seen_tool_ids:
                continue
            result = result_by_id.get(tool_id, {})
            tools.append(
                {
                    "tool_id": tool_id,
                    "tool_name": tool_name or str(result.get("tool_name") or "").strip(),
                }
            )
            seen_tool_ids.add(tool_id)
    return {
        "final_answer": final_answer,
        "idx": item.get("idx"),
        "tools": tools,
        "trace": events,
    }


##让 main.py 可以从命令行接收参数。
def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Competition sample reasoning agent.")
    parser.add_argument("--input_file", required=True, help="Path to input JSONL.")
    parser.add_argument("--output_dir", required=True, help="Directory for per-problem JSON outputs.")
    parser.add_argument("--disable_rules", action="store_true", help="Disable deterministic rule/tool solvers.")
    parser.add_argument(
        "--disable_math_tools",
        action="store_true",
        help="Hide all deterministic mathematical tools; keep only helper, code, and control tools.",
    )
    parser.add_argument(
        "--enable_math_tools",
        action="store_true",
        help="Explicitly expose deterministic mathematical tools for comparison runs.",
    )
    parser.add_argument(
        "--disable_planning",
        action="store_true",
        help="Skip the staged planning node for an ablation run.",
    )
    parser.add_argument("--enable_verifier", action="store_true", help="Enable the experimental answer verifier.")
    parser.add_argument(
        "--helper_only",
        action="store_true",
        help="Expose only solve_local_goal; disable all deterministic math tools for ablation tests.",
    )
    parser.add_argument(
        "--code_helper_only",
        action="store_true",
        help="Expose only solve_code_agent, solve_local_goal, and host control tools.",
    )
    parser.add_argument("--policy_sample_times", type=int, default=3, help="Number of policy candidates for enhanced runs.")
    return parser.parse_args()


##让智能体解一道题，并把解题结果整理成标准输出格式。
def solve_item(agent: ReasoningAgent, item: Dict) -> Dict:
    result = agent.solve(
        problem=item["problem"],
        metadata={"idx": item["idx"]},
    )
    return build_output_record(item, result)


##异步处理一道题：检查是否已经跑过，没跑过就调用智能体解题，然后把结果写成 JSON 文件。
async def process_item(
    agent: ReasoningAgent,
    item: Dict,
    output_dir: Path,
    semaphore: asyncio.Semaphore,
) -> None:
    path = result_path(output_dir, item)
    if is_processed(path):
        print(f"Skip idx={item['idx']} because {path} already exists.")
        return

    async with semaphore:
        try:
            record = await asyncio.to_thread(solve_item, agent, item)
        except Exception as exc:  # noqa: BLE001 - keep one output file per input item.
            record = {
                "final_answer": "UNKNOWN",
                "idx": item.get("idx"),
                "tools": [],
                "trace": [
                    {
                        "step": "runner",
                        "event_type": "runner_failed",
                        "content": {
                            "idx": item.get("idx"),
                            "error_type": type(exc).__name__,
                            "message": str(exc),
                        },
                    }
                ],
            }
        await asyncio.to_thread(write_json, path, record)
        print(f"Finished idx={item['idx']}")


##读取题目文件，创建模型 client，创建智能体，然后并发处理所有题目，最后把结果保存到输出目录。
##这是一个异步函数。
async def run(args: argparse.Namespace) -> None:##只负责执行
    input_path = Path(args.input_file)
    output_dir = Path(args.output_dir)

    items = load_jsonl(input_path)

    client = InternChatClient()
    config = AgentConfig(
        policy_sample_times=max(1, args.policy_sample_times),
        enable_rules=not args.disable_rules,
        enable_math_tools=bool(args.enable_math_tools and not args.disable_math_tools),
        enable_planning=not args.disable_planning,
        enable_verifier=args.enable_verifier,
        helper_only=args.helper_only,
        code_helper_only=args.code_helper_only,
    )
    agent = ReasoningAgent(client=client, config=config)
    semaphore = asyncio.Semaphore(LOCAL_MAX_CONCURRENCY)

    print(f"Loaded {len(items)} items. Max concurrency: {LOCAL_MAX_CONCURRENCY}.")
    tasks = [process_item(agent, item, output_dir, semaphore) for item in items]
    await asyncio.gather(*tasks)
    print(f"Saved outputs to {output_dir}")


def main() -> None:
    asyncio.run(run(parse_args()))


if __name__ == "__main__":
    main()


# ##本地评测 runner，用来模拟官方平台调用我们的 ReasoningAgent.solve()，批量读取题目、调用智能体解题、把每道题的结果保存成 JSON 文件。
# 也就是说，main.py 本身不是智能体的核心算法，它更像是一个“执行器

# 1. 从命令行读取参数
# 2. 读取输入 JSONL 题目文件
# 3. 创建 InternChatClient
# 4. 创建 ReasoningAgent
# 5. 对每道题调用 agent.solve(problem, metadata)
# 6. 检查 final_response 是否合格
# 7. 把每道题结果保存到 output_dir/{idx}.json
# 8. 如果某题报错，就保存 error 记录，不让整个程序崩掉
# 9. 支持并发处理多道题
# 10. 已经处理过的题会跳过
