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

"""Tests for the constants shared with the frontend.

The tag patterns are now assembled from ``kale/shared_constants.json`` instead of
being spelled out in ``kale/processors/constants.py``. These tests pin the tag language that
assembly has to keep producing, so editing the shared file cannot silently change
which cell tags Kale accepts.
"""

import re

import pytest

from kale import pipeline, shared_constants
from kale.processors import constants


@pytest.mark.parametrize(
    "pattern,tag",
    [
        (constants.SKIP_TAG, "skip"),
        (constants.IMPORT_TAG, "imports"),
        (constants.FUNCTIONS_TAG, "functions"),
        (constants.PIPELINE_PARAMETERS_TAG, "pipeline-parameters"),
        (constants.PIPELINE_METRICS_TAG, "pipeline-metrics"),
        (constants.STEP_TAG, "step:my_step"),
        (constants.STEP_TAG, "step:_private"),
        # A `step:` tag with no name yet: the user is still typing it.
        (constants.STEP_TAG, "step:"),
        (constants.PREV_TAG, "prev:my_step"),
        (constants.LIMITS_TAG, "limit:nvidia.com/gpu:2"),
        (constants.IMAGE_TAG, "image:python:3.11-slim"),
        (constants.CACHE_TAG, "cache:enabled"),
        (constants.CACHE_TAG, "cache:disabled"),
        (constants.REPORT_TAG, "report:enabled"),
        (constants.REPORT_TAG, "report:disabled"),
        (constants.NOTEBOOK_TAG, "notebook:sub_pipeline"),
        (constants.SECRET_TAG, "secret:db-credentials:password:DB_PASSWORD"),
        (constants.ANNOTATION_TAG, "annotation:foo/bar:baz"),
        (constants.LABEL_TAG, "label:team:ml"),
    ],
)
def test_tag_patterns_accept_valid_tags(pattern, tag):
    assert re.match(pattern, tag)


@pytest.mark.parametrize(
    "pattern,tag",
    [
        (constants.SKIP_TAG, "skip:"),
        (constants.IMPORT_TAG, "import"),
        (constants.PIPELINE_PARAMETERS_TAG, "pipeline_parameters"),
        # Step names are Python identifiers: no upper case, no hyphens, no
        # leading digit.
        (constants.STEP_TAG, "step:My_Step"),
        (constants.STEP_TAG, "step:my-step"),
        (constants.STEP_TAG, "step:1step"),
        # Unlike `step:`, a `prev:` tag with no name refers to nothing.
        (constants.PREV_TAG, "prev:"),
        (constants.CACHE_TAG, "cache:yes"),
        (constants.REPORT_TAG, "report:"),
        # A reserved name is matched literally, so `-` is not a wildcard.
        (constants.PIPELINE_METRICS_TAG, "pipelinexmetrics"),
    ],
)
def test_tag_patterns_reject_invalid_tags(pattern, tag):
    assert not re.match(pattern, tag)


def test_reserved_cell_names_have_a_tag_pattern():
    """Every reserved name must be a tag the notebook processor recognises."""
    for name in shared_constants.RESERVED_CELL_NAMES:
        assert any(re.match(pattern, name) for pattern in constants.TAGS_LANGUAGE)


def test_default_base_image_comes_from_the_shared_file():
    assert pipeline.DEFAULT_BASE_IMAGE == shared_constants.DEFAULT_BASE_IMAGE


def test_every_shared_tag_prefix_has_a_tag_pattern():
    """The panel writes every shared prefix, so the backend must accept each one."""
    for prefix in shared_constants.CELL_TAG_PREFIXES.values():
        assert any(
            pattern.startswith(f"^{re.escape(prefix)}") for pattern in constants.TAGS_LANGUAGE
        )


def test_notebook_path_key_comes_from_the_shared_file():
    assert constants.NOTEBOOK_PATH == shared_constants.NOTEBOOK_PATH_KEY
