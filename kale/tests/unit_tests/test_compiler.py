# Copyright 2026 The Kubeflow Authors.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import ast
from types import SimpleNamespace

import pytest

from kale.compiler import Compiler, to_kale_env_var_name
from kale.step import PipelineParam


def _get_env_var_name_filter():
    """Return the to_kale_env_var_name Jinja2 filter from the Compiler env."""
    compiler = Compiler.__new__(Compiler)
    compiler.templating_env = None
    env = compiler._get_templating_env()
    return env.filters["to_kale_env_var_name"]


@pytest.mark.parametrize(
    "pvc_name,expected",
    [
        ("raw-data", "KALE_VOLUME_RAW_DATA"),
        ("my.pvc", "KALE_VOLUME_MY_PVC"),
        ("data123", "KALE_VOLUME_DATA123"),
        ("UPPER", "KALE_VOLUME_UPPER"),
        ("a-b_c.d/e", "KALE_VOLUME_A_B_C_D_E"),
        ("single", "KALE_VOLUME_SINGLE"),
    ],
)
def test_to_kale_env_var_name(pvc_name, expected):
    """to_kale_env_var_name converts PVC names to KALE_VOLUME_<NAME> env var names."""
    assert to_kale_env_var_name(pvc_name) == expected
    assert _get_env_var_name_filter()(pvc_name) == expected


def _compiler_with_volumes(volumes):
    """Build a bare Compiler whose pipeline.config.volumes is the given list."""
    compiler = Compiler.__new__(Compiler)
    compiler.pipeline = SimpleNamespace(config=SimpleNamespace(volumes=volumes))
    return compiler


def test_check_unique_volume_env_vars_allows_distinct_names():
    """Distinct derived env var names pass the uniqueness check."""
    compiler = _compiler_with_volumes(
        [
            SimpleNamespace(name="raw-data", expose_as_env_var=True),
            SimpleNamespace(name="model-store", expose_as_env_var=True),
            SimpleNamespace(name="raw.data", expose_as_env_var=False),
        ]
    )
    compiler._check_unique_volume_env_vars()


def test_check_unique_volume_env_vars_raises_on_collision():
    """Colliding derived env var names raise ValueError at compile time."""
    compiler = _compiler_with_volumes(
        [
            SimpleNamespace(name="my-data", expose_as_env_var=True),
            SimpleNamespace(name="my.data", expose_as_env_var=True),
        ]
    )
    with pytest.raises(ValueError, match=r"my-data.*my\.data.*KALE_VOLUME_MY_DATA"):
        compiler._check_unique_volume_env_vars()


def test_check_unique_volume_env_vars_ignores_unexposed_volumes():
    """Volumes without expose_as_env_var do not participate in the collision check."""
    compiler = _compiler_with_volumes(
        [
            SimpleNamespace(name="my-data", expose_as_env_var=True),
            SimpleNamespace(name="my.data", expose_as_env_var=False),
        ]
    )
    compiler._check_unique_volume_env_vars()


def _compiler_with_params(names):
    """Build a bare Compiler whose pipeline has the given parameter names."""
    compiler = Compiler.__new__(Compiler)
    compiler.pipeline = SimpleNamespace(
        pipeline_parameters={n: PipelineParam("int", i) for i, n in enumerate(names)}
    )
    return compiler


def test_check_unique_param_names_allows_distinct_names():
    """Parameters deriving distinct names pass the uniqueness check."""
    _compiler_with_params(["a", "B", "c_param"])._check_unique_param_names()


@pytest.mark.parametrize(
    "names, expected",
    [
        (["a", "A"], r"'a' and 'A' both become 'a'"),
        (["A", "a_param"], r"'A' and 'a_param' both become 'a_param'"),
    ],
)
def test_check_unique_param_names_raises_on_collision(names, expected):
    """Parameters deriving the same name raise ValueError at compile time."""
    with pytest.raises(ValueError, match=expected):
        _compiler_with_params(names)._check_unique_param_names()


def _render_step_config(labels=None, annotations=None):
    """Render the shared per-step config macro for a step with the given pod metadata."""
    compiler = Compiler.__new__(Compiler)
    compiler.templating_env = None
    env = compiler._get_templating_env()
    template = env.get_template("_step_config.jinja2")
    step = SimpleNamespace(
        config=SimpleNamespace(
            enable_caching=None,
            limits={},
            labels=labels or {},
            annotations=annotations or {},
            secrets={},
        )
    )
    return template.module.render(step=step, task_var="task", enable_caching=None, volumes=())


def _call_kwargs(rendered, function_name):
    """Parse the rendered call to function_name and return its keyword arguments."""
    lines = [line.strip() for line in rendered.splitlines() if function_name in line]
    assert len(lines) == 1, f"expected one {function_name} line, found {len(lines)}"
    try:
        tree = ast.parse(lines[0])
    except SyntaxError as exc:
        raise AssertionError(f"rendered {function_name} call is not valid Python: {exc}") from exc
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]
    assert len(calls) == 1, f"expected one {function_name} call, found {len(calls)}"
    kwargs = {}
    for keyword in calls[0].keywords:
        try:
            kwargs[keyword.arg] = ast.literal_eval(keyword.value)
        except ValueError:
            kwargs[keyword.arg] = None
    return kwargs


@pytest.mark.parametrize(
    "value",
    [
        'o"brien',
        "it's",
        'the "A" team',
        "line1\nline2",
        "back\\slash",
        "trailing-backslash\\",
    ],
)
def test_label_value_with_quotes_renders_valid_python(value):
    """A label value survives rendering as the same string in valid Python."""
    rendered = _render_step_config(labels={"team": value})
    kwargs = _call_kwargs(rendered, "add_pod_label")
    assert kwargs["label_key"] == "team"
    assert kwargs["label_value"] == value


@pytest.mark.parametrize(
    "value",
    [
        'o"brien',
        'the "A" team',
        "line1\nline2",
        "back\\slash",
    ],
)
def test_annotation_value_with_quotes_renders_valid_python(value):
    """An annotation value survives rendering as the same string in valid Python."""
    rendered = _render_step_config(annotations={"note": value})
    kwargs = _call_kwargs(rendered, "add_pod_annotation")
    assert kwargs["annotation_key"] == "note"
    assert kwargs["annotation_value"] == value
