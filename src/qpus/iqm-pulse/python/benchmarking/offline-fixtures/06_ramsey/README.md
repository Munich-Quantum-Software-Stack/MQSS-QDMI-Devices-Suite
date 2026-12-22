<!-- Author: Jorge Echavarria -->

# Ramsey-type sequence

Two pulses separated by 16 ns with a pi/2 shift of the second pulse. This is not a calibrated Ramsey
experiment.

## Expected offline behavior

IQPulse, Wait, IQPulse; second phase pi/2; readout after 80 ns.

## Safety and scope

The waveform parameters, carrier frequencies, channel names, acquisition trigger and integration
weights are synthetic and are not Euro-Q-Exa calibration data. This fixture is for software
regression tests only. Do not submit to hardware. The test worker returns a deterministic dummy bit
pattern, not simulated or measured qubit populations.

Specification: draft QIR Pulse commit `5e81fde111f4948a1738735d42b6c6f0baed68d0`.
