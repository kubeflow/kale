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

import os
import textwrap
from types import SimpleNamespace
from unittest import mock

from kfp.dsl import HTML, Dataset, Metrics, Output
import pytest

from kale import NotebookProcessor
from kale.common import jputils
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


_PARAMS_NB = os.path.join(
    os.path.dirname(__file__), "../assets/notebooks/pipeline_parameters_and_metrics.ipynb"
)


class _StopStep(Exception):
    """Stops the generated step once it hands its code to the kernel."""


@pytest.mark.parametrize(
    "value",
    ["it's", 'say "hi"', "a\\b", "line1\nline2", "'''x'''", "{braces}", ""],
)
def test_str_pipeline_parameter_reaches_kernel_unchanged(value):
    """A str parameter is passed to the step kernel as an exact Python literal."""
    processor = NotebookProcessor(_PARAMS_NB, {"abs_working_dir": "/kale"})
    pipeline = processor.run()
    compiler = Compiler(pipeline, processor.get_imports_and_functions())
    code = compiler.generate_lightweight_component(pipeline.get_step("create_matrix"))

    # run the generated step function without KFP: drop the component
    # decorator and stop at run_code to see the blocks sent to the kernel
    namespace = {
        "kfp_dsl": SimpleNamespace(component=lambda **_: lambda fn: fn),
        "Output": Output,
        "HTML": HTML,
        "Metrics": Metrics,
        "Dataset": Dataset,
    }
    exec(code, namespace)
    artifact = SimpleNamespace(path="", metadata={})
    with (
        mock.patch.object(jputils, "run_code", side_effect=_StopStep) as run_code,
        pytest.raises(_StopStep),
    ):
        namespace["create_matrix_step"](
            create_matrix_html_report=artifact,
            kale_metrics_artifact=artifact,
            rnd_matrix_output_artifact=artifact,
            strtest=value,
        )
    parameters_block = run_code.call_args.args[0][0]

    kernel_globals = {}
    exec(textwrap.dedent(parameters_block), kernel_globals)
    assert kernel_globals["strtest"] == value
