from __future__ import annotations

from types import SimpleNamespace

from math_agent.agent_algorithms.openai_math.verification_panel import (
    parse_marked_review,
    run_verification_panel,
)
from math_agent.agent_algorithms.openai_math.prompts import (
    ADVERSARIAL_CHECKER_PROMPT,
    POSITIVE_REVIEWER_PROMPT,
    VERIFICATION_ARBITRATOR_PROMPT,
)
from math_agent.schemas.model_response_adapter import ModelResponse


def _response(status: str, issue: str = "") -> ModelResponse:
    return ModelResponse(
        content=(
            "[[REVIEW_STATUS_BEGIN]]\n"
            f"{status}\n"
            "[[REVIEW_STATUS_END]]\n"
            "[[REVIEW_ISSUES_BEGIN]]\n"
            f"{issue}\n"
            "[[REVIEW_ISSUES_END]]\n"
            "[[REVIEW_HINT_BEGIN]]\n\n[[REVIEW_HINT_END]]"
        ),
        finish_reason="stop",
    )


class _ReviewAgent:
    def __init__(self, positive: str, adversarial: str, arbitration: str = "") -> None:
        self.config = SimpleNamespace(
            enable_adversarial_verifier=True,
            enable_verification_arbitrator=True,
            positive_reviewer_max_tokens=1024,
            adversarial_checker_max_tokens=1024,
            verification_arbitrator_max_tokens=1024,
        )
        self.positive_status = positive
        self.adversarial_status = adversarial
        self.arbitration_status = arbitration
        self.calls: list[tuple[str, dict]] = []

    def openai_positive_reviewer_agent(self, prompt: str, **kwargs):
        self.calls.append(("positive", kwargs))
        return _response(self.positive_status)

    def openai_adversarial_checker_agent(self, prompt: str, **kwargs):
        self.calls.append(("adversarial", kwargs))
        return _response(self.adversarial_status)

    def openai_verification_arbitrator_agent(self, prompt: str, **kwargs):
        self.calls.append(("arbitration", kwargs))
        return _response(self.arbitration_status)


def _context(budget: int = 3, arbitration_budget: int = 1) -> dict:
    return {
        "P_current_step": {"id": "step_1", "goal": "derive I"},
        "candidate": {"artifacts": [{"content": "I=7"}]},
        "K_verified_facts": [{"result": "premise"}],
        "B_budget": {"reasoning_rounds": budget},
        "max_verification_arbitrations": arbitration_budget,
        "used_verification_arbitrations": 0,
    }


def test_arbitrator_is_not_called_when_reviews_agree() -> None:
    agent = _ReviewAgent("passed", "no_flaw")

    report = run_verification_panel(agent, _context())

    assert report["status"] == "passed"
    assert report["arbitration_used"] is False
    assert [name for name, _ in agent.calls] == ["positive", "adversarial"]
    assert all(kwargs["thinking_mode"] is False for _, kwargs in agent.calls)


def test_reverse_review_conflict_uses_arbitrator() -> None:
    agent = _ReviewAgent("passed", "suspected_flaw", "attack_invalid")

    report = run_verification_panel(agent, _context())

    assert report["dispute"] is True
    assert report["arbitration_used"] is True
    assert report["status"] == "passed"
    assert [name for name, _ in agent.calls] == [
        "positive",
        "adversarial",
        "arbitration",
    ]


def test_attack_without_arbitration_budget_remains_uncertain() -> None:
    agent = _ReviewAgent("passed", "confirmed_flaw")

    report = run_verification_panel(agent, _context(arbitration_budget=0))

    assert report["dispute"] is True
    assert report["arbitration_used"] is False
    assert report["status"] == "uncertain"


def test_arbitration_budget_is_independent_from_reasoning_budget() -> None:
    agent = _ReviewAgent("passed", "suspected_flaw", "attack_invalid")

    report = run_verification_panel(agent, _context(budget=0, arbitration_budget=1))

    assert report["status"] == "passed"
    assert report["arbitration_attempted"] is True
    assert report["arbitration_succeeded"] is True


def test_failed_arbitration_is_visible_and_not_a_math_rejection() -> None:
    agent = _ReviewAgent("rejected", "no_flaw", "")

    report = run_verification_panel(agent, _context())

    assert report["status"] == "uncertain"
    assert report["protocol_ok"] is False
    assert report["arbitration_attempted"] is True
    assert report["arbitration_used"] is False
    assert report["failed_reviewer_roles"] == ["arbitration"]
    assert report["error_category"] == "protocol_error"


def test_incomplete_without_attack_remains_incomplete() -> None:
    agent = _ReviewAgent("incomplete", "no_flaw")

    report = run_verification_panel(agent, _context())

    assert report["status"] == "incomplete"
    assert report["valid"] is False
    assert report["arbitration_used"] is False


def test_confirmed_attack_is_rejected_after_arbitration() -> None:
    agent = _ReviewAgent("passed", "confirmed_flaw", "attack_valid")

    report = run_verification_panel(agent, _context())

    assert report["status"] == "rejected"
    assert report["valid"] is False
    assert report["arbitration_used"] is True


def test_resolved_suspected_attack_passes() -> None:
    agent = _ReviewAgent("passed", "suspected_flaw", "resolved")

    report = run_verification_panel(agent, _context())

    assert report["status"] == "passed"
    assert report["valid"] is True


def test_disabled_adversarial_checker_does_not_call_third_model() -> None:
    agent = _ReviewAgent("passed", "confirmed_flaw")
    agent.config.enable_adversarial_verifier = False

    report = run_verification_panel(agent, _context())

    assert report["status"] == "passed"
    assert report["adversarial"]["skipped"] is True
    assert report["arbitration_used"] is False
    assert [name for name, _ in agent.calls] == ["positive"]


def test_critical_uncertain_step_can_trigger_arbitration() -> None:
    agent = _ReviewAgent("passed", "no_flaw", "attack_invalid")
    context = _context()
    context.update(
        verification_uncertain=True,
        critical_step=True,
        affects_final_answer=True,
    )

    report = run_verification_panel(agent, context)

    assert report["dispute"] is True
    assert report["arbitration_used"] is True
    assert [name for name, _ in agent.calls] == [
        "positive",
        "adversarial",
        "arbitration",
    ]


def test_unterminated_status_marker_is_recovered_without_accepting_free_text() -> None:
    report = parse_marked_review(
        "[[REVIEW_STATUS_BEGIN]]\npassed\n"
        "[[REVIEW_ISSUES_BEGIN]]\n[[REVIEW_ISSUES_END]]",
        {"passed", "rejected", "incomplete", "uncertain"},
    )

    assert report["status"] == "passed"
    assert report["protocol_ok"] is True
    assert report["protocol_repaired"] is True


def test_review_prompts_define_non_overlapping_responsibilities() -> None:
    assert "forward proof obligation only" in POSITIVE_REVIEWER_PROMPT
    assert "Do not search for counterexamples as your primary task" in POSITIVE_REVIEWER_PROMPT
    assert "single responsibility is to try to falsify" in ADVERSARIAL_CHECKER_PROMPT
    assert "no_flaw means no concrete attack was found" in ADVERSARIAL_CHECKER_PROMPT
    assert "single responsibility is to adjudicate" in VERIFICATION_ARBITRATOR_PROMPT
    assert "Do not perform a fresh full solution" in VERIFICATION_ARBITRATOR_PROMPT
    assert "vote by counting reviewer opinions" in VERIFICATION_ARBITRATOR_PROMPT
