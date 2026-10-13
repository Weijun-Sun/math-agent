from experiment.aime_process_report import event_data, ensemble_audit


def test_lane_identity_survives_nested_node_event():
    assert event_data({"content": {"lane_id": 3, "node": "reason", "content": {"round": 2}}}) == {
        "lane_id": 3, "round": 2}


def test_review_component_ablation_uses_fixed_vote_without_gold_selection(monkeypatch):
    monkeypatch.setattr("experiment.aime_process_report.grade_answer",
                        lambda gold, value: {"correct": gold == value})
    final = {"final_response": "7", "ensemble": {
        "decision": "arbitration", "review_used": True, "review_error": "",
        "groups": [{"answer": "5", "votes": 2}, {"answer": "7", "votes": 2}],
        "lanes": [{"lane_id": i + 1, "final_response": value}
                  for i, value in enumerate(["5", "5", "7", "7"])]}}
    report = ensemble_audit(final, "7")
    assert report["vote_only_answer"] == "5"
    assert report["vote_only_correct"] is False
    assert report["lane_one_correct"] is False
    assert report["review_rescued"] is True
    assert report["review_harmed"] is False
