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

from unittest import mock

import pytest
import requests.exceptions
import urllib3.exceptions

from kale.rpc import kfp, run, utils
from kale.rpc.errors import Code, RPCServiceUnavailableError
from kale.rpc.log import KALE_LOG_FILE
from kale.rpc.run import KaleRPCRequest

FRIENDLY_DETAILS = (
    "KFP is not reachable. You can still compile notebooks, but you cannot "
    f"upload or run pipelines. You can find more information under {KALE_LOG_FILE}"
)


@pytest.fixture
def _rpc_request():
    return KaleRPCRequest()


def _max_retry_error():
    pool = urllib3.connectionpool.HTTPConnectionPool(host="localhost", port=55555)
    return urllib3.exceptions.MaxRetryError(
        pool,
        "/apis/v2beta1/healthz",
        reason=Exception("Failed to establish a new connection: [Errno 111] Connection refused"),
    )


def _requests_connection_error():
    return requests.exceptions.ConnectionError("Connection refused")


@pytest.mark.parametrize("make_error", [_max_retry_error, _requests_connection_error])
@pytest.mark.parametrize(
    "call",
    [
        pytest.param(lambda req: kfp.get_run(req, "run-id"), id="get_run"),
        pytest.param(lambda req: kfp.get_experiment(req, "exp"), id="get_experiment"),
        pytest.param(lambda req: kfp.create_experiment(req, "exp"), id="create_experiment"),
        pytest.param(kfp.get_ui_host, id="get_ui_host"),
    ],
)
def test_kfp_unreachable_while_building_client(_rpc_request, call, make_error):
    """With the default `kubeflow` namespace, `kfp.Client()` calls healthz and fails."""
    with (
        mock.patch("kale.rpc.kfp._get_client", side_effect=make_error()),
        pytest.raises(RPCServiceUnavailableError) as exc_info,
    ):
        call(_rpc_request)

    err = exc_info.value
    assert err.message == "KFP is not reachable."
    assert err.details == FRIENDLY_DETAILS
    assert err.trans_id == _rpc_request.trans_id
    assert isinstance(err.__cause__, type(make_error()))


@pytest.mark.parametrize(
    ("client_method", "call"),
    [
        pytest.param("get_run", lambda req: kfp.get_run(req, "run-id"), id="get_run"),
        pytest.param(
            "get_experiment", lambda req: kfp.get_experiment(req, "exp"), id="get_experiment"
        ),
    ],
)
def test_kfp_unreachable_on_api_call(_rpc_request, client_method, call):
    """With any other namespace the client builds fine and the API call fails."""
    client = mock.MagicMock()
    getattr(client, client_method).side_effect = _max_retry_error()
    with (
        mock.patch("kale.rpc.kfp._get_client", return_value=client),
        pytest.raises(RPCServiceUnavailableError),
    ):
        call(_rpc_request)


@pytest.mark.parametrize(
    ("kfputils_func", "call"),
    [
        pytest.param(
            "upload_pipeline",
            lambda req: kfp.upload_pipeline(req, "pipeline.yaml", {"pipeline_name": "p"}),
            id="upload_pipeline",
        ),
        pytest.param(
            "run_pipeline",
            lambda req: kfp.run_pipeline(req, {"experiment_name": "e"}, "pid", "vid", "p.yaml"),
            id="run_pipeline",
        ),
    ],
)
def test_upload_and_run_kfp_unreachable(_rpc_request, kfputils_func, call):
    with (
        mock.patch(f"kale.rpc.kfp.kfputils.{kfputils_func}", side_effect=_max_retry_error()),
        pytest.raises(RPCServiceUnavailableError),
    ):
        call(_rpc_request)


def test_create_experiment_kfp_unreachable_in_nested_lookup(_rpc_request):
    """The nested `get_experiment` must get the real request, not `None`.

    `get_experiment` is decorated and reads `request.trans_id`, so passing
    `None` would turn the connection error into an `AttributeError`.
    """
    with (
        mock.patch(
            "kale.rpc.kfp._get_client",
            side_effect=[mock.MagicMock(), _max_retry_error()],
        ),
        pytest.raises(RPCServiceUnavailableError),
    ):
        kfp.create_experiment(_rpc_request, "my-experiment")


def test_create_experiment_kfp_unreachable_on_create(_rpc_request):
    client = mock.MagicMock()
    client.get_experiment.side_effect = ValueError("No experiment is found with name my-experiment")
    client.create_experiment.side_effect = _max_retry_error()
    with (
        mock.patch("kale.rpc.kfp._get_client", return_value=client),
        pytest.raises(RPCServiceUnavailableError),
    ):
        kfp.create_experiment(_rpc_request, "my-experiment")


def test_unrelated_error_is_not_turned_into_service_unavailable(_rpc_request):
    with (
        mock.patch("kale.rpc.kfp._get_client", side_effect=ValueError("boom")),
        pytest.raises(ValueError, match="boom"),
    ):
        kfp.get_run(_rpc_request, "run-id")


def test_list_experiments_returns_empty_list_when_kfp_unreachable(_rpc_request):
    """Opening a notebook stays silent when KFP is down."""
    with mock.patch("kale.rpc.kfp._get_client", side_effect=_max_retry_error()):
        assert kfp.list_experiments(_rpc_request) == []


def test_ping_returns_false_when_kfp_unreachable(_rpc_request):
    with mock.patch("kale.rpc.kfp._get_client", side_effect=_max_retry_error()):
        assert kfp.ping(_rpc_request) is False


def test_rpc_run_returns_service_unavailable_to_the_panel():
    """Through the dispatcher the panel gets code 5 and the readable details."""
    with mock.patch("kale.rpc.kfp._get_client", side_effect=_max_retry_error()):
        response = run.run(
            "kfp.get_run",
            utils.serialize({"run_id": "run-id"}),
            utils.serialize({"nb_path": None}),
        )

    payload = utils.deserialize(response)
    assert payload["code"] == Code.SERVICE_UNAVAILABLE.value
    assert payload["err_cls"] == "serviceUnavailableError"
    assert payload["err_message"] == "KFP is not reachable."
    assert payload["err_details"] == FRIENDLY_DETAILS
