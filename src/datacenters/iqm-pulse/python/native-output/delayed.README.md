# Delayed pair
<!-- Author: Jorge Echavarria -->

`job.ll` is QIR Pulse emitted by the actual combined MQSS native compiler
through the QRM&CI API. The source is in the coordinated GTC27 benchmark suite. Two 32 ns identical Gaussians separated by 16 ns; readout at 80 ns.

**Expected independent check:** A native Wait of 32 samples at the reference clock.

All Gaussians have 8 ns sigma and amplitude 0.1 unless otherwise indicated.
The reference model uses a 2 GHz clock, 5 GHz drive, 7 GHz readout,
and synthetic classified acquisition. **Not certified Euro-Q-Exa compliant.**
Only execute with the offline worker and mock transport. A physical test
requires approved current station parameters, authorization, a reviewed
profile/phase convention, and a real Pulla binding.
