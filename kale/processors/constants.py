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

"""Constants used when processing a notebook into a pipeline.

Grouped by what each string actually *is*, since they are not
interchangeable: keys read from the notebook JSON, the cell tag language,
the keys of the parsed-tag dictionary shared between
``parse_cell_metadata`` and ``parse_notebook``, names of
:class:`~kale.step.Step` attributes looked up dynamically, and code
templates / type maps.
"""

import re

from kale import shared_constants
from kale.config import validators


def _regex_body(pattern: str) -> str:
    """Strip the `^`/`$` anchors so a validator regex can be nested inside a larger one."""
    return pattern.removeprefix("^").removesuffix("$")


# --------------------------------------------------------------------------
# Notebook JSON keys and the cell tag language
# --------------------------------------------------------------------------

# fixme: Change the name of this key to `kale_metadata`
KALE_NB_METADATA_KEY = shared_constants.NB_METADATA_KEY

# Separator between a tag's parts, e.g. `limit:nvidia.com/gpu:2`.
TAG_SEPARATOR = shared_constants.TAG_SEPARATOR

# Reserved cell names. Each one is a tag on its own, e.g. `skip`.
SKIP_CELL = shared_constants.RESERVED_CELL_NAME["skip"]
IMPORTS_CELL = shared_constants.RESERVED_CELL_NAME["imports"]
FUNCTIONS_CELL = shared_constants.RESERVED_CELL_NAME["functions"]
PIPELINE_PARAMETERS_CELL = shared_constants.RESERVED_CELL_NAME["pipeline_parameters"]
PIPELINE_METRICS_CELL = shared_constants.RESERVED_CELL_NAME["pipeline_metrics"]


def _conf_type(prefix: str) -> str:
    """The name of a parameterized tag, i.e. its prefix without the separator."""
    return prefix.removesuffix(TAG_SEPARATOR)


# Names of the parameterized tags: the first `:`-separated part of the tag.
# The panel writes these, so they come from the shared constants.
STEP_CONF_TYPE = _conf_type(shared_constants.CELL_TAG_PREFIXES["step"])
PREV_CONF_TYPE = _conf_type(shared_constants.CELL_TAG_PREFIXES["prev"])
LIMIT_CONF_TYPE = _conf_type(shared_constants.CELL_TAG_PREFIXES["limit"])
SECRET_CONF_TYPE = _conf_type(shared_constants.CELL_TAG_PREFIXES["secret"])
IMAGE_CONF_TYPE = _conf_type(shared_constants.CELL_TAG_PREFIXES["image"])
CACHE_CONF_TYPE = _conf_type(shared_constants.CELL_TAG_PREFIXES["cache"])
REPORT_CONF_TYPE = _conf_type(shared_constants.CELL_TAG_PREFIXES["report"])
NOTEBOOK_CONF_TYPE = _conf_type(shared_constants.CELL_TAG_PREFIXES["notebook"])
# The panel never writes these two on a cell, so only the backend names them.
ANNOTATION_CONF_TYPE = "annotation"
LABEL_CONF_TYPE = "label"


def _reserved_tag(name: str) -> str:
    return rf"^{re.escape(name)}$"


def _prefixed_tag(conf_type: str, rest: str) -> str:
    return rf"^{re.escape(conf_type + TAG_SEPARATOR)}{rest}$"


_STEP_NAME = shared_constants.STEP_NAME_PATTERN

SKIP_TAG = _reserved_tag(SKIP_CELL)
IMPORT_TAG = _reserved_tag(IMPORTS_CELL)
FUNCTIONS_TAG = _reserved_tag(FUNCTIONS_CELL)
PREV_TAG = _prefixed_tag(PREV_CONF_TYPE, _STEP_NAME)
# A `step:` tag with no name yet is valid: the user is still typing it.
STEP_TAG = _prefixed_tag(STEP_CONF_TYPE, f"({_STEP_NAME})?")
# A `notebook:<name>` cell references another notebook as a sub-pipeline. The
# referenced path is carried in the cell metadata (`notebook_path`), not the tag.
NOTEBOOK_TAG = _prefixed_tag(NOTEBOOK_CONF_TYPE, f"({_STEP_NAME})?")
PIPELINE_PARAMETERS_TAG = _reserved_tag(PIPELINE_PARAMETERS_CELL)
PIPELINE_METRICS_TAG = _reserved_tag(PIPELINE_METRICS_CELL)
# Annotations map to actual pod annotations that can be set via KFP SDK
_segment = "[a-zA-Z0-9]+([a-zA-Z0-9-_.]*[a-zA-Z0-9])?"
K8S_ANNOTATION_KEY = f"{_segment}([/]{_segment})?"
ANNOTATION_TAG = _prefixed_tag(ANNOTATION_CONF_TYPE, f"{K8S_ANNOTATION_KEY}:(.*)")
LABEL_TAG = _prefixed_tag(LABEL_CONF_TYPE, f"{K8S_ANNOTATION_KEY}:(.*)")
# Limits map to K8s limits, like CPU, Mem, GPU, ...
# E.g.: limit:nvidia.com/gpu:2
LIMITS_TAG = _prefixed_tag(LIMIT_CONF_TYPE, r"([_a-z-\.\/]+):([_a-zA-Z0-9\.]+)")
# Secrets map a K8s Secret's key to an env var, injected via
# kfp.kubernetes.use_secret_as_env. Built from the same validators applied to
# StepConfig.secrets (see K8sSecretsValidator) so the two can't drift apart.
# E.g.: secret:db-credentials:password:DB_PASSWORD
SECRET_TAG = _prefixed_tag(
    SECRET_CONF_TYPE,
    rf"({_regex_body(validators.K8sSecretNameValidator.regex)}):"
    rf"({_regex_body(validators.K8sSecretKeyValidator.regex)}):"
    rf"({_regex_body(validators.EnvVarNameValidator.regex)})",
)
# Image tag for per-step Base image selection
# E.g.: image:python:3.11-slim
IMAGE_TAG = _prefixed_tag(IMAGE_CONF_TYPE, "(.+)")
# Cache tag for per-step caching control
# E.g.: cache:enabled or cache:disabled
CACHE_ENABLED = shared_constants.TAG_ENABLED_VALUE
CACHE_DISABLED = shared_constants.TAG_DISABLED_VALUE
CACHE_TAG = _prefixed_tag(CACHE_CONF_TYPE, f"({CACHE_ENABLED}|{CACHE_DISABLED})")
# Report tag for per-step HTML report generation control
# E.g.: report:enabled or report:disabled
REPORT_ENABLED = shared_constants.TAG_ENABLED_VALUE
REPORT_DISABLED = shared_constants.TAG_DISABLED_VALUE
REPORT_TAG = _prefixed_tag(REPORT_CONF_TYPE, f"({REPORT_ENABLED}|{REPORT_DISABLED})")

