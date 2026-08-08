from __future__ import annotations

"""Exact, budget-aware exploration of finite local-operation state spaces."""

from collections import deque
from dataclasses import dataclass, fields, is_dataclass
from enum import Enum
from typing import (
    Any,
    Callable,
    Deque,
    Dict,
    Generic,
    Hashable,
    Iterable,
    List,
    Mapping,
    Optional,
    Sequence,
    Set,
    Tuple,
    TypeVar,
)

from .spec import DiscoveryProfile, ObjectiveSense, TraversalStrategy


StateT = TypeVar("StateT")
ActionT = TypeVar("ActionT")
ScoreT = TypeVar("ScoreT")


class SearchTerminationReason(str, Enum):
    """Why a finite-state search stopped."""

    EXHAUSTED = "exhausted"
    GOAL_FOUND = "goal_found"
    STATE_BUDGET = "state_budget"
    TRANSITION_BUDGET = "transition_budget"
    DEPTH_BUDGET = "depth_budget"


@dataclass(frozen=True)
class Transition(Generic[StateT, ActionT]):
    """One legal transition emitted by a caller-provided expansion function."""

    next_state: StateT
    action: ActionT


@dataclass(frozen=True)
class SearchWitness(Generic[StateT, ActionT]):
    """A replayable path from the initial state to a discovered state."""

    states: Tuple[StateT, ...]
    actions: Tuple[ActionT, ...]

    def __post_init__(self) -> None:
        if len(self.states) != len(self.actions) + 1:
            raise ValueError("a witness must have exactly one more state than action")


@dataclass(frozen=True)
class ExactSearchResult(Generic[StateT, ActionT, ScoreT]):
    """Auditable result of :func:`exact_finite_state_search`.

    ``complete`` is true only when every reachable canonical state was expanded.
    Finding a goal early proves reachability via ``goal_witness`` but does not
    claim exhaustive optimality.  Likewise, a budget-limited ``best_score`` is
    merely the best value discovered so far.
    """

    complete: bool
    termination_reason: SearchTerminationReason
    states_discovered: int
    states_expanded: int
    transitions_considered: int
    max_depth_reached: int
    frontier_remaining: int
    best_state: Optional[StateT]
    best_score: Optional[ScoreT]
    best_witness: Optional[SearchWitness[StateT, ActionT]]
    goal_found: bool
    goal_state: Optional[StateT]
    goal_witness: Optional[SearchWitness[StateT, ActionT]]


def _freeze(value: Any) -> Hashable:
    """Convert common containers to a stable hashable canonical key."""

    try:
        hash(value)
    except TypeError:
        pass
    else:
        return value

    if isinstance(value, Mapping):
        frozen_items = [(_freeze(key), _freeze(item)) for key, item in value.items()]
        return tuple(sorted(frozen_items, key=lambda pair: repr(pair[0])))
    if isinstance(value, (list, tuple)):
        return tuple(_freeze(item) for item in value)
    if isinstance(value, (set, frozenset)):
        return frozenset(_freeze(item) for item in value)
    if is_dataclass(value) and not isinstance(value, type):
        return (
            value.__class__.__qualname__,
            tuple((item.name, _freeze(getattr(value, item.name))) for item in fields(value)),
        )
    raise TypeError(
        "state canonicalization must produce a hashable value or a supported container; "
        "got {!r}".format(type(value).__name__)
    )


def _assert_exact(value: Any, *, label: str, seen: Optional[Set[int]] = None) -> None:
    """Reject common inexact numeric values without constraining state shape."""

    if isinstance(value, (float, complex)):
        raise TypeError("{} contains an inexact {} value".format(label, type(value).__name__))
    if value.__class__.__module__.startswith("sympy") and value.__class__.__name__ == "Float":
        raise TypeError("{} contains an inexact SymPy Float value".format(label))

    if seen is None:
        seen = set()
    identity = id(value)
    if identity in seen:
        return
    seen.add(identity)

    if isinstance(value, Mapping):
        for key, item in value.items():
            _assert_exact(key, label=label, seen=seen)
            _assert_exact(item, label=label, seen=seen)
    elif isinstance(value, (list, tuple, set, frozenset)):
        for item in value:
            _assert_exact(item, label=label, seen=seen)
    elif is_dataclass(value) and not isinstance(value, type):
        for item in fields(value):
            _assert_exact(getattr(value, item.name), label=label, seen=seen)


def _build_witness(
    target_key: Hashable,
    parent: Mapping[Hashable, Tuple[Optional[Hashable], Optional[ActionT]]],
    states: Mapping[Hashable, StateT],
) -> SearchWitness[StateT, ActionT]:
    reverse_states: List[StateT] = []
    reverse_actions: List[ActionT] = []
    current: Optional[Hashable] = target_key
    while current is not None:
        reverse_states.append(states[current])
        parent_key, action = parent[current]
        if parent_key is not None:
            reverse_actions.append(action)  # type: ignore[arg-type]
        current = parent_key
    reverse_states.reverse()
    reverse_actions.reverse()
    return SearchWitness(tuple(reverse_states), tuple(reverse_actions))


