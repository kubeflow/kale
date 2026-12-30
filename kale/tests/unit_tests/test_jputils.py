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

import io
import sys

import pytest
from testfixtures import mock

from kale.common import jputils as ju


def _output_display(data):
    # `data` must be a list
    return [{"output_type": "display_data", "data": data}]


@pytest.mark.parametrize(
    "outputs,target",
    [
        ([], ""),
        # ---
        (_output_display({"image/png": "bytes"}), ju.IMAGE_HTML_TEMPLATE.format("", "bytes")),
        # ---
        (_output_display({"text/html": "bytes"}), "bytes"),
        # ---
        (_output_display({"text/plain": "bytes"}), ju.TEXT_HTML_TEMPLATE.format("bytes")),
        # ---
        (
            _output_display({"application/javascript": "bytes"}),
            ju.JAVASCRIPT_HTML_TEMPLATE.format("bytes"),
        ),
    ],
)
def test_generate_html_output(outputs, target):
    """Tests html artifact generation from cell outputs."""
    assert target == ju.generate_html_output(outputs)


@mock.patch("kale.common.jputils.process_outputs", new=lambda x: x)
def test_run_code():
    """Test that Python code runs inside a jupyter kernel successfully."""
    # test standard code
    code = ("a = 3\nprint(a)",)
    ju.run_code(code)

    # test magic command
    code = ("%%time\nprint('Some dull code')",)
    ju.run_code(code)


def test_run_code_captures_stdout_and_stderr(capsys):
    """Test that stdout and stderr from executed code reach the caller."""
    code = (
        "print('stdout-marker')",
        "import sys\nprint('stderr-marker', file=sys.stderr)",
    )

    ju.run_code(code)

    captured = capsys.readouterr()
    assert "stdout-marker" in captured.out
    assert "stderr-marker" in captured.err


def test_run_code_streams_stdout_and_stderr_while_cell_is_running(monkeypatch, tmp_path):
    """Both streams must reach the caller before the running cell can finish."""
    release = tmp_path / "release-cell"
    flushed = set()
    stdout_marker = "live-stdout-marker"
    stderr_marker = "live-stderr-marker"

    class ObservedStream(io.StringIO):
        def __init__(self, marker):
            super().__init__()
            self.marker = marker

        def flush(self):
            super().flush()
            if self.marker in self.getvalue():
                flushed.add(self.marker)
                if flushed == {stdout_marker, stderr_marker}:
                    release.touch()

    stdout = ObservedStream(stdout_marker)
    stderr = ObservedStream(stderr_marker)
    # The kernel cannot finish this cell until the caller has seen and flushed
    # both messages. A deadline turns deferred forwarding into a test failure.
    code = f"""
import sys
import time
from pathlib import Path

print({stdout_marker!r}, flush=True)
print({stderr_marker!r}, file=sys.stderr, flush=True)
deadline = time.monotonic() + 20
while not Path({str(release)!r}).exists():
    if time.monotonic() >= deadline:
        raise TimeoutError("The caller did not receive both streams while the cell ran")
    time.sleep(0.05)
"""
    with monkeypatch.context() as m:
        m.setattr(sys, "stdout", stdout)
        m.setattr(sys, "stderr", stderr)
        ju.run_code((code,))

    assert flushed == {stdout_marker, stderr_marker}


def test_run_code_stops_after_first_error(tmp_path):
    """Test that execution stops when a code cell raises an exception."""
    marker = tmp_path / "ran_after_error"

    code = (
        "raise ValueError('boom')",
        f"open({str(marker)!r}, 'w').close()",
    )

    with pytest.raises(SystemExit) as exc_info:
        ju.run_code(code)

    assert exc_info.value.code == -1
    assert not marker.exists()


def test_run_code_exits_when_cell_error_has_no_stored_output(monkeypatch):
    """A failed execution reply is an error even without notebook output."""

    def fail_without_output(self, notebook, resources):
        assert not notebook.cells[0].outputs
        raise ju.CellExecutionError("execution failed", "ValueError", "boom")

    monkeypatch.setattr(ju.StreamingExecutePreprocessor, "preprocess", fail_without_output)

    with pytest.raises(SystemExit) as exc_info:
        ju.run_code(("pass",))

    assert exc_info.value.code == -1


@pytest.mark.parametrize("cell_fails", [False, True])
def test_run_code_shuts_down_kernel(monkeypatch, cell_fails):
    """The kernel owned by the preprocessor shuts down on both paths."""
    managers = []

    class RecordingPreprocessor(ju.StreamingExecutePreprocessor):
        def create_kernel_manager(self):
            manager = super().create_kernel_manager()
            managers.append(manager)
            return manager

    monkeypatch.setattr(ju, "StreamingExecutePreprocessor", RecordingPreprocessor)

    if cell_fails:
        with pytest.raises(SystemExit) as exc_info:
            ju.run_code(("raise ValueError('boom')",))
        assert exc_info.value.code == -1
    else:
        ju.run_code(("print('ok')",))

    assert len(managers) == 1
    assert not managers[0].has_kernel
