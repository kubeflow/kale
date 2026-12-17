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
"""Tests for the flags of the `kale` command line interface."""

import sys
from unittest import mock

import nbformat as nbf
import pytest
import yaml

from kale import cli


def _write_nb(path):
    """Write a single-step notebook with empty Kale metadata."""
    nb = nbf.v4.new_notebook()
    nb.metadata["kubeflow_notebook"] = {"volumes": []}
    cell = nbf.v4.new_code_cell(source="x = 1")
    cell.metadata["tags"] = ["step:one"]
    nb.cells.append(cell)
    nbf.write(nb, str(path))
    return path


def test_docker_image_flag_sets_base_image(tmp_path, monkeypatch):
    """`--docker_image` sets the base image of the generated components.

    Regression test: the flag was passed on as a `docker_image` metadata
    override, a field the config does not have, so the CLI failed with a
    RuntimeError.
    """
    nb = _write_nb(tmp_path / "nb.ipynb")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["kale", "--nb", str(nb), "--docker_image", "python:3.12"])

    # Building the KFP package from the generated DSL is out of scope here.
    with mock.patch.object(cli.kfputils, "compile_pipeline"):
        cli.main()

    (dsl_script,) = (tmp_path / ".kale").glob("*.kale.py")
    assert "base_image='python:3.12'" in dsl_script.read_text()


def _write_step_cells(path, cells):
    nb = nbf.v4.new_notebook(
        cells=[
            nbf.v4.new_code_cell(source=source, metadata={"tags": tags}) for source, tags in cells
        ],
    )
    nbf.write(nb, path)
    return path


@pytest.mark.parametrize("referenced", [False, True], ids=["standalone", "referenced"])
def test_cli_keeps_dependency_tags_from_all_cells_of_a_step(tmp_path, monkeypatch, referenced):
    """Dependencies between independently executable tasks must not be dropped."""
    nb = _write_step_cells(
        tmp_path / "nb.ipynb",
        [
            ("artifact_value = 42", ["step:prepare"]),
            ("print('check')", ["step:check"]),
            ("print(artifact_value)", ["step:process", "prev:prepare"]),
            ("print('second')", ["step:process", "prev:prepare", "prev:check"]),
        ],
    )
    if referenced:
        root = nbf.v4.new_notebook(
            cells=[
                nbf.v4.new_code_cell(
                    metadata={"tags": ["notebook:child"], "notebook_path": nb.name},
                ),
            ],
        )
        nb = tmp_path / "root.ipynb"
        nbf.write(root, nb)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["kale", "--nb", str(nb)])

    cli.main()

    (package,) = (tmp_path / ".kale").glob("*.pipeline.yaml")
    spec = next(yaml.safe_load_all(package.read_text()))
    if referenced:
        tasks = spec["components"]["comp-child"]["dag"]["tasks"]
        (dsl_script,) = (tmp_path / ".kale").glob("kale_notebook_*.py")
    else:
        tasks = spec["root"]["dag"]["tasks"]
        (dsl_script,) = (tmp_path / ".kale").glob("*.kale.py")
    assert sorted(tasks["process-step"]["dependentTasks"]) == ["check-step", "prepare-step"]
    dsl = dsl_script.read_text()
    assert dsl.index("print(artifact_value)") < dsl.index("print('second')")


@pytest.mark.parametrize(
    ("dependency", "message"),
    [
        ("missing", "Step missing does not exist"),
        ("process", "would create a cycle"),
        ("check", "would create a cycle"),
    ],
)
def test_cli_rejects_invalid_dependency_on_a_later_step_cell(
    tmp_path, monkeypatch, dependency, message
):
    nb = _write_step_cells(
        tmp_path / "nb.ipynb",
        [
            ("print('first')", ["step:process"]),
            ("print('check')", ["step:check", "prev:process"]),
            ("print('second')", ["step:process", f"prev:{dependency}"]),
        ],
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["kale", "--nb", str(nb)])

    with pytest.raises(ValueError, match=message):
        cli.main()

    assert not (tmp_path / ".kale").exists()
