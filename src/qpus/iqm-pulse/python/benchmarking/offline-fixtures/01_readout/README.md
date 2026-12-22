<!-- Author: Jorge Echavarria -->

# Reference readout

No drive pulses; one classified readout from a synthetic trigger.

## Expected offline behavior

No drive channel; one ReadoutTrigger.

## Safety and scope

The waveform parameters, carrier frequencies, channel names, acquisition trigger and integration
weights are synthetic and are not Euro-Q-Exa calibration data. This fixture is for software
regression tests only. Do not submit to hardware. The test worker returns a deterministic dummy bit
pattern, not simulated or measured qubit populations.

Specification: draft QIR Pulse commit `5e81fde111f4948a1738735d42b6c6f0baed68d0`.
