from __future__ import annotations

from types import SimpleNamespace
import time

from math_agent.agent_algorithms.config import AgentConfig
from math_agent.agent_algorithms.state import initial_solve_state
from math_agent.agent_algorithms.agents.thinking.macro_control import (
    merge_macro_state,
    parse_macro_state,
    render_macro_state,
)
from math_agent.agent_algorithms.agents.thinking.thinking_workflow import (
    after_material_coverage,
    macro_control_node,
)


MACRO_RESPONSE = """
<macro_state>
<representation>用有限状态转移统一处理全部列</representation>
<locked_facts><item>水平移动为 x+1 mod n｜全部路径｜题面</item></locked_facts>
<open_claims><item>状态是否记录了全部连通性仍待证明</item></open_claims>
<bottleneck>证明状态转移穷尽并完成精确计数</bottleneck>
<abandoned_routes><item>逐个边数分类｜不能压缩整个 family｜统一状态失败时</item></abandoned_routes>
<candidate_routes><item>状态 DP｜高｜中｜可能漏状态</item><item>逐案分类｜低｜高｜复杂度增长</item></candidate_routes>
<chosen_next_step>定义最小状态并检查双向对应</chosen_next_step>
<done_when>转移穷尽且小规模交叉验证一致</done_when>
<progress>material</progress>
<complexity>decreasing</complexity>
<premise_audit>周期向前移动仍可绕行返回，不能强化为永不返回</premise_audit>
<candidate_answer>NONE</candidate_answer>
<sufficiency>not_ready</sufficiency>
</macro_state>
""".strip()


class _Client:
    def __init__(self, content: str = MACRO_RESPONSE) -> None:
        self.content = content
        self.requests: list[dict] = []

    def chat(self, **kwargs):
        self.requests.append(kwargs)
        return {
            "choices": [
                {"message": {"content": self.content}, "finish_reason": "stop"}
            ]
        }


def test_macro_parser_keeps_epistemic_and_search_fields() -> None:
    parsed = parse_macro_state(MACRO_RESPONSE)

    assert parsed is not None
    assert parsed["representation"].startswith("用有限状态")
    assert parsed["locked_facts"] == ["水平移动为 x+1 mod n｜全部路径｜题面"]
    assert len(parsed["candidate_routes"]) == 2
    assert parsed["progress"] == "material"
    assert parsed["sufficiency"] == "not_ready"
    assert "不能强化" in parsed["premise_audit"]


def test_macro_parser_accepts_missing_outer_wrapper() -> None:
    inner = MACRO_RESPONSE.removeprefix("<macro_state>").removesuffix("</macro_state>")
    parsed = parse_macro_state(inner)

    assert parsed is not None
    assert parsed["bottleneck"] == "证明状态转移穷尽并完成精确计数"


def test_macro_merge_can_clear_a_stale_candidate_answer() -> None:
    old = {"candidate_answer": "42", "representation": "旧表示"}
    current = parse_macro_state(MACRO_RESPONSE)

    merged = merge_macro_state(old, current)

    assert merged["candidate_answer"] == "NONE"
    assert merged["representation"].startswith("用有限状态")


def test_macro_merge_can_retract_disproved_locked_facts() -> None:
    old = {"locked_facts": ["已经被反例推翻的断言"], "open_claims": ["旧缺口"]}
    current = parse_macro_state(
        MACRO_RESPONSE.replace(
            "<locked_facts><item>水平移动为 x+1 mod n｜全部路径｜题面</item></locked_facts>",
            "<locked_facts><item>NONE</item></locked_facts>",
        ).replace(
            "<open_claims><item>状态是否记录了全部连通性仍待证明</item></open_claims>",
            "<open_claims><item>NONE</item></open_claims>",
        )
    )

    merged = merge_macro_state(old, current)

    assert merged["locked_facts"] == []
    assert merged["open_claims"] == []


def test_macro_merge_preserves_lists_if_field_missing() -> None:
    old = {"locked_facts": ["已验证事实"]}
    assert merge_macro_state(old, {})["locked_facts"] == ["已验证事实"]


