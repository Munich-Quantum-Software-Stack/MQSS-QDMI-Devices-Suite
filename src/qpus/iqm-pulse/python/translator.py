# Author: Jorge Echavarria
"""Restricted QIR Pulse draft -> IQM playlist. Offline only; no transport."""
from dataclasses import dataclass
from types import SimpleNamespace
import math
import re
import llvmlite.binding as llvm
from iqm.models.playlist.waveforms import Gaussian, Constant
from iqm.pulse.playlist.instructions import IQPulse, Wait, ReadoutTrigger, MultiplexedIQPulse, ThresholdStateDiscrimination
from iqm.pulse.playlist.channel import ChannelProperties, ProbeChannelProperties
from iqm.pulse.playlist.schedule import Schedule
from iqm.pulse.timebox import TimeBox
from iqm.pulse.builder import ScheduleBuilder
from iqm.station_control.client.serializers.playlist_serializers import pack_playlist, unpack_playlist
from generate import render, CASES

@dataclass(frozen=True)
class Binding:
    component: str
    drive: str
    readout: str
    drive_hz: float
    readout_hz: float
    drive_props: ChannelProperties
    readout_props: ProbeChannelProperties
    readout_instruction: ReadoutTrigger
    max_amplitude: float

# Synthetic local fixture, never a hardware calibration.
FIXTURE = dict(amplitude=0.1, sigma_s=8e-9, duration_s=32e-9,
               drive_hz=5e9, readout_hz=7e9, acquire_s=2e-6, delay_s=16e-9)

def synthetic_binding():
    """Create fixture-only channel properties and a synthetic classified readout."""
    rate = 2e9
    props = ChannelProperties(sample_rate=rate, instruction_duration_granularity=16,
                              instruction_duration_min=32, compatible_instructions=(IQPulse, Wait), is_iq=True)
    ro_props = ProbeChannelProperties(sample_rate=rate, instruction_duration_granularity=16,
                              instruction_duration_min=32, compatible_instructions=(ReadoutTrigger, Wait), is_iq=True,
                              center_frequency=7e9, integration_start_dead_time=0, integration_stop_dead_time=0)
    n = ro_props.duration_to_int_samples(FIXTURE['acquire_s'])
    probe = IQPulse(duration=n, wave_i=Constant(n_samples=n), wave_q=Constant(n_samples=n), scale_i=.05, scale_q=0.)
    weights = IQPulse(duration=n, wave_i=Constant(n_samples=n), wave_q=Constant(n_samples=n), scale_i=1., scale_q=0.)
    acquisition = ThresholdStateDiscrimination(label='offline_qubit__r0', delay_samples=0, implementation=None,
                                                weights=weights, threshold=0.)
    trigger = ReadoutTrigger(duration=n, probe_pulse=MultiplexedIQPulse(duration=n, entries=((probe,0),)),
                             acquisitions=(acquisition,))
    return Binding('offline_qubit','offline_drive','offline_readout',5e9,7e9,props,ro_props,trigger,.25)

def _get(source, pattern):
    """Read literal values from a normalized and subsequently matched template."""
    m = re.search(pattern, source, re.M)
    if m is None:
        raise ValueError('unsupported generated template metadata')
    import struct
    def double(x):
        if re.fullmatch(r'0x[0-9A-Fa-f]{16}',x):
            return struct.unpack('>d',bytes.fromhex(x[2:]))[0]
        return float(x)
    return tuple(double(x) for x in m.groups())

def canonical(source):
    """LLVM parses/validates and prints IR. Ignore provenance only."""
    mod = llvm.parse_assembly(source)
    mod.verify()
    return '\n'.join(line for line in str(mod).splitlines()
                       if not line.startswith(('; ModuleID = ', 'source_filename = '))).strip()

def parse(source):
    """Verify LLVM and admit only complete static pulse graphs from the draft subset."""
    if len(source)>65536: raise ValueError('input too large')
    normalized = canonical(source)
    # Metadata numbering and complete normalized module are still checked
    # against a restricted static template. No arbitrary LLVM is executed.
    empty_waveforms = "!qir.pulse.waveforms = !{}" in normalized
    # The native readout-only program carries no drive waveform metadata.
    amp,sigma,duration = (0.,0.,0.) if empty_waveforms else _get(normalized,r'^!9 = !\{i64 0, !"gaussian", double ([^,]+), double ([^,]+), double ([^}]+)\}$')
    drive,phase = _get(normalized,r'^!7 = !\{i64 0, i64 0, double ([^,]+), double ([^}]+)\}$')
    readout,rphase = _get(normalized,r'^!8 = !\{i64 1, i64 1, double ([^,]+), double ([^}]+)\}$')
    if phase!=0 or rphase!=0: raise ValueError('unsupported initial phase')
    acquire, = _get(normalized,r'^  call void @__quantum__qis__pulse__acquire__body\(ptr inttoptr \(i64 1 to ptr\), double ([^,]+), ptr null\)$')
    delay = FIXTURE['delay_s']
    if '@__quantum__qis__pulse__delay__body(ptr null, double ' in normalized:
        delay, = _get(normalized,r'^  call void @__quantum__qis__pulse__delay__body\(ptr null, double ([^)]*)\)$')
    params = dict(amplitude=amp,sigma_s=sigma,duration_s=duration,drive_hz=drive,readout_hz=readout,acquire_s=acquire,delay_s=delay)
    matches=[name for name in CASES if (not empty_waveforms or name=="01_readout")
             and normalized==canonical(render(params,name,empty_waveforms=empty_waveforms))]
    if len(matches)!=1: raise ValueError('only exact normalized static templates supported')
    return matches[0],params

