<!-- Author: Jorge Echavarria -->

# Benchmarking

`offline-fixtures/` contains six QIR Pulse `.ll` programs, each with its own README. These use
deliberately synthetic channel data. They are NOT Euro-Q-Exa jobs, and the worker cannot submit them
to hardware. They exist to regress the software implementation before obtaining authorized
calibration and an approved Pulla reference run.

A hardware benchmark suite must be generated from the actual Euro-Q-Exa channel properties, approved
drive waveform and classified readout calibration, with the station-specific execution settings. No
such data were supplied. Do not copy these fixtures into a production benchmark directory or label
them hardware-compliant.