def test_rendered_macro_state_is_compact_xml() -> None:
    rendered = render_macro_state(parse_macro_state(MACRO_RESPONSE))

    assert rendered.startswith("<macro_state>")
    assert "<bottleneck>" in rendered
    assert rendered.count("<item>") <= 12


def test_macro_node_updates_control_state_without_mutating_conversation() -> None:
    client = _Client()
    config = AgentConfig()
    state = initial_solve_state({})
    messages = [
        {"role": "system", "content": "S"},
        {"role": "user", "content": "P"},
        {"role": "assistant", "content": "已建立原题的有限状态表示。"},
    ]
    now = time.monotonic()
    state.update(
        {
            "problem": "P",
            "problem_modeling": "有限状态计数问题",
            "reasoning_messages": messages,
            "used_reasoning_rounds": 1,
            "reasoning_started_at": now,
            "reasoning_deadline_at": now + 300,
        }
    )

    result = macro_control_node(
        SimpleNamespace(client=client, config=config),
        {"problem": "P", "solve_state": state},
    )
    updated = result["solve_state"]

    assert updated["reasoning_messages"] == messages
    assert updated["macro_checkpoint_count"] == 1
    assert updated["first_representation_round"] == 1
    assert updated["macro_state"]["progress"] == "material"
    assert result["trace"][-1]["event_type"] == "macro_control_updated"


def test_macro_node_enforces_counterexample_gate_before_long_proof() -> None:
    response = MACRO_RESPONSE.replace(
        "<chosen_next_step>定义最小状态并检查双向对应</chosen_next_step>",
        "<proof_gate>check_counterexample</proof_gate>"
        "<falsification_test>检查三列有向环上的合法回访路径</falsification_test>"
        "<compression>候选：完整路径转为列状态，尚未验证</compression>"
        "<chosen_next_step>直接证明所有列不可回访</chosen_next_step>",
    )
    now = time.monotonic()
    state = initial_solve_state({})
    state.update({
        "problem": "检查列路径",
        "reasoning_messages": [{"role": "assistant", "content": "猜想：所有列不可回访"}],
        "used_reasoning_rounds": 2,
        "reasoning_started_at": now,
        "reasoning_deadline_at": now + 300,
    })

    updated = macro_control_node(
        SimpleNamespace(client=_Client(response), config=AgentConfig()),
        {"problem": state["problem"], "solve_state": state},
    )["solve_state"]

    assert updated["macro_state"]["proof_gate"] == "check_counterexample"
    assert "检查三列有向环上的合法回访路径" in updated["macro_state"]["chosen_next_step"]
    assert "直接证明" not in updated["macro_state"]["chosen_next_step"]


def test_macro_node_cannot_promote_an_unsubmitted_answer_to_ready() -> None:
    ready_response = MACRO_RESPONSE.replace(
        "<candidate_answer>NONE</candidate_answer>",
        "<candidate_answer>42</candidate_answer>",
    ).replace("<sufficiency>not_ready</sufficiency>", "<sufficiency>ready</sufficiency>")
    client = _Client(ready_response)
    config = AgentConfig()
    now = time.monotonic()
    state = initial_solve_state({})
    state.update(
        {
            "problem": "P",
            "problem_modeling": "答案仍待证明。",
            "reasoning_messages": [
                {"role": "system", "content": "S"},
                {"role": "user", "content": "P"},
                {"role": "assistant", "content": "42 只是一个尚未证明的猜测。"},
            ],
            "used_reasoning_rounds": 1,
            "reasoning_started_at": now,
            "reasoning_deadline_at": now + 300,
        }
    )

    result = macro_control_node(
        SimpleNamespace(client=client, config=config),
        {"problem": "P", "solve_state": state},
    )

    assert result["solve_state"]["macro_state"]["sufficiency"] == "not_ready"
    assert result["solve_state"]["macro_state"]["candidate_answer"] == "NONE"


def test_unavailable_coverage_does_not_fail_open() -> None:
    state = initial_solve_state({})
    now = time.monotonic()
    state.update(
        {
            "coverage_status": "unavailable",
            "reasoning_started_at": now,
            "reasoning_deadline_at": now + 300,
        }
    )

    assert after_material_coverage(None, {"solve_state": state}) == "macro_control"
