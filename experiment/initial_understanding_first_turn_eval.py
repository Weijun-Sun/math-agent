"""Archived initial-understanding experiment; use frozen historical source."""
from __future__ import annotations

ARCHIVED_EXPERIMENT_NOTICE = 'This historical initial-understanding experiment is archived. The active solver now starts with full Reasoner inference, so running the old arms against it would not reproduce the original ablation. Original script text: experiment/historical_initial_understanding/initial_understanding_first_turn_eval.py.txt. Historical paired experiments must use optimization_runs/20261013/paired/baseline/source_snapshot. For new ablations use experiment/competition_ablation.py with direct_reasoning arms. No model requests were made.'


def main() -> None:
    raise SystemExit(ARCHIVED_EXPERIMENT_NOTICE)


if __name__ == "__main__":
    main()
