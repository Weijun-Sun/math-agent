# Runtime Test Report

The focused runtime and workflow regression suite passes after the commit
boundary changes. The tests below map the required invariants to executable
coverage.

| Invariant | Test | Result |
| --- | --- | --- |
| Canonical state identity is preserved | `test_reducer_preserves_identity_and_appends_history` | PASS |
| Runtime errors cannot mutate math channels | `test_runtime_error_cannot_mutate_math_channels` | PASS |
| Pending writes replay without rerunning the node | `test_pending_write_is_replayable` | PASS |
| New node boundary clears superseded pending state | `test_new_node_boundary_supersedes_old_pending_write` | PASS |
| Older checkpoint cannot replace newer graph state | `test_stale_graph_checkpoint_cannot_replace_newer_state` | PASS |
| Node commit increments local graph version | `test_node_commit_is_reduced_versioned_and_checkpointed` | PASS |
| Stale node output is rejected | `test_stale_node_result_cannot_overwrite_committed_state` | PASS |
| Superseded/rejected evidence is excluded from context | `test_context_excludes_superseded_and_rejected_evidence` | PASS |
| Role views are bounded and distinct | `test_context_views_are_role_specific_and_bounded` | PASS |
| Completed staged workflow survives commit wrapping | `test_current_graph_advances_on_working_facts_without_forcing_review` | PASS |
| Final formatting remains final-only | `test_terminal_candidate_is_reformatted_only_at_final_submission` | PASS |
| Formatter failure preserves candidate | `test_formatter_protocol_failure_preserves_original_terminal_candidate` | PASS |
| Solve Graph keeps one active frontier and preserves prefix | `tests/test_solve_graph_stability.py` | PASS |

The focused suite currently reports `25 passed`. The full suite currently
reports `340 passed`. Performance and official
accuracy metrics are not inferred from unit tests.
