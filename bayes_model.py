"""The ten-variable Bayesian network and its handcrafted probabilities."""

import csv
from itertools import product
from math import exp, isfinite
from pathlib import Path

from pgmpy.factors.discrete import TabularCPD
from pgmpy.inference import VariableElimination
from pgmpy.models import DiscreteBayesianNetwork


STATES = {
    "Difficulty1": ["easy", "hard"],
    "Difficulty2": ["easy", "hard"],
    "Difficulty3": ["easy", "hard"],
    "Mastery": ["low", "medium", "high"],
    "StressNow": ["low", "medium", "high"],
    "DaysRemaining": ["urgent", "soon", "plenty"],
    "Action": ["rest", "light", "intense"],
    "Preparedness": ["low", "medium", "high"],
    "StressAfter": ["low", "medium", "high"],
    "ExamSuccess": ["fail", "pass"],
}

ACTIONS = {
    "rest": {"label": "Rest day", "hours": 0},
    "light": {"label": "Light review", "hours": 1},
    "intense": {"label": "Intensive study", "hours": 5},
}

# Subjective, inspectable parameters; these are not learned from student data.
MASTERY_SCORE = {"low": 0.25, "medium": 0.53, "high": 0.83}
TIME_BONUS = {"urgent": -0.08, "soon": 0.0, "plenty": 0.08}
LEARNING_GAIN = {"rest": 0.0, "light": 0.18, "intense": 0.48}
CURRENT_STRESS = {"low": -0.25, "medium": 0.05, "high": 0.40}
CRAMMING_LOAD = {"urgent": 0.12, "soon": 0.06, "plenty": 0.0}
ACTION_LOAD = {"rest": -0.30, "light": 0.03, "intense": 0.40}
PASS_BASE = {"low": 0.12, "medium": 0.62, "high": 0.96}
STRESS_PASS_PENALTY = {"low": 0.0, "medium": 0.05, "high": 0.16}


def three_state_probabilities(score, first_threshold, second_threshold):
    """Convert a score to ordered low/medium/high probabilities."""
    above_first = 1 / (1 + exp(-8 * (score - first_threshold)))
    above_second = 1 / (1 + exp(-8 * (score - second_threshold)))
    return [1 - above_first, above_first - above_second, above_second]


def preparedness_probabilities(difficulty1, difficulty2, difficulty3,
                              mastery, days, action, hard_penalty=0.07):
    hard_concepts = [difficulty1, difficulty2, difficulty3].count("hard")
    score = (MASTERY_SCORE[mastery] - hard_penalty * hard_concepts
             + TIME_BONUS[days] + LEARNING_GAIN[action])
    return three_state_probabilities(score, 0.35, 0.65)


def stress_probabilities(current_stress, days, action):
    score = (CURRENT_STRESS[current_stress] + CRAMMING_LOAD[days]
             + ACTION_LOAD[action])
    return three_state_probabilities(score, 0.20, 0.55)


def success_probabilities(preparedness, stress_after):
    pass_probability = max(0.01, PASS_BASE[preparedness]
                           - STRESS_PASS_PENALTY[stress_after])
    return [1 - pass_probability, pass_probability]


def make_cpd(variable, parents, probability_function):
    """Enumerate every parent assignment into a complete TabularCPD."""
    columns = [probability_function(*assignment)
               for assignment in product(*(STATES[parent] for parent in parents))]
    return TabularCPD(
        variable, len(STATES[variable]),
        [list(row) for row in zip(*columns)],
        evidence=parents, evidence_card=[len(STATES[parent]) for parent in parents],
        state_names={name: STATES[name] for name in [variable] + parents},
    )


def build_model(hard_penalty=0.07):
    preparedness_parents = ["Difficulty1", "Difficulty2", "Difficulty3",
                            "Mastery", "DaysRemaining", "Action"]
    stress_parents = ["StressNow", "DaysRemaining", "Action"]
    success_parents = ["Preparedness", "StressAfter"]
    edges = [(parent, "Preparedness") for parent in preparedness_parents]
    edges += [(parent, "StressAfter") for parent in stress_parents]
    edges += [(parent, "ExamSuccess") for parent in success_parents]
    model = DiscreteBayesianNetwork(edges)

    priors = {
        "Difficulty1": [0.5, 0.5], "Difficulty2": [0.5, 0.5],
        "Difficulty3": [0.5, 0.5], "Mastery": [0.3, 0.4, 0.3],
        "StressNow": [0.4, 0.4, 0.2], "DaysRemaining": [0.2, 0.4, 0.4],
        "Action": [1 / 3, 1 / 3, 1 / 3],
    }
    for variable, probabilities in priors.items():
        model.add_cpds(TabularCPD(
            variable, len(probabilities), [[p] for p in probabilities],
            state_names={variable: STATES[variable]},
        ))
    model.add_cpds(
        make_cpd("Preparedness", preparedness_parents,
                 lambda *assignment: preparedness_probabilities(*assignment, hard_penalty=hard_penalty)),
        make_cpd("StressAfter", stress_parents, stress_probabilities),
        make_cpd("ExamSuccess", success_parents, success_probabilities),
    )
    model.check_model()
    return model


def utility(exam_success, stress_after, action, stress_weight=1.0):
    success_reward = 100 if exam_success == "pass" else 0
    stress_cost = {"low": 0, "medium": 9, "high": 28}[stress_after]
    return (success_reward - stress_weight * stress_cost
            - 1.2 * ACTIONS[action]["hours"])


def evaluate_actions(evidence, stress_weight=1.0, model=None):
    """Query the JOINT posterior and sum utility over all six outcomes."""
    if not isfinite(stress_weight) or stress_weight < 0:
        raise ValueError("Stress weight must be finite and nonnegative.")
    inference = VariableElimination(model if model is not None else build_model())
    results = []
    for action in ACTIONS:
        joint = inference.query(
            variables=["ExamSuccess", "StressAfter"],
            evidence={**evidence, "Action": action}, show_progress=False,
        )
        expected_utility = 0.0
        pass_probability = 0.0
        high_stress_probability = 0.0
        outcomes = []
        for success, stress in product(STATES["ExamSuccess"], STATES["StressAfter"]):
            probability = float(joint.get_value(ExamSuccess=success, StressAfter=stress))
            value = utility(success, stress, action, stress_weight)
            expected_utility += probability * value
            pass_probability += probability * (success == "pass")
            high_stress_probability += probability * (stress == "high")
            outcomes.append({"exam_success": success, "stress_after": stress,
                             "probability": probability, "utility": value})
        results.append({"action": action, **ACTIONS[action],
                        "expected_utility": expected_utility,
                        "pass_probability": pass_probability,
                        "high_stress_probability": high_stress_probability,
                        "outcomes": outcomes})
    return results


def export_cpts(output_directory):
    """Write every probability, including root priors, for the project report."""
    output_directory = Path(output_directory)
    output_directory.mkdir(parents=True, exist_ok=True)
    for cpd in build_model().get_cpds():
        parents = cpd.variables[1:]
        with (output_directory / f"{cpd.variable}.csv").open("w", newline="") as file:
            writer = csv.writer(file, lineterminator="\n")
            writer.writerow(parents + ["state", "probability"])
            for assignment in product(*(STATES[name] for name in parents)):
                evidence = dict(zip(parents, assignment))
                for state in STATES[cpd.variable]:
                    probability = cpd.get_value(**evidence, **{cpd.variable: state})
                    writer.writerow([*assignment, state, f"{probability:.10f}"])
