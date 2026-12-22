# Author: Jorge Echavarria
import math
import pytest
from dataclasses import replace
from generate import CASES, render
from translator import FIXTURE, lower, synthetic_binding, parse
from iqm.models.playlist.instructions import IQPulse, Wait, ReadoutTrigger

@pytest.mark.parametrize('case',CASES)
def test_benchmarks(case):
    b=synthetic_binding(); n,delayed,shifted=CASES[case]
    box,playlist,metrics,proto=lower(render(FIXTURE,case),b)
    view=playlist.view()[0]; drive=view.get(b.drive,[]); readout=view[b.readout]
    pulses=[i for i in drive if isinstance(i,IQPulse)]
    assert len(pulses)==n
    assert all(p.scale_i==.1 for p in pulses)
    assert len([i for i in drive if isinstance(i,Wait)])==delayed
    if n==2: assert pulses[1].phase==pytest.approx(math.pi/2 if shifted else 0)
    assert isinstance(readout[-1],ReadoutTrigger)
    assert readout[-1].acquisitions[0].label=='offline_qubit__r0'
    assert metrics.integration_occurrences=={'offline_qubit__r0':[1]}
    assert len(proto.SerializeToString())>0
    instructions=playlist.view(kind='instructions')[0]
    assert sum(i.duration_samples for i in instructions.get(b.drive,[]))==sum(i.duration_samples for i in instructions[b.readout][:-1])

@pytest.mark.parametrize('amp',[.1,.2])
def test_amplitude(amp):
    b=synthetic_binding()
    _,p,_,_=lower(render(dict(FIXTURE,amplitude=amp),'02_single_pulse'),b)
    assert p.view()[0][b.drive][0].scale_i==amp

@pytest.mark.parametrize('changes',[dict(amplitude=.3),dict(duration_s=33e-9),dict(drive_hz=5.1e9),dict(acquire_s=1e-6),dict(readout_hz=7.1e9),dict(delay_s=8e-9)])
def test_reject(changes):
    with pytest.raises(ValueError): lower(render(dict(FIXTURE,**changes),'06_ramsey'),synthetic_binding())

def test_unknown_program_rejected():
    source=render(FIXTURE,'02_single_pulse').replace('ret i64 0','ret i64 1')
    with pytest.raises(ValueError): lower(source,synthetic_binding())

def test_missing_readout_rejected():
    b=synthetic_binding()
    with pytest.raises(ValueError): lower(render(FIXTURE,'02_single_pulse'),replace(b,readout_instruction=replace(b.readout_instruction,acquisitions=())))

@pytest.mark.parametrize('case',CASES)
def test_committed_fixture(case):
    from pathlib import Path
    source=(Path(__file__).parent/'benchmarking'/'offline-fixtures'/case/'job.ll').read_text()
    name,_=parse(source)
    assert name==case
    lower(source,synthetic_binding())


def test_native_empty_waveform_readout():
    """Native readout-only IR has no drive waveform and no drive channel."""
    params = dict(FIXTURE, amplitude=0., sigma_s=0., duration_s=0.)
    source = render(params, "01_readout", empty_waveforms=True)
    name, parsed = parse(source)
    assert name == "01_readout" and parsed["amplitude"] == 0.
    binding = synthetic_binding()
    _, playlist, _, _ = lower(source, binding)
    assert binding.drive not in playlist.view()[0]
    # The empty table cannot be reused for a play operation.
    invalid = source.replace("  call void (i64, ...)", "  call void @__quantum__qis__pulse__play__body(ptr null, ptr null)\n  call void (i64, ...)")
    with pytest.raises(ValueError):
        parse(invalid)
