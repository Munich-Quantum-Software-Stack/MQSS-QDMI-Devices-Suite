# Author: Jorge Echavarria
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Test worker result boundaries and live-mode refusal without station access."""
from pathlib import Path
from unittest.mock import Mock

import pytest
from iqm.iqm_server_client.models import JobStatus

from worker import live, offline, submit

SOURCE = (Path(__file__).parent / "native-output" / "amp_0.1.ll").read_text()


def test_offline_real_sdk():
    mode, ident, bits = offline(SOURCE, 4)
    assert mode == "offline"
    assert ident.startswith("offline-")
    assert bits == "0101"


def test_failed_job_does_not_read_results():
    pulla = Mock()
    job = pulla.submit_playlist.return_value
    job.wait_for_completion.return_value = JobStatus.FAILED
    with pytest.raises(RuntimeError):
        submit(pulla, None, None, None, 4)
    job.result.assert_not_called()


@pytest.mark.parametrize("data", [[{"r0": [[0], [1], [2], [0]]}], [{"r0": [[0], [1]]}], [{"wrong": [[0], [1], [0], [1]]}]])
def test_bad_result_rejected(data):
    pulla = Mock()
    job = pulla.submit_playlist.return_value
    job.wait_for_completion.return_value = JobStatus.COMPLETED
    job.result.return_value = data
    with pytest.raises(ValueError):
        submit(pulla, None, None, None, 4)


def test_live_binding_refusal_no_mock_fallback(tmp_path):
    binding = tmp_path / "approved.py"
    # This represents an operator refusing the current calibration; no connection.
    binding.write_text("def approve_and_bind(params, shots):\n    raise PermissionError('unapproved binding')\n")
    with pytest.raises(PermissionError):
        live(SOURCE, 4, binding)
