"""Canonical OpenAI-Math error catalog.

Every runtime error must map to one entry in ``ERROR_CATALOG``.  The catalog
owns recovery semantics; callers must not infer them from free-form messages.
"""

from __future__ import annotations

from .models import (
    ErrorCategory as C,
    ErrorDefinition,
    ErrorSeverity as S,
    RetryScope as R,
)


def _d(
    code: str,
    category: C,
    phase: str,
    summary: str,
    causes: tuple[str, ...],
    recovery: str,
    *,
    recoverable: bool = True,
    retry_scope: R = R.SAME_NODE,
    severity: S = S.ERROR,
    math_failure: bool = False,
    affects_math_state: bool = False,
    replan_allowed: bool = False,
    required_context: tuple[str, ...] = ("problem_id",),
) -> ErrorDefinition:
    return ErrorDefinition(
        code=code,
        category=category,
        phase=phase,
        summary=summary,
        likely_causes=causes,
        recoverable=recoverable,
        default_recovery=recovery,
        retry_scope=retry_scope,
        severity=severity,
        increments_math_failure=math_failure,
        affects_math_state=affects_math_state,
        replan_allowed=replan_allowed,
        required_context=required_context,
    )


_DEFINITIONS = [
    # Entrypoint and runtime assembly.
    _d("ENTRYPOINT_IMPORT_FAILED", C.STARTUP, "entry", "The competition entrypoint could not be imported.", ("A module is missing from requirements.", "An import path changed after refactoring.", "Import-time code raised an exception."), "abort_preflight_and_report_import_trace", recoverable=False, retry_scope=R.NONE, severity=S.CRITICAL, required_context=()),
    _d("AGENT_INITIALIZATION_FAILED", C.STARTUP, "entry", "ReasoningAgent construction failed before solving.", ("Configuration fields are incompatible.", "A required client capability is missing.", "A constructor performed unsafe runtime work."), "abort_preflight_and_report_constructor_trace", recoverable=False, retry_scope=R.NONE, severity=S.CRITICAL, required_context=()),
    _d("SOLVER_ASSEMBLY_FAILED", C.STARTUP, "entry", "The selected solver could not be assembled.", ("The registry target cannot be imported.", "The solver constructor signature changed.", "A tool or workflow dependency failed to initialize."), "preserve_entrypoint_and_disable_broken_solver", recoverable=False, retry_scope=R.NONE, severity=S.CRITICAL, required_context=()),
    _d("GRAPH_BUILD_FAILED", C.STARTUP, "bootstrap", "The LangGraph workflow could not be compiled.", ("A node or edge name is missing.", "A graph dependency is incompatible.", "State schema construction failed."), "abort_preflight_and_report_graph_error", recoverable=False, retry_scope=R.NONE, severity=S.CRITICAL, required_context=()),
    _d("CONFIGURATION_INVALID", C.STARTUP, "bootstrap", "Runtime configuration violates the supported contract.", ("A numeric budget is negative or has the wrong type.", "Mutually incompatible feature flags are enabled.", "A required model or tool setting is absent."), "load_safe_defaults_or_abort_preflight", retry_scope=R.SAME_NODE, required_context=()),
    _d("DEPENDENCY_MISSING", C.STARTUP, "bootstrap", "A required Python or system dependency is unavailable.", ("requirements.txt is incomplete.", "The official architecture has no compatible wheel.", "A package version was unintentionally downgraded."), "install_or_pin_dependency_before_evaluation", recoverable=False, retry_scope=R.NONE, severity=S.CRITICAL, required_context=()),
    _d("PLATFORM_CLIENT_INCOMPATIBLE", C.STARTUP, "entry", "The official client does not satisfy the expected call contract.", ("Unsupported keyword arguments were passed.", "The client exposes a different chat method.", "Response normalization expects unavailable fields."), "adapt_client_boundary_and_run_official_smoke_test", recoverable=False, retry_scope=R.NONE, severity=S.CRITICAL, required_context=()),

    # Model and MathMCP protocol.
    _d("PROTOCOL_PARSE_ERROR", C.PROTOCOL, "reason", "Model output could not be parsed into the required protocol.", ("The response was truncated.", "Required markers or JSON fields are absent.", "The model returned prose instead of a native action."), "repair_protocol_once_then_force_safe_dispatch", retry_scope=R.SAME_REQUEST, required_context=("problem_id", "request_id")),
    _d("UNSUPPORTED_PROTOCOL_VERSION", C.PROTOCOL, "reason", "The request uses an unsupported protocol version.", ("Producer and consumer versions differ.", "A stale serialized request was replayed."), "rebuild_request_with_current_protocol", retry_scope=R.SAME_REQUEST),
    _d("INVALID_MESSAGE_TYPE", C.PROTOCOL, "reason", "A protocol message has the wrong message type.", ("A response object was passed where an action request was expected.", "The model emitted an unknown message label."), "rebuild_message_with_expected_type", retry_scope=R.SAME_REQUEST),
    _d("INVALID_ACTION", C.PROTOCOL, "reason", "The controller action is absent or unknown.", ("No explicit Tool Call was returned.", "An action name was misspelled.", "A stale action was reused in a new state."), "repair_action_once_then_choose_deterministic_default", retry_scope=R.SAME_REQUEST),
    _d("ACTION_NOT_ALLOWED", C.PROTOCOL, "reason", "The action is valid in general but forbidden in the current state.", ("The action does not belong to allowed_actions.", "The Step already completed.", "The action would violate a budget or lifecycle invariant."), "select_an_allowed_action_without_math_failure", retry_scope=R.SAME_NODE),
    _d("INVALID_ARGUMENTS", C.PROTOCOL, "execute", "Action or tool arguments do not satisfy the schema.", ("A required argument is missing.", "A value has the wrong type or domain.", "The model copied parameters from a previous request."), "repair_arguments_once_without_replanning", retry_scope=R.SAME_REQUEST),
    _d("SCHEMA_VALIDATION_FAILED", C.PROTOCOL, "protocol", "A structured payload failed deterministic schema validation.", ("Required fields are missing.", "An enum value is unsupported.", "Nested data has an invalid shape."), "return_field_level_errors_and_repair_payload", retry_scope=R.SAME_REQUEST),
    _d("EMPTY_MODEL_RESPONSE", C.PROTOCOL, "request", "The provider returned no usable model content.", ("The response body is empty.", "Content and Tool Calls are both absent.", "A gateway returned an incomplete success response."), "retry_same_request_once_then_mark_provider_unavailable", retry_scope=R.SAME_REQUEST),
    _d("RESPONSE_TRUNCATED", C.PROTOCOL, "request", "The response ended because the output limit was reached.", ("max_tokens is too small for the requested role.", "The prompt asked the controller for long mathematical reasoning.", "The model repeated context or plans."), "recover_complete_prefix_or_retry_with_short_contract", retry_scope=R.SAME_REQUEST),
    _d("REVIEW_PROTOCOL_ERROR", C.PROTOCOL, "verify", "A reviewer response does not satisfy the review protocol.", ("REVIEW_STATUS is absent or invalid.", "The report was truncated.", "Free-form prose replaced the marker contract."), "keep_artifact_pending_and_retry_only_failed_reviewer", retry_scope=R.SAME_REVIEWER, required_context=("problem_id", "artifact_id", "reviewer_role")),
    _d("PLANNER_PROTOCOL_ERROR", C.PROTOCOL, "plan", "Planner output cannot be parsed as a Step plan.", ("The plan schema is incomplete.", "Step IDs or dependency lists are malformed.", "The output was truncated."), "repair_only_plan_protocol_fields", retry_scope=R.SAME_REQUEST),
    _d("FORMATTER_PROTOCOL_ERROR", C.PROTOCOL, "format", "Formatter output cannot be parsed without losing the source answer.", ("Answer markers are absent.", "Part IDs are malformed.", "The formatter returned an empty answer."), "discard_formatter_output_and_keep_source_artifact", retry_scope=R.SAME_REQUEST),

    # Provider and transport.
    _d("RATE_LIMITED", C.RATE_LIMIT, "request", "The provider rejected a request because it was sent too frequently.", ("Global concurrency is too high.", "Independent roles do not share a semaphore.", "Retries ignored the provider cooldown window."), "global_cooldown_exponential_backoff_and_resume_same_request", retry_scope=R.SAME_REQUEST, required_context=("problem_id", "request_id")),
    _d("PROVIDER_OVERLOADED", C.TRANSPORT, "request", "The provider is temporarily overloaded.", ("The service returned a busy code such as -20014.", "The current model pool has insufficient capacity."), "backoff_and_retry_same_request", retry_scope=R.SAME_REQUEST, required_context=("problem_id", "request_id")),
    _d("REQUEST_TIMEOUT", C.TIMEOUT, "request", "A model request exceeded its transport timeout.", ("The requested output is too long.", "The provider stalled.", "Prompt size and reasoning mode caused excessive latency."), "checkpoint_and_retry_same_request_with_budget", retry_scope=R.SAME_REQUEST, required_context=("problem_id", "request_id")),
    _d("ITEM_TIMEOUT", C.TIMEOUT, "runner", "The complete problem exceeded the official item deadline.", ("The solve graph made too many requests.", "A no-progress loop was not stopped.", "Several long provider timeouts consumed the item budget."), "finalize_best_verified_progress_and_stop", recoverable=False, retry_scope=R.NONE, severity=S.CRITICAL),
    _d("TRANSPORT_ERROR", C.TRANSPORT, "request", "The model request failed at the network or SDK layer.", ("Connection reset or DNS failure.", "The SDK could not decode the HTTP response.", "The remote service closed the stream."), "retry_same_request_without_changing_math_plan", retry_scope=R.SAME_REQUEST, required_context=("problem_id", "request_id")),
    _d("HTTP_ERROR", C.TRANSPORT, "request", "The provider returned an unclassified HTTP failure.", ("Authentication or gateway failure.", "Server-side 5xx response.", "Unexpected endpoint response."), "classify_status_then_retry_or_abort_request", retry_scope=R.SAME_REQUEST, required_context=("problem_id", "request_id")),
    _d("CIRCUIT_OPEN", C.TRANSPORT, "request", "The global request circuit breaker is open.", ("Repeated rate limits crossed the breaker threshold.", "The provider remained unavailable after backoff."), "pause_llm_calls_and_allow_only_local_recovery", retry_scope=R.SAME_REQUEST),

    # Tools and evidence transport.
    _d("RESOURCE_NOT_FOUND", C.TOOL, "execute", "A requested local resource does not exist.", ("The resource ID is stale.", "A Skill or reference file was not packaged."), "reroute_to_available_resource_or_tool", retry_scope=R.SAME_STEP),
    _d("TOOL_NOT_FOUND", C.TOOL, "execute", "The requested tool is not registered.", ("The Planner named a nonexistent tool.", "The tool package failed to load.", "The name differs from the registry key."), "reroute_to_an_available_capability", retry_scope=R.SAME_STEP),
    _d("TOOL_NOT_ACTIVE", C.TOOL, "execute", "The requested tool exists but is not active for the route.", ("Route selection omitted the capability.", "The Step reused a tool from older context."), "activate_tool_if_allowed_or_reroute", retry_scope=R.SAME_STEP),
    _d("TOOL_EXECUTION_FAILED", C.TOOL, "execute", "A deterministic or model-assisted tool raised an error.", ("The underlying program failed.", "Arguments passed validation but violate a deeper domain rule.", "The helper process crashed."), "record_tool_failure_and_try_one_distinct_method", retry_scope=R.SAME_ATTEMPT),
    _d("TOOL_EXECUTION_TIMEOUT", C.TIMEOUT, "execute", "A tool exceeded its execution timeout.", ("Code did not terminate.", "Symbolic computation is too expensive.", "A model-assisted tool exceeded its private timeout."), "terminate_tool_process_and_return_to_same_step", retry_scope=R.SAME_ATTEMPT),
    _d("TOOL_RESULT_MISSING", C.TOOL, "execute", "A successful tool request produced no bound result.", ("The dispatcher returned results=[].", "request_id binding was lost.", "A node dropped the tool result during state merge."), "restore_result_by_request_id_or_repeat_tool_once", retry_scope=R.SAME_ATTEMPT, severity=S.CRITICAL, required_context=("problem_id", "step_id", "request_id")),
    _d("TOOL_EVIDENCE_INVALID", C.TOOL, "commit", "Tool output cannot serve as evidence for the submitted claim.", ("The output belongs to another request.", "The evidence is incomplete or internally inconsistent.", "The claim overstates what the tool computed."), "reject_evidence_binding_and_keep_claim_candidate", retry_scope=R.SAME_ATTEMPT),
    _d("EVIDENCE_NOT_COMMITTED", C.TOOL, "commit", "Available evidence was not attached to the Artifact or Fact.", ("Provenance depended on natural-language tool IDs.", "The Controller omitted evidence_ids.", "Commit logic dropped recent tool results."), "bind_controller_owned_provenance_and_recommit", retry_scope=R.SAME_STEP),
    _d("MISSING_REQUIRED_EVIDENCE", C.TOOL, "verify", "The Step contract requires evidence that is not present.", ("A deterministic check was skipped.", "The Solver submitted only a bare conclusion.", "Evidence was generated but not attached."), "return_to_same_step_for_required_evidence", retry_scope=R.SAME_STEP),
    _d("TOOL_DUPLICATE_FAILED_REQUEST", C.TOOL, "execute", "An equivalent previously failed tool request was repeated.", ("Failure fingerprints were ignored.", "Private tool context was not reset."), "block_duplicate_and_choose_distinct_arguments_or_method", retry_scope=R.SAME_STEP),
    _d("CODE_AGENT_NO_SUBMISSION", C.TOOL, "execute", "The Code Agent finished without submitting an executable result.", ("run_python_code and submit_code_result protocols diverged.", "The output was truncated before submission."), "request_one_short_submission_or_return_tool_failure", retry_scope=R.SAME_ATTEMPT),
    _d("INTERNAL_RESULT_MISMATCH", C.INTERNAL, "execute", "Narrative, structured result, and actual tool output disagree.", ("The model described one value but submitted another.", "A stale request result was reused.", "The Code Agent ignored actual stdout."), "reject_candidate_and_rebind_actual_output_to_request_id", retry_scope=R.SAME_ATTEMPT, severity=S.CRITICAL),

    # Planning and dependency graph.
    _d("PLAN_PARSE_FAILED", C.PLAN, "plan", "No executable Step plan could be parsed.", ("Planner output was empty or malformed.", "Protocol repair exhausted its limit."), "preserve_last_accepted_plan_and_repair_protocol", retry_scope=R.SAME_REQUEST),
    _d("PLAN_CONTRACT_INVALID", C.PLAN, "plan", "A Step plan violates deterministic planning rules.", ("A Step has no verifiable output.", "The plan copies the root problem into one oversized Step.", "The plan hard-codes an unverified conclusion."), "repair_only_invalid_steps_or_plan_suffix", retry_scope=R.PLAN_SUFFIX, replan_allowed=True),
    _d("PLAN_DEPENDENCY_CYCLE", C.DEPENDENCY, "plan", "The plan dependency graph contains a cycle.", ("Two Steps depend on each other.", "A repair introduced a backward edge."), "reject_plan_and_rebuild_acyclic_suffix", retry_scope=R.PLAN_SUFFIX, replan_allowed=True),
    _d("PLAN_REQUIREMENT_MISSING", C.PLAN, "plan", "The plan omits a required root obligation.", ("A multi-part question was treated as one target.", "Existence and uniqueness or bound and attainability were not separated."), "insert_missing_obligation_steps", retry_scope=R.PLAN_SUFFIX, replan_allowed=True),
    _d("PLAN_UNVERIFIED_ASSUMPTION", C.PLAN, "plan", "The plan treats a hypothesis or method hint as an established Fact.", ("A concrete potential function was placed in allowed facts.", "A guessed formula appears in success criteria."), "demote_claim_to_hypothesis_and_add_verification_step", retry_scope=R.PLAN_SUFFIX, replan_allowed=True),
    _d("PLAN_STEP_OVERSIZED", C.PLAN, "plan", "A Step does not reduce the mathematical difficulty of its parent obligation.", ("The goal restates the original problem.", "Several independent obligations were combined."), "refine_step_into_smaller_verifiable_tasks", retry_scope=R.SAME_STEP, replan_allowed=True),
    _d("PLAN_SUCCESS_CRITERIA_INVALID", C.PLAN, "plan", "Step success criteria are not independently checkable.", ("Criteria use terms such as reasonable or complete analysis.", "The expected output has no schema or evidence requirement."), "rewrite_only_success_criteria", retry_scope=R.SAME_STEP, replan_allowed=True),
    _d("PLAN_FAILED_METHOD_REUSED", C.PLAN, "plan", "A new plan repeats a falsified method family.", ("Failure Memory was omitted from Planner context.", "The same method was paraphrased without material change."), "reject_duplicate_method_and_request_material_change", retry_scope=R.PLAN_SUFFIX, replan_allowed=True),
    _d("NO_MATERIAL_PLAN_CHANGE", C.PLAN, "plan", "Replanning did not materially change the failed route.", ("Core method, bridge claim and dependencies are unchanged.", "Planner rewrote wording only."), "keep_verified_prefix_and_request_distinct_method", retry_scope=R.PLAN_SUFFIX, replan_allowed=True),
    _d("PREREQUISITE_MISSING", C.DEPENDENCY, "select_step", "The active Step lacks a necessary verified prerequisite.", ("Planner dependency references only a Step, not its Fact.", "A key lemma was discovered during execution."), "insert_prerequisite_step_before_current_step", retry_scope=R.PLAN_SUFFIX, replan_allowed=True),
    _d("DEPENDENCY_INVALID", C.DEPENDENCY, "verify", "A Claim depends on a missing, revoked or out-of-scope Fact.", ("A Fact was revoked after a counterexample.", "A branch-local assumption leaked across branches.", "An ID points to another plan version."), "invalidate_only_dependent_suffix_and_replan_locally", retry_scope=R.PLAN_SUFFIX, affects_math_state=True, replan_allowed=True),
    _d("CONCLUSION_DEPENDENCY_FAILED", C.DEPENDENCY, "commit", "A submitted conclusion has an unresolved dependency.", ("depends_on contains a rejected conclusion.", "A required Fact never entered the ledger."), "keep_conclusion_candidate_and_restore_dependency", retry_scope=R.SAME_STEP, replan_allowed=True),

    # Mathematical solving outcomes.
    _d("MATH_WRONG_CLAIM", C.MATH, "verify", "A candidate mathematical Claim is false.", ("A deterministic counterexample was found.", "An exact computation contradicts the Claim.", "A concrete logical implication is invalid."), "reject_claim_record_failed_strategy_and_repair_suffix", retry_scope=R.SAME_STEP, math_failure=True, affects_math_state=True, replan_allowed=True, required_context=("problem_id", "step_id", "artifact_id")),
    _d("MATH_MISSING_JUSTIFICATION", C.MATH, "verify", "A Claim may be correct but the required proof is incomplete.", ("A recurrence, theorem condition or key implication was asserted.", "Only examples or a final formula were supplied."), "keep_valid_claims_and_request_missing_bridge_only", retry_scope=R.SAME_STEP, required_context=("problem_id", "step_id", "artifact_id")),
    _d("MATH_METHOD_FAILED", C.MATH, "solve", "The attempted method did not establish the Step goal.", ("A candidate invariant is not monotone.", "The construction violates a condition.", "The method reaches no new Claim or evidence."), "record_method_fingerprint_and_start_distinct_attempt", retry_scope=R.SAME_STEP, math_failure=True, replan_allowed=True),
    _d("MATH_COUNTEREXAMPLE_FOUND", C.MATH, "execute", "A counterexample falsified a candidate method Claim.", ("Small deterministic search found a violating state.", "Symbolic checking disproved a universal statement."), "freeze_helpers_reject_claim_and_record_counterexample", retry_scope=R.SAME_STEP, math_failure=True, affects_math_state=True, replan_allowed=True),
    _d("MATH_INSUFFICIENT_INFORMATION", C.MATH, "solve", "The current Step cannot be completed from allowed premises.", ("A prerequisite lemma is absent.", "The problem statement was parsed incompletely.", "Necessary case conditions are missing."), "insert_prerequisite_or_repair_step_contract", retry_scope=R.PLAN_SUFFIX, replan_allowed=True),
    _d("MATH_CANDIDATE_CONFLICT", C.MATH, "verify", "Two candidate conclusions assign incompatible values or predicates.", ("Independent Helpers returned different bare answers.", "One result is stale or lacks provenance."), "freeze_new_helpers_and_arbitrate_by_evidence_priority", retry_scope=R.SAME_STEP, affects_math_state=True),

    # Verification and Fact admission.
    _d("REVIEWER_REQUEST_FAILED", C.VERIFICATION, "verify", "A reviewer could not return a usable review.", ("Provider timeout, limit or transport failure.", "Reviewer protocol parsing failed."), "keep_pending_review_and_retry_only_failed_role", retry_scope=R.SAME_REVIEWER, required_context=("problem_id", "artifact_id", "reviewer_role")),
    _d("REVIEW_CONFLICT", C.VERIFICATION, "verify", "Reviewer conclusions conflict on a concrete issue.", ("Forward reviewer rejected while adversarial reviewer found no flaw.", "A reviewer disagrees with deterministic evidence."), "prefer_deterministic_evidence_or_run_one_arbitration", retry_scope=R.SAME_REVIEWER, required_context=("problem_id", "artifact_id")),
    _d("ARBITRATION_FAILED", C.VERIFICATION, "verify", "The dispute arbitrator failed or returned an unresolved result.", ("Arbitrator request failed.", "The report did not address the disputed Claim.", "The protocol was malformed."), "preserve_reviews_and_leave_artifact_pending", retry_scope=R.SAME_REVIEWER),
    _d("DETERMINISTIC_CHECK_FAILED", C.VERIFICATION, "verify", "A deterministic verifier rejected the candidate.", ("Matrix, equation, enumeration or domain checks failed.", "The artifact is inconsistent with recorded evidence."), "reject_only_failed_atomic_claim", retry_scope=R.SAME_STEP, affects_math_state=True),
    _d("CONCLUSION_VERIFICATION_FAILED", C.VERIFICATION, "verify", "A conclusion did not satisfy its verifier profile.", ("Required proof or computation is missing.", "The verifier found a scoped defect."), "keep_verified_atomic_claims_and_repair_failed_claim", retry_scope=R.SAME_STEP),
    _d("VERIFIER_FALSE_ACCEPT", C.VERIFICATION, "audit", "Audit detected that an incorrect Claim had been accepted.", ("Warnings were treated as passes.", "Arbitration ignored a concrete flaw.", "The verifier checked presentation instead of mathematics."), "revoke_fact_invalidate_dependents_and_open_incident", retry_scope=R.PLAN_SUFFIX, severity=S.CRITICAL, affects_math_state=True, replan_allowed=True, required_context=("problem_id", "artifact_id", "fact_id")),
    _d("VERIFIER_FALSE_REJECT", C.VERIFICATION, "audit", "Audit detected that a correct Claim had been rejected.", ("Equivalent forms were not recognized.", "The reviewer used whole-problem scope for a local Step.", "Formatting was mistaken for mathematical failure."), "restore_candidate_and_reverify_with_correct_scope", retry_scope=R.SAME_STEP, severity=S.CRITICAL, required_context=("problem_id", "artifact_id")),
    _d("BAD_FACT_COMMITTED", C.VERIFICATION, "commit", "An unverified or false Claim entered the Fact Ledger.", ("verification.status was not checked.", "Artifact and Claim statuses were conflated.", "A Helper success flag was treated as truth."), "revoke_fact_and_all_dependent_unverified_suffixes", retry_scope=R.PLAN_SUFFIX, severity=S.CRITICAL, affects_math_state=True, replan_allowed=True, required_context=("problem_id", "fact_id")),

    # State machine and lifecycle.
    _d("INVALID_STATE_TRANSITION", C.STATE, "state", "The state machine attempted an illegal transition.", ("A completed Step returned to active without a new Attempt.", "A rejected Artifact was committed.", "A pending review was finalized."), "reject_transition_and_restore_last_valid_checkpoint", retry_scope=R.SAME_NODE, severity=S.CRITICAL),
    _d("STATE_INVARIANT_VIOLATION", C.STATE, "state", "Fields form an impossible state combination.", ("passed is paired with retry or failure_count>0.", "completed is paired with a failure reason.", "Root closure conflicts with open obligations."), "reconcile_state_without_math_replan", retry_scope=R.SAME_NODE, severity=S.CRITICAL),
    _d("STALE_FACT_REUSED", C.STATE, "context", "A revoked or superseded Fact was included in current context.", ("Context assembly read historical artifacts.", "Replan failed to reload only active Facts."), "remove_stale_fact_and_invalidate_only_dependents", retry_scope=R.SAME_NODE, severity=S.CRITICAL, affects_math_state=True),
    _d("ARTIFACT_ID_COLLISION", C.STATE, "commit", "Two plans or attempts produced the same Artifact identifier.", ("IDs are scoped only by step number.", "Plan and Attempt versions were omitted."), "generate_global_uid_and_reconcile_references", retry_scope=R.SAME_NODE, severity=S.CRITICAL),
    _d("ARTIFACT_LIFECYCLE_INVALID", C.STATE, "commit", "Artifact lifecycle pointers and status disagree.", ("A superseded artifact is still current.", "A rejected artifact remains current_verified.", "Revocation did not update the owning Step."), "reconcile_current_superseded_and_revoked_pointers", retry_scope=R.SAME_NODE, severity=S.CRITICAL),
    _d("CURRENT_ARTIFACT_MISSING", C.STATE, "final_verify", "A required Step has no current verified Artifact pointer.", ("Final verifier inspected history rather than current state.", "Commit logic never set current_verified_artifact_id."), "locate_latest_verified_artifact_or_repair_step_state", retry_scope=R.SAME_NODE),
    _d("ROOT_CLOSURE_CONFLICT", C.STATE, "closure", "Root-goal closure indicators disagree.", ("The LLM declared closure without deterministic obligation matching.", "Final verification and RootGoalSpec used different sources."), "recompute_closure_from_verified_fact_dag", retry_scope=R.SAME_NODE, severity=S.CRITICAL),
    _d("OBLIGATION_STATE_CONFLICT", C.STATE, "closure", "Required obligations and completion counters disagree.", ("Generic close_root_goal replaced typed obligations.", "One intermediate value incorrectly closed multiple requirements."), "rebuild_obligation_status_from_verified_support_edges", retry_scope=R.SAME_NODE),
    _d("NO_PROGRESS_LOOP", C.STATE, "controller", "The same state and action repeat without verified progress.", ("State fingerprints are not checked.", "Repeated answers or methods count as progress.", "Failure feedback is not returned to the controller."), "stop_repeated_action_and_finalize_or_change_method", retry_scope=R.SAME_STEP, severity=S.CRITICAL),
    _d("CHECKPOINT_RESTORE_FAILED", C.STATE, "recover", "The last valid checkpoint could not be restored.", ("Checkpoint schema is stale.", "Required Fact or Artifact references are missing."), "fall_back_to_last_serializable_verified_frontier", retry_scope=R.SAME_NODE, severity=S.CRITICAL),
    _d("HARNESS_INVARIANT_VIOLATION", C.STATE, "execute", "The deterministic tool harness violated a transaction invariant.", ("A successful transaction has no raw result.", "A successful tool result was not materialized as an Artifact.", "A dispatcher result cannot be matched to its registered transaction."), "stop_tool_pipeline_and_restore_last_valid_checkpoint", recoverable=False, retry_scope=R.NONE, severity=S.CRITICAL),

    # Final answer and obligation coverage.
    _d("REROUTE_REQUIRED", C.FINALIZATION, "finalize", "The current route cannot produce a valid final answer.", ("Required output type is unsupported.", "A capability is missing."), "reroute_only_if_budget_and_open_obligation_require_it", retry_scope=R.PLAN_SUFFIX),
    _d("FINALIZATION_REJECTED", C.FINALIZATION, "finalize", "Final deterministic validation rejected the submission.", ("Answer shape or evidence references are invalid.", "Required obligations remain open."), "return_object_level_errors_and_repair_final_submission", retry_scope=R.SAME_NODE),
    _d("ANSWER_FORMATTING_FAILED", C.FINALIZATION, "format", "Final formatting failed to preserve a valid answer.", ("Part markers are missing.", "Formatter output is empty or changes mathematical content."), "discard_formatter_output_and_compile_source_artifacts", retry_scope=R.SAME_NODE),
    _d("INTEGRATION_FAILED", C.FINALIZATION, "integrate", "Verified parts could not be integrated into one answer.", ("Part IDs or ordering are inconsistent.", "One required part has no current Artifact."), "integrate_from_current_verified_artifacts_only", retry_scope=R.SAME_NODE),
    _d("INVALID_FINAL_ANSWER", C.FINALIZATION, "finalize", "The final response is empty, UNKNOWN, or violates the answer schema.", ("No candidate survived finalization.", "The answer compiler rejected the payload."), "submit_best_verified_partial_only_if_policy_allows", retry_scope=R.SAME_NODE),
    _d("PARTIAL_ANSWER", C.FINALIZATION, "final_verify", "The final response omits at least one required part.", ("Compiler emitted only the latest Artifact.", "Obligation coverage was not checked."), "recompile_all_required_verified_parts", retry_scope=R.SAME_NODE),
    _d("OBLIGATION_MISSING", C.FINALIZATION, "final_verify", "A required Root Obligation is not closed.", ("The plan omitted a subproblem.", "A proof direction, boundary case or construction is absent."), "continue_only_the_missing_obligation", retry_scope=R.PLAN_SUFFIX, replan_allowed=True),
    _d("EVIDENCE_REFERENCE_ERROR", C.FINALIZATION, "finalize", "Final evidence references use wrong IDs or namespaces.", ("artifact_id was placed in tool_ids.", "Natural-language provenance was not normalized."), "repair_reference_fields_without_resolving_math", retry_scope=R.SAME_NODE),
    _d("FINAL_SUBMISSION_ERROR", C.FINALIZATION, "finalize", "A mathematically formed answer could not be submitted.", ("submit_answer schema validation failed.", "Failure feedback was not returned.", "The controller repeated the same invalid submission."), "return_validation_error_and_repair_submission_once", retry_scope=R.SAME_NODE, severity=S.CRITICAL),
    _d("CORRECT_BUT_NOT_FINALIZED", C.FINALIZATION, "audit", "Audit found a correct answer that never reached final_response.", ("Formatting, evidence references or state closure rejected it.", "The run ended in a retry loop."), "repair_finalization_path_and_add_regression_case", retry_scope=R.SAME_NODE, severity=S.CRITICAL),
    _d("FINAL_VERIFICATION_FAILED", C.FINALIZATION, "final_verify", "The current final answer failed verification.", ("A required current Artifact is unverified.", "The proof or answer is materially incomplete."), "return_precise_failed_object_and_repair_only_that_object", retry_scope=R.SAME_NODE),

    # Budgets. These never count as mathematical failures.
    _d("BUDGET_EXHAUSTED", C.BUDGET, "controller", "A generic execution budget was exhausted.", ("Request, Token, time or graph limits were reached."), "finalize_best_verified_progress_with_cause", recoverable=False, retry_scope=R.NONE),
    _d("STEP_TOOL_BUDGET_EXHAUSTED", C.BUDGET, "execute", "The active Step used all allowed tool calls.", ("Equivalent tools were called repeatedly.", "Tool calls did not produce verified progress."), "stop_tools_and_use_existing_evidence_or_refine_step", recoverable=False, retry_scope=R.NONE),
    _d("REASONING_BUDGET_EXHAUSTED", C.BUDGET, "controller", "The reasoning-round budget was exhausted.", ("No-progress rounds accumulated.", "Protocol retries consumed reasoning rounds incorrectly."), "finalize_verified_progress_or_return_typed_unknown", recoverable=False, retry_scope=R.NONE),
    _d("REPLAN_BUDGET_EXHAUSTED", C.BUDGET, "plan", "No plan revisions remain.", ("Replans made no material change.", "Infrastructure failures incorrectly consumed plan attempts."), "restore_best_accepted_plan_and_finalize_progress", recoverable=False, retry_scope=R.NONE),
    _d("FALLBACK_BUDGET_EXHAUSTED", C.BUDGET, "fallback", "No fallback calls remain.", ("Fallback was invoked for recoverable protocol or transport failures.", "Fallback repeated the same route."), "stop_fallback_and_finalize_verified_progress", recoverable=False, retry_scope=R.NONE),
]


ERROR_CATALOG: dict[str, ErrorDefinition] = {item.code: item for item in _DEFINITIONS}

if len(ERROR_CATALOG) != len(_DEFINITIONS):
    raise RuntimeError("Duplicate error code in OpenAI-Math error contract")


def get_error_definition(error_code: str) -> ErrorDefinition:
    """Return a canonical definition or raise a useful error."""

    code = str(error_code or "").strip().upper()
    try:
        return ERROR_CATALOG[code]
    except KeyError as exc:
        raise KeyError(f"Unknown OpenAI-Math error code: {code or '<empty>'}") from exc


def definitions_by_category(category: C | str) -> tuple[ErrorDefinition, ...]:
    value = category.value if isinstance(category, C) else str(category or "")
    return tuple(item for item in _DEFINITIONS if item.category.value == value)


__all__ = ["ERROR_CATALOG", "definitions_by_category", "get_error_definition"]
