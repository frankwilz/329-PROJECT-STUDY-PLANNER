from itertools import product

import numpy as np
import pytest
from pgmpy.inference import BeliefPropagation, VariableElimination

from bayes_model import (ACTIONS, STATES, build_model, evaluate_actions,
                         preparedness_probabilities, stress_probabilities,
                         success_probabilities, utility)
from planner import profile_evidence


def test_ten_node_model_has_valid_non_deterministic_cpts():
    model = build_model()
    assert len(model.nodes()) == 10
    assert model.check_model()
    assert len(model.get_cpds()) == 10
    for cpd in model.get_cpds():
        assert np.allclose(cpd.get_values().sum(axis=0), 1)
        assert (cpd.get_values() > 0).all()
        assert (cpd.get_values() < 1).all()
        assert set(cpd.variables[1:]) == set(model.get_parents(cpd.variable))


def test_joint_inference_matches_independent_enumeration(profile, now):
    """A reference calculation sums out Preparedness explicitly, without pgmpy."""
    evidence, _ = profile_evidence(profile, now.date())
    for result in evaluate_actions(evidence):
        action = result["action"]
        ready = preparedness_probabilities("hard", "easy", "easy", "medium", "soon", action)
        stress = stress_probabilities("medium", "soon", action)
        expected_utility = 0
        reference_joint = {}
        for success, stress_after in product(STATES["ExamSuccess"], STATES["StressAfter"]):
            p = 0
            for readiness in STATES["Preparedness"]:
                p += (ready[STATES["Preparedness"].index(readiness)]
                      * stress[STATES["StressAfter"].index(stress_after)]
                      * success_probabilities(readiness, stress_after)[STATES["ExamSuccess"].index(success)])
            reference_joint[success, stress_after] = p
            expected_utility += p * utility(success, stress_after, action)
        assert sum(reference_joint.values()) == pytest.approx(1)
        for outcome in result["outcomes"]:
            assert outcome["probability"] == pytest.approx(reference_joint[outcome["exam_success"], outcome["stress_after"]])
        assert result["expected_utility"] == pytest.approx(expected_utility)


def test_variable_elimination_agrees_with_lecture_junction_tree(profile, now):
    evidence, _ = profile_evidence(profile, now.date())
    model = build_model()
    for action in ACTIONS:
        arguments = dict(variables=["ExamSuccess", "StressAfter"],
                         evidence={**evidence, "Action": action}, show_progress=False)
        exact = VariableElimination(model).query(**arguments)
        junction = BeliefPropagation(model).query(**arguments)
        for success, stress in product(STATES["ExamSuccess"], STATES["StressAfter"]):
            assert exact.get_value(ExamSuccess=success, StressAfter=stress) == pytest.approx(
                junction.get_value(ExamSuccess=success, StressAfter=stress))


def test_difficulty_alone_changes_the_best_action(profile, now):
    evidence, _ = profile_evidence(profile, now.date())
    choices = []
    for difficulty in ["easy", "hard"]:
        evidence.update({f"Difficulty{i}": difficulty for i in range(1, 4)})
        choices.append(max(evaluate_actions(evidence), key=lambda row: row["expected_utility"])["action"])
    assert choices == ["light", "intense"]


def test_stress_preference_can_change_decision(profile, now):
    profile.update(mastery="low", stress="medium", exam_date="2026-12-04")
    for concept in profile["concepts"]:
        concept["difficulty"] = "hard"
    evidence, _ = profile_evidence(profile, now.date())
    choose = lambda weight: max(evaluate_actions(evidence, weight), key=lambda row: row["expected_utility"])["action"]
    assert choose(1.0) == "intense"
    assert choose(2.0) == "rest"


@pytest.mark.parametrize("weight", [-1, float("nan"), float("inf")])
def test_invalid_utility_weight_rejected(profile, now, weight):
    evidence, _ = profile_evidence(profile, now.date())
    with pytest.raises(ValueError):
        evaluate_actions(evidence, weight)
