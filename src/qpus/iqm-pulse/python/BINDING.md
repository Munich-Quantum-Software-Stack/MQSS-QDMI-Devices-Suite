# Operator-supplied station binding

<!-- Author: Jorge Echavarria -->

The device never accepts a binding path, URL, token, or credentials from the submitted QIR job. Its
trusted local deployment controls which binding module is loaded. A module is intentionally not
provided for the real station.

Implement `approve_and_bind(params: dict, shots: int)` returning
`(pulla, binding, settings, context)`. The supplied parameters have already passed LLVM verification
and restricted whole-template recognition, but that is not physical validation. The operator must
independently authorize **every** parameter, qubit/channel binding, shot count, and readout policy.
Use a fresh authorized station session; obtain credentials from an approved local credential
provider, not an environment variable inherited by the worker.

Use the Pulla workflow confirmed on 4.6.0: construct Pulla with an authorized station URL/token; use
`get_standard_compiler()` with a known calibrated one-qubit drive+measure reference; compile and
call `compiler.build_settings(context, shots=shots)`. Convert the current calibrated physical
drive/readout channel properties and approved native classified readout trigger into the
`translator.Binding` dataclass. Confirm that the absolute QIR frequencies map to those channels, the
Gaussian width and normalized amplitude convention match, and the readout response is the one
requested by this job (including acquisition timing, binary classification, and pulse envelope).
`context["readout_mappings"]` must resolve exactly one logical result `r0`; preserve station
settings and options. Return the actual Pulla instance. Reject anything that is unverified or
outside the explicit allowed set. Do not copy the synthetic binding into production.

The current adapter only accepts the one-Gaussian+readout case in live mode. The old SDK API has
been exercised offline; the current Euro-Q-Exa upgrade and live binding must be tested separately
with permission. Record station software/package versions, approved non-secret parameters, real job
ID, and counts. Do not commit credentials, station settings, or calibration data.