def exact_finite_state_search(
    initial_state: StateT,
    expand: Callable[[StateT], Iterable[Transition[StateT, ActionT]]],
    *,
    profile: Optional[DiscoveryProfile] = None,
    canonicalize: Optional[Callable[[StateT], Any]] = None,
    objective: Optional[Callable[[StateT], ScoreT]] = None,
    is_goal: Optional[Callable[[StateT], bool]] = None,
) -> ExactSearchResult[StateT, ActionT, ScoreT]:
    """Explore a finite transition system using exact, caller-owned semantics.

    Args:
        initial_state: Starting state. ``Fraction`` and SymPy exact numbers are
            preserved without conversion.
        expand: Pure callable returning legal :class:`Transition` objects.
        profile: Resource limits, traversal order, objective sense, and exactness
            policy.
        canonicalize: Optional symmetry reduction.  States with equal canonical
            keys are treated as equivalent.  The transition relation and
            objective must therefore be invariant under this equivalence.
        objective: Optional exact score for every state.
        is_goal: Optional reachability predicate.

    Returns:
        An :class:`ExactSearchResult` containing completeness metadata and
        replayable witnesses for both the best discovered score and first goal.

    Raises:
        TypeError: If an expansion does not emit ``Transition`` objects or if
            exact mode encounters a floating-point state/score.
    """

    active_profile = profile or DiscoveryProfile()
    if active_profile.require_exact:
        _assert_exact(initial_state, label="initial_state")

    def state_key(state: StateT) -> Hashable:
        canonical = canonicalize(state) if canonicalize is not None else state
        if active_profile.require_exact:
            _assert_exact(canonical, label="canonical_state")
        return _freeze(canonical)

    initial_key = state_key(initial_state)
    frontier: Deque[Hashable] = deque([initial_key])
    states: Dict[Hashable, StateT] = {initial_key: initial_state}
    depths: Dict[Hashable, int] = {initial_key: 0}
    parent: Dict[Hashable, Tuple[Optional[Hashable], Optional[ActionT]]] = {
        initial_key: (None, None)
    }

    best_key: Optional[Hashable] = None
    best_score: Optional[ScoreT] = None
    if objective is not None:
        best_score = objective(initial_state)
        if active_profile.require_exact:
            _assert_exact(best_score, label="objective score")
        best_key = initial_key

    goal_key: Optional[Hashable] = initial_key if is_goal and is_goal(initial_state) else None
    if goal_key is not None and active_profile.stop_on_goal:
        witness = _build_witness(goal_key, parent, states)
        return ExactSearchResult(
            complete=False,
            termination_reason=SearchTerminationReason.GOAL_FOUND,
            states_discovered=1,
            states_expanded=0,
            transitions_considered=0,
            max_depth_reached=0,
            frontier_remaining=1,
            best_state=states[best_key] if best_key is not None else None,
            best_score=best_score,
            best_witness=_build_witness(best_key, parent, states) if best_key is not None else None,
            goal_found=True,
            goal_state=initial_state,
            goal_witness=witness,
        )

    states_expanded = 0
    transitions_considered = 0
    max_depth_reached = 0
    termination_reason = SearchTerminationReason.EXHAUSTED
    depth_was_truncated = False
    stop = False

    while frontier and not stop:
        if active_profile.traversal == TraversalStrategy.BREADTH_FIRST:
            current_key = frontier.popleft()
        else:
            current_key = frontier.pop()
        current_state = states[current_key]
        current_depth = depths[current_key]
        max_depth_reached = max(max_depth_reached, current_depth)

        if active_profile.max_depth is not None and current_depth >= active_profile.max_depth:
            # Conservatively report incompleteness: without expanding the state
            # we cannot know whether it is terminal.
            depth_was_truncated = True
            continue

        states_expanded += 1
        for transition in expand(current_state):
            if transitions_considered >= active_profile.max_transitions:
                termination_reason = SearchTerminationReason.TRANSITION_BUDGET
                stop = True
                break
            if not isinstance(transition, Transition):
                raise TypeError("expand must yield Transition objects")
            transitions_considered += 1
            next_state = transition.next_state
            if active_profile.require_exact:
                _assert_exact(next_state, label="expanded state")
            next_key = state_key(next_state)
            if next_key in states:
                continue
            if len(states) >= active_profile.max_states:
                termination_reason = SearchTerminationReason.STATE_BUDGET
                stop = True
                break

            next_depth = current_depth + 1
            states[next_key] = next_state
            depths[next_key] = next_depth
            parent[next_key] = (current_key, transition.action)
            frontier.append(next_key)
            max_depth_reached = max(max_depth_reached, next_depth)

            if objective is not None:
                candidate_score = objective(next_state)
                if active_profile.require_exact:
                    _assert_exact(candidate_score, label="objective score")
                assert best_score is not None
                improves = (
                    candidate_score > best_score
                    if active_profile.objective_sense == ObjectiveSense.MAXIMIZE
                    else candidate_score < best_score
                )
                if improves:
                    best_score = candidate_score
                    best_key = next_key

            if is_goal is not None and is_goal(next_state):
                if goal_key is None:
                    goal_key = next_key
                if active_profile.stop_on_goal:
                    termination_reason = SearchTerminationReason.GOAL_FOUND
                    stop = True
                    break

    if termination_reason == SearchTerminationReason.EXHAUSTED and depth_was_truncated:
        termination_reason = SearchTerminationReason.DEPTH_BUDGET

    complete = termination_reason == SearchTerminationReason.EXHAUSTED and not frontier
    best_witness = _build_witness(best_key, parent, states) if best_key is not None else None
    goal_witness = _build_witness(goal_key, parent, states) if goal_key is not None else None
    return ExactSearchResult(
        complete=complete,
        termination_reason=termination_reason,
        states_discovered=len(states),
        states_expanded=states_expanded,
        transitions_considered=transitions_considered,
        max_depth_reached=max_depth_reached,
        frontier_remaining=len(frontier),
        best_state=states[best_key] if best_key is not None else None,
        best_score=best_score,
        best_witness=best_witness,
        goal_found=goal_key is not None,
        goal_state=states[goal_key] if goal_key is not None else None,
        goal_witness=goal_witness,
    )


__all__ = [
    "ExactSearchResult",
    "SearchTerminationReason",
    "SearchWitness",
    "Transition",
    "exact_finite_state_search",
]
