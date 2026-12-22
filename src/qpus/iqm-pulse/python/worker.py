# Author: Jorge Echavarria
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Restricted QIR Pulse -> IQM Pulla 12.0.4. No live fallback to mock results."""
import argparse
import importlib.util
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
import uuid
from time import perf_counter_ns
import numpy as np
from exa.common.data.setting_node import SettingNode
from iqm.cpc.interface.compiler import HeraldingMode
from iqm.iqm_server_client.models import JobData, JobStatus
from iqm.pulla.pulla import Pulla
from translator import lower, parse, synthetic_binding


def submit(pulla, playlist, settings, context, shots):
    """Use the actual Pulla API and require exactly one binary result per shot."""
    job = pulla.submit_playlist(playlist, settings, context=context)
    if job.wait_for_completion(timeout_secs=90) != JobStatus.COMPLETED:
        raise RuntimeError("Pulla job did not complete")
    data = job.result()
    if len(data) != 1 or set(data[0]) != {"r0"}:
        raise ValueError("unexpected acquisition mapping")
    values = np.asarray(data[0]["r0"])
    if values.shape != (shots, 1) or not np.isin(values, [0, 1]).all():
        raise ValueError("unexpected classified shot dimensions or values")
    return str(job.job_id), "".join(str(int(v)) for v in values[:, 0])


def offline(source, shots, *, timings=None):
    """Exercise real playlist building/serialization and Pulla submission on a mock."""
    start = perf_counter_ns()
    binding = synthetic_binding()
    _, playlist, _, payload = lower(source, binding)
    lowered = perf_counter_ns()
    if not payload:
        raise ValueError("missing serialized playlist")
    key = binding.readout_instruction.acquisitions[0].label
    ident = uuid.uuid4()
    client = Mock(spec=["get_duts", "submit_sweep", "get_job", "get_job_artifact_sweep_results", "_wait_job_completion"])
    client.get_duts.return_value = [SimpleNamespace(label="synthetic-only")]
    client.submit_sweep.return_value = JobData(id=ident, status=JobStatus.WAITING)
    client.get_job.return_value = JobData(id=ident, status=JobStatus.COMPLETED)
    client._wait_job_completion.return_value = client.get_job.return_value
    client.get_job_artifact_sweep_results.return_value = {key: [np.arange(shots) % 2]}
    pulla = Pulla.__new__(Pulla)
    pulla._iqm_server_client = client
    pulla._component_channels = {binding.component: {"drive": binding.drive, "readout": binding.readout}}
    context = {"readout_mappings": [{"r0": (key,)}],
               "options": SimpleNamespace(heralding_mode=HeraldingMode.NONE)}
    _, result = submit(pulla, playlist, SettingNode(""), context, shots)
    if timings is not None:
        # Includes real SDK validation/wire roundtrip and real Pulla API, mock server only.
        timings.update(playlist_lower_ns=lowered-start, mock_pulla_ns=perf_counter_ns()-lowered)
    return "offline", "offline-" + ident.hex, result


def live(source, shots, path):
    """Use a locally reviewed station binding; source cannot select the loader."""
    spec = importlib.util.spec_from_file_location("approved_station", path)
    if spec is None or spec.loader is None:
        raise ValueError("missing approved binding")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    # Loader owns authentication and current calibration. It verifies exact accepted
    # program parameters, shots, reference readout, frame convention, and settings.
    case, params = parse(source)
    if case != "02_single_pulse":
        raise ValueError("live prototype supports a single Gaussian and readout only")
    pulla, binding, settings, context = module.approve_and_bind(params.copy(), shots)
    if not isinstance(pulla, Pulla) or binding.component.startswith(("offline", "synthetic")):
        raise ValueError("live mode requires an actual, authorized Pulla binding")
    _, playlist, _, _ = lower(source, binding)
    # No retry or fake result. A transport failure may require operator reconciliation.
    ident, result = submit(pulla, playlist, settings, context, shots)
    uuid.UUID(ident)
    return "live", ident, result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--shots", type=int, required=True)
    parser.add_argument("--binding", type=Path)
    args = parser.parse_args()
    with args.input.open("rb") as stream:
        raw = stream.read(65537)
    if len(raw) > 65536 or not 1 <= args.shots <= 4096:
        raise ValueError("invalid bounded job")
    source = raw.decode("utf-8")
    response = live(source, args.shots, args.binding) if args.binding else offline(source, args.shots)
    # The parent validates a simple bounded response protocol, distinct from QIR.
    args.output.write_text("\n".join(response) + "\n", encoding="ascii")


if __name__ == "__main__":
    main()