def lower(source, binding):
    """Build native IQM instructions on explicitly bound drive/readout channels."""
    case,p = parse(source)
    nplays,delayed,shifted = CASES[case]
    if not all(math.isfinite(p[k]) and p[k]>0 for k in ('drive_hz','readout_hz','acquire_s','delay_s')): raise ValueError('invalid numerical parameter')
    # A zero triple is valid only for a native readout-only resource table.
    empty = not nplays and (p['amplitude'],p['sigma_s'],p['duration_s'])==(0.,0.,0.)
    if not empty and not (all(math.isfinite(p[k]) and p[k]>0 for k in ('amplitude','sigma_s','duration_s')) and 0 < p['amplitude'] <= min(1.,binding.max_amplitude) and p['sigma_s'] <= p['duration_s']):
        raise ValueError('amplitude or sigma outside approved binding')
    # Conservative restriction: no frequency translation or oscillator drift.
    if p['drive_hz'] != binding.drive_hz or p['readout_hz'] != binding.readout_hz:
        raise ValueError('frame frequency differs from binding')
    dp,rp=binding.drive_props,binding.readout_props
    if binding.drive==binding.readout or not dp.is_iq or not rp.is_iq: raise ValueError('unsupported channels')
    duration=dp.duration_to_int_samples(p['duration_s']) if nplays else 0
    if duration>1000000: raise ValueError('pulse too long')
    if rp.center_frequency != binding.readout_hz: raise ValueError('readout carrier differs from binding')
    ro=binding.readout_instruction
    if len(ro.acquisitions)!=1 or not isinstance(ro.acquisitions[0],ThresholdStateDiscrimination):
        raise ValueError('requires exactly one classified readout')
    acq=ro.acquisitions[0]
    if rp.duration_to_int_samples(p['acquire_s']) != acq.weights.duration:
        raise ValueError('acquire duration differs from reference readout')
    if acq.delay_samples<rp.integration_start_dead_time or acq.delay_samples+acq.weights.duration+rp.integration_stop_dead_time>ro.duration:
        raise ValueError('reference acquisition outside readout window')
    if ro.probe_pulse.duration>ro.duration or ro.duration<rp.instruction_duration_min:
        raise ValueError('invalid readout trigger duration')
    # Build the supported drive sequence; encode timing with native Wait instructions.
    drive=[]
    for i in range(nplays):
        if i and delayed: drive.append(Wait(dp.duration_to_int_samples(p['delay_s'])))
        pulse=IQPulse(duration=duration,wave_i=Gaussian(n_samples=duration,sigma=p['sigma_s']/p['duration_s']),
                      wave_q=Constant(n_samples=duration),scale_i=p['amplitude'],scale_q=0.,
                      phase=math.pi/2 if i and shifted else 0.,modulation_frequency=0.)
        drive.append(pulse)
    elapsed=sum(inst.duration for inst in drive)/dp.sample_rate
    ro_wait=rp.duration_to_int_samples(elapsed) if elapsed else 0
    readout=([Wait(ro_wait)] if ro_wait else [])+[ro]
    for instructions,props in ((drive,dp),(readout,rp)):
        for inst in instructions:
            if type(inst) not in props.compatible_instructions: raise ValueError('incompatible instruction')
            props.duration_to_int_samples(inst.duration/props.sample_rate)
            inst.validate()
    # Schedule and validate through IQM SDK, then roundtrip the real wire representation.
    schedule=Schedule({binding.readout:readout,**({binding.drive:drive} if drive else {})})
    box=TimeBox.atomic(schedule,locus_components=[binding.component],label=case)
    station=SimpleNamespace(channels={binding.drive:dp,binding.readout:rp},component_channels={binding.component:{'drive':binding.drive,'readout':binding.readout}},feedback_sources={})
    builder=ScheduleBuilder({}, {}, None, station.channels, station.component_channels)
    playlist,metrics=builder.build_playlist([box.atom],finish_schedules=True)
    protobuf=pack_playlist(playlist)
    restored=unpack_playlist(protobuf)
    return box,restored,metrics,protobuf
