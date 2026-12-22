# IQM Pulse QDMI device — GTC 2027 prototype
<!-- Author: Jorge Echavarria -->

The selectable `iqm-pulse` module is separate from the LRZ MQSS proxy and
IQM's existing gate-level device; no vendor source is forked or replaced.
It targets the first GTC 2027 milestone: execute a restricted draft QIR Pulse
job on an IQM system via Pulla. This is a draft PR for collaborative review.

## Build and rehearse
Use Python 3.12 and the packages pinned in `python/requirements.txt` (the
IQM software 4.6.0 SDK set reported to have worked at LRZ before the upgrade).

```sh
python3.12 -m venv .venv-iqm-pulse
.venv-iqm-pulse/bin/pip install -r src/datacenters/iqm-pulse/python/requirements.txt
cmake -S . -B build-pulse -DBUILD_MODULE=iqm-pulse -DBUILD_BACKEND_TESTS=ON \
  -DPython3_EXECUTABLE="$PWD/.venv-iqm-pulse/bin/python"
cmake --build build-pulse --parallel 2
ctest --test-dir build-pulse -L pulse --output-on-failure
```

This tests real native SDK playlist construction, serialization, Pulla
submission/result handling against a fake transport, and the actual
`IQMPULSE_QDMI_*` ABI. All measurement bits are synthetic; no hardware
or credentials are used. QDMI v1.3.2 `CUSTOM1` is a private experimental
format (NUL-terminated or raw UTF-8 LLVM text); do not conflate it with
QDMI QIR Base or use the same value with another device. The pulse
profile is an evolving QIR Alliance draft, not a standardized ABI.

The device is blocking, single-program and bounded (64 KiB, 1–4096 shots,
120-second worker timeout); no concurrent operations on a single handle,
remote cancellation, scheduling, physical topology, or production
authentication are implemented. Session setup is operator-controlled:
`IQMPULSE_PYTHON` and `IQMPULSE_WORKER` are absolute paths.
Set `IQMPULSE_MODE=offline` deliberately for rehearsal. The native
device name and returned IDs distinguish synthetic jobs.

## Live acceptance gate (Ivan / LRZ)

Do not configure the offline plugin as a physical Euro-Q-Exa device.
Only an authorized LRZ operator may set `IQMPULSE_MODE=live` and
`IQMPULSE_BINDING` to an absolute, trusted local Python file implementing
`approve_and_bind(params, shots)`. See [binding contract](python/BINDING.md).
That function must validate the current station software, calibration,
allowed pulse parameters, return mapping, and shot count, and construct
an authorized Pulla client and current native readout/settings.
The worker uses the real `Pulla.submit_playlist` API and returns actual
classified binary shots only on successful completion. Failed/ambiguous
transport is not retried; a timed-out job may still be running remotely.
The provider is deliberately not shipped with fabricated LRZ parameters.
Live mode is an unvalidated candidate, not passed hardware acceptance.

Offline support covers readout-only, one or two identical Gaussian drives,
an optional intervening delay and/or +π/2 logical frame shift, plus a corrected
carrier. For the extended profile, native readout-only IR has no Gaussian
metadata. The test binary accepts `--once` to validate one successful job
and emit submit/lifecycle timing (including the worker process and mock SDK).
No real QPU latency is measured. Live acceptance remains **single-drive only**.

The fixture directory includes a README for each .ll file; all use
synthetic calibration and are **not certified Euro-Q-Exa compliant**.
The official working-stream / device format, profile version, and
actual station-approved example must be reviewed before deployment.