# Cells whose tag is the whole tag: no `:` and nothing after it. Each of them
# decides what happens to the cell on its own.
RESERVED_CELLS = shared_constants.RESERVED_CELL_NAMES

TAGS_LANGUAGE = [
    SKIP_TAG,
    IMPORT_TAG,
    FUNCTIONS_TAG,
    PREV_TAG,
    STEP_TAG,
    NOTEBOOK_TAG,
    PIPELINE_PARAMETERS_TAG,
    PIPELINE_METRICS_TAG,
    ANNOTATION_TAG,
    LABEL_TAG,
    LIMITS_TAG,
    SECRET_TAG,
    IMAGE_TAG,
    CACHE_TAG,
    REPORT_TAG,
]
# These tags are applied to every step of the pipeline
STEPS_DEFAULTS_LANGUAGE = [
    ANNOTATION_TAG,
    LABEL_TAG,
    LIMITS_TAG,
    SECRET_TAG,
    IMAGE_TAG,
    CACHE_TAG,
    REPORT_TAG,
]


METRICS_TEMPLATE = """\
from kale.common import kfputils as _kale_kfputils
_kale_kfp_metrics = {
%s
}
_kale_kfputils.generate_mlpipeline_metrics(_kale_kfp_metrics)\
"""

KFP_ARTIFACT_TYPE_MAP = {
    "model": "Model",  # if "model" in var_name.lower()-> kfp.dsl.Model
    "dataset": "Dataset",  # if "dataset" in var_name.lower()-> kfp.dsl.Dataset
    "data": "Dataset",  # if "data" in var_name.lower()-> kfp.dsl.Dataset
    "metrics": "Metrics",  # if "metrics" in var_name.lower()-> kfp.dsl.Metrics
    "classification": "ClassificationMetrics",
    r"a-zA-Z0-9_": "Artifact",  # default for any other variable
}


# Cell-level metadata key holding the list of Kale tags.
CELL_METADATA_TAGS = "tags"

# `cell_type` value for cells Kale can turn into pipeline code.
CELL_TYPE_CODE = "code"


# --------------------------------------------------------------------------
# Parsed-tag dictionary keys
#
# `parse_cell_metadata` produces this dict and `parse_notebook` consumes it,
# so both sides must agree on every key.
# --------------------------------------------------------------------------

STEP_NAMES = "step_names"
PREV_STEPS = "prev_steps"
NOTEBOOK_NAMES = "notebook_names"
# Carried from the referencing cell's metadata into the parsed tags under
# the same name, so it serves both.
NOTEBOOK_PATH = shared_constants.NOTEBOOK_PATH_KEY
ANNOTATIONS = "annotations"
LABELS = "labels"
LIMITS = "limits"
SECRETS = "secrets"
BASE_IMAGE = "base_image"
ENABLE_CACHING = "enable_caching"
GENERATE_HTML_REPORT = "generate_html_report"

# Field name of the pipeline-level defaults on `NotebookConfig`.
STEPS_DEFAULTS = "steps_defaults"


# --------------------------------------------------------------------------
# Dynamically accessed Step attributes
#
# Looked up with getattr/hasattr, so a typo silently degrades to None
# instead of raising.
# --------------------------------------------------------------------------

FNS_FREE_VARIABLES = "fns_free_variables"
PARAMETERS = "parameters"


# --------------------------------------------------------------------------
# Default inferred types
# --------------------------------------------------------------------------

DEFAULT_VARIABLE_TYPE = "str"
DEFAULT_ARTIFACT_TYPE = "Artifact"
