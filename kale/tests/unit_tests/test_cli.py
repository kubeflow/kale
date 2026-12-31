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
"""Tests for how the CLI resolves notebook metadata against its own arguments."""

import re
import sys
from unittest import mock

import nbformat as nbf
import pytest

from kale import cli
from kale.cli import DEFAULT_EXPERIMENT_NAME
from kale.processors import NotebookProcessor

# What each name falls back to when neither the notebook nor the CLI sets it, as
# a pattern: an unnamed pipeline is called after its notebook's file and path.
FALLBACKS = [("pipeline_name", r"nb-[0-9a-f]{8}"), ("experiment_name", DEFAULT_EXPERIMENT_NAME)]


def _write_nb(path, metadata):
    """Write a single-step notebook whose Kale metadata is `metadata`."""
    nb = nbf.v4.new_notebook()
    nb.metadata["kubeflow_notebook"] = {"volumes": [], **metadata}
    cell = nbf.v4.new_code_cell(source="x = 1")
    cell.metadata["tags"] = ["step:one"]
    nb.cells.append(cell)
    nbf.write(nb, str(path))
    return path


def _cli_config(path, overrides=None):
    """Build the config the way `kale --nb` does.

    The CLI passes its own default as a kwarg (resolved *below* the notebook's
    metadata) and only explicitly-given arguments as metadata overrides
    (resolved *above* it).
    """
    processor = NotebookProcessor(
        str(path),
        overrides or {},
        experiment_name=DEFAULT_EXPERIMENT_NAME,
    )
    return processor.config


@pytest.mark.parametrize("field", ["pipeline_name", "experiment_name"])
def test_notebook_metadata_is_not_clobbered_by_cli_defaults(tmp_path, field):
    """A name set in the notebook survives a CLI run that does not pass one.

    Regression test: both arguments used to carry an argparse default, so they
    were always present in the overrides dict and always won over the notebook.
    Two notebooks compiled in one directory therefore shared a pipeline name and
    silently overwrote each other's generated modules.
    """
    nb = _write_nb(tmp_path / "nb.ipynb", {field: "from-metadata"})

    assert getattr(_cli_config(nb), field) == "from-metadata"


@pytest.mark.parametrize("field,default", FALLBACKS)
def test_cli_default_applies_when_notebook_names_neither(tmp_path, field, default):
    """With nothing in the notebook, each name still gets its fallback."""
    nb = _write_nb(tmp_path / "nb.ipynb", {})

    assert re.fullmatch(default, getattr(_cli_config(nb), field))


@pytest.mark.parametrize("field,default", FALLBACKS)
@pytest.mark.parametrize("empty", ["", None])
def test_cli_default_applies_when_notebook_value_is_empty(tmp_path, field, default, empty):
    """An empty name in the notebook falls back like a missing one.

    The labextension saves an unset field as an empty string (see
    `examples/base/candies_sharing.ipynb`, which has `"experiment_name": ""`),
    so an empty value has to be treated like a missing one. Otherwise the
    pipeline is submitted with no experiment name and KFP rejects it.
    """
    nb = _write_nb(tmp_path / "nb.ipynb", {field: empty})

    assert re.fullmatch(default, getattr(_cli_config(nb), field))


def test_explicit_empty_override_is_not_replaced_by_the_default(tmp_path):
    """Only the notebook's own empty value falls back; real values are kept."""
    nb = _write_nb(tmp_path / "nb.ipynb", {"experiment_name": ""})

    config = _cli_config(nb, {"experiment_name": "from-cli"})

    assert config.experiment_name == "from-cli"


@pytest.mark.parametrize("field", ["pipeline_name", "experiment_name"])
def test_explicit_cli_argument_still_wins(tmp_path, field):
    """An explicitly passed argument keeps precedence over the notebook."""
    nb = _write_nb(tmp_path / "nb.ipynb", {field: "from-metadata"})

    config = _cli_config(nb, {field: "from-cli"})

    assert getattr(config, field) == "from-cli"


def test_two_notebooks_keep_distinct_pipeline_names(tmp_path):
    """The names two notebooks are compiled under stay distinct.

    This is what keeps their generated DSL files from colliding: they are named
    after the pipeline.
    """
    first = _write_nb(tmp_path / "first.ipynb", {"pipeline_name": "first-pipeline"})
    second = _write_nb(tmp_path / "second.ipynb", {"pipeline_name": "second-pipeline"})

    assert _cli_config(first).pipeline_name != _cli_config(second).pipeline_name


@pytest.mark.parametrize(
    "metadata,dsl_file",
    [
        ({"pipeline_name": "from-metadata"}, r"from-metadata\.kale\.py"),
        ({}, r"nb-[0-9a-f]{8}\.kale\.py"),
    ],
    ids=["named", "unnamed"],
)
def test_cli_names_the_generated_file_after_the_notebook(tmp_path, monkeypatch, metadata, dsl_file):
    """`kale --nb` alone never compiles a notebook under a constant name.

    This runs `cli.main()` itself, so it fails if the CLI gets a default
    pipeline name back, whether as an argument default or as a fallback.
    """
    nb = _write_nb(tmp_path / "nb.ipynb", metadata)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["kale", "--nb", str(nb)])

    # Building the KFP package from the generated DSL is out of scope here.
    with mock.patch.object(cli.kfputils, "compile_pipeline"):
        cli.main()

    (dsl_script,) = (tmp_path / ".kale").glob("*.kale.py")
    assert re.fullmatch(dsl_file, dsl_script.name)
