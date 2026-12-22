# Author: Jorge Echavarria
from pathlib import Path
import pytest
from translator import canonical, parse, lower, synthetic_binding
ROOT=Path(__file__).parent
def test_new_native_normalized():
    s=(ROOT/'native-output/amp_0.1.ll').read_text()
    case,p=parse(s)
    assert case=='02_single_pulse' and p['amplitude']==.1
    assert canonical(s)==canonical(s.replace('source_filename = "LLVMDialectModule"','source_filename = "different-provenance"'))
@pytest.mark.parametrize('old,new',[
    ('ret i64 0','ret i64 1'),
    ('ptr inttoptr (i64 1 to ptr)','ptr inttoptr (i64 3 to ptr)'),
    ('"pulse_profile"','"base_profile"'),
    ('!qir.pulse.frames','!different.frames'),
])
def test_new_native_ir_mutation_rejected(old,new):
    s=(ROOT/'native-output/amp_0.1.ll').read_text()
    assert old in s
    with pytest.raises(ValueError):
        lower(s.replace(old,new),synthetic_binding())


@pytest.mark.parametrize("filename, expected, amp", [
    ("amp_0.1", "02_single_pulse", .1),
    ("amp_0.2", "02_single_pulse", .2),
    ("corrected", "02_single_pulse", .1),
    ("readout", "01_readout", 0.),
    ("pair", "03_two_pulses", .1),
    ("delayed", "04_delayed_pair", .1),
    ("shifted", "05_phase_shifted_pair", .1),
    ("ramsey", "06_ramsey", .1),
])
def test_native_compiler_outputs(filename, expected, amp):
    """Regression over actual QRM native exports, not generated templates."""
    from worker import offline
    source = (ROOT / "native-output" / (filename + ".ll")).read_text()
    case, params = parse(source)
    assert case == expected and params["amplitude"] == amp
    assert offline(source, 4)[2] == "0101"
