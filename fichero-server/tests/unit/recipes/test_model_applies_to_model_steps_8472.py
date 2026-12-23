"""`--model` on Start goes to the steps that take a model; a step with none ('Leave out') runs as planned (#8472).

WHY: the run's model was set on every card and the route refused any card without a workflow, so a plan with
'Leave out' in it failed with 'Leave out has no model to choose'.
"""

from fichero_server.recipes.step_model import model_for_model_steps


def test_the_model_is_set_on_workflow_steps_and_the_rest_run_as_planned():
    runs = [
        {"card": "workflow", "steps": ["find-names-tag-words"], "workflow_id": "w1"},
        {"card": "leave-out", "steps": ["leave-out"], "workflow_id": None},
    ]
    out = model_for_model_steps(runs, "openai", "gpt-x")
    assert out[0]["provider_override"] == "openai" and out[0]["model_override"] == "gpt-x"
    assert out[1] == runs[1], "a step with no model is not given one"
