from scripts.testset_v1 import inventory_advanced_documents as docs


def test_problem_markers_are_discovery_signals():
    text = "Problem 1. Prove the claim.\nQuestion 2: Find the value.\n3. Check the boundary case."
    assert len(docs.STRICT_PROBLEM.findall(text)) == 2
    assert len(docs.LOOSE_NUMBERED.findall(text)) == 1


def test_solution_filename_detection():
    assert docs.SOLUTION_NAME.search("exam10sol")
    assert docs.SOLUTION_NAME.search("problem_set_answers")
    assert not docs.SOLUTION_NAME.search("exam10")


def test_duplicate_document_groups_keep_only_hashes_and_relative_paths():
    rows = [
        {"sha256": "a" * 64, "relative_path": "Advanced-A/one.pdf"},
        {"sha256": "a" * 64, "relative_path": "Advanced-B/two.pdf"},
        {"sha256": "b" * 64, "relative_path": "Advanced-C/three.pdf"},
    ]
    groups = docs.duplicate_groups(rows)
    assert groups == [
        {
            "sha256": "a" * 64,
            "member_count": 2,
            "relative_paths": ["Advanced-A/one.pdf", "Advanced-B/two.pdf"],
            "review_status": "exact_duplicate",
        }
    ]
