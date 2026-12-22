# Frequency correction
<!-- Author: Jorge Echavarria -->

`job.ll` is QIR Pulse emitted by the actual combined MQSS native compiler
through the QRM&CI API. The source is in the coordinated GTC27 benchmark suite. 5.1 GHz input carrier corrected to 5.0 GHz, 32 ns drive, then 2 µs readout.

**Expected independent check:** Uncorrected QIR must fail binding validation.

All Gaussians have 8 ns sigma and amplitude 0.1 unless otherwise indicated.
The reference model uses a 2 GHz clock, 5 GHz drive, 7 GHz readout,
and synthetic classified acquisition. **Not certified Euro-Q-Exa compliant.**
Only execute with the offline worker and mock transport. A physical test
requires approved current station parameters, authorization, a reviewed
profile/phase convention, and a real Pulla binding.
