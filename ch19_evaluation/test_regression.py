# file: ch19_evaluation/test_regression.py
"""Quality gates for CI. Run:  pytest ch19_evaluation -q

Thresholds are today's baseline minus a small margin: a change that makes
the system worse fails the build; raise them when the system improves.
"""
import pytest

import baseline
from ontology_quality import ontology_report
from run_eval import evaluate

GATES = {  # metric: minimum acceptable value (offline, deterministic run)
    "recall@k": 0.90, "rr": 0.85, "validity": 1.0, "precision": 0.80,
    "faithfulness": 0.90, "correct": 0.80, "sparql_exact": 0.80,
    "abstain_ok": 0.85,
}


@pytest.fixture(scope="module")
def summary():
    return evaluate(use_llm=False, k=5)[1]


@pytest.fixture(scope="module")
def onto():
    return ontology_report()


@pytest.mark.parametrize("metric", sorted(GATES))
def test_answer_quality_gate(summary, metric):
    assert summary[metric] >= GATES[metric], f"{metric} = {summary[metric]:.2f}"


def test_latency_budget(summary):
    assert summary["latency_p95_ms"] < 500  # offline pipeline, generous


def test_every_term_documented(onto):
    assert onto["label_completeness"] == 1.0
    assert onto["definition_completeness"] == 1.0


def test_no_undeclared_terms_in_data(onto):
    assert onto["undeclared_terms"] == []


def test_competency_questions(onto):
    assert onto["cq_coverage"] >= 0.8, onto["cq_failures"]


def test_shacl_gate_catches_bad_data(onto):
    assert onto["shacl_conformance"] == 1.0
    assert onto["shacl_conformance_bad_claims"] < 1.0  # the gate has teeth


def test_generated_sparql_is_read_only():
    for question in ("Which claims are high-value claims?",
                     "List the coverages on POL-1004."):
        query = baseline.to_sparql(question).upper()
        assert "INSERT" not in query and "DELETE" not in query
