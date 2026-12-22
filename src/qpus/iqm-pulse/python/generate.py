# Author: Jorge Echavarria
import json, pathlib, sys, math
ROOT=pathlib.Path(__file__).parent
CASES={'01_readout':(0,0,False),'02_single_pulse':(1,0,False),'03_two_pulses':(2,0,False),'04_delayed_pair':(2,1,False),'05_phase_shifted_pair':(2,0,True),'06_ramsey':(2,1,True)}
def render(c,case, *, empty_waveforms=False):
 # Native readout-only modules have no Gaussian resource; keep legacy fixtures readable.
 n,d,p=CASES[case]; f=lambda x:format(float(x),'.16e')
 a,s,t,fd,fr,r,delay=[float(c[k]) for k in ('amplitude','sigma_s','duration_s','drive_hz','readout_hz','acquire_s','delay_s')]
 if not all(math.isfinite(x) and x>0 for x in (fd,fr,r,delay)): raise ValueError('invalid calibration')
 if empty_waveforms:
  if n or (a,s,t)!=(0.,0.,0.): raise ValueError('invalid empty waveform table')
 elif not all(math.isfinite(x) and x>0 for x in (a,s,t)) or s>t: raise ValueError('invalid calibration')
 ops=['  call void @__quantum__rt__initialize(ptr null)']
 for i in range(n):
  if i and d: ops.append(f'  call void @__quantum__qis__pulse__delay__body(ptr null, double {f(delay)})')
  if i and p: ops.append(f'  call void @__quantum__qis__pulse__shift__phase__body(ptr null, double {f(math.pi/2)})')
  ops.append('  call void @__quantum__qis__pulse__play__body(ptr null, ptr null)')
 ops += ['  call void (i64, ...) @__quantum__qis__pulse__barrier__body(i64 2, ptr null, ptr inttoptr (i64 1 to ptr))',f'  call void @__quantum__qis__pulse__acquire__body(ptr inttoptr (i64 1 to ptr), double {f(r)}, ptr null)','  call void @__quantum__rt__result_record_output(ptr null, ptr @label)','  ret i64 0']
 return '\n'.join(['; Candidate QIR Pulse draft program; hardware approval required.', '@label = private constant [3 x i8] c"r0\\00"','define i64 @main() #0 {','entry:',*ops,'}', 'declare void @__quantum__rt__initialize(ptr)','declare void @__quantum__rt__result_record_output(ptr, ptr)','declare void @__quantum__qis__pulse__play__body(ptr, ptr)','declare void @__quantum__qis__pulse__delay__body(ptr, double)','declare void @__quantum__qis__pulse__shift__phase__body(ptr, double)','declare void @__quantum__qis__pulse__barrier__body(i64, ...)','declare void @__quantum__qis__pulse__acquire__body(ptr, double, ptr writeonly) #1','attributes #0 = { "entry_point" "qir_profiles"="pulse_profile" "output_labeling_schema"="schema_id" "required_num_results"="1" }','attributes #1 = { "irreversible" }','!llvm.module.flags = !{!0, !1, !2, !3, !4}','!0 = !{i32 1, !"qir_major_version", i32 2}','!1 = !{i32 7, !"qir_minor_version", i32 0}',*[f'!{i} = !{{i32 1, !"dynamic_{k}_management", i1 false}}' for i,k in enumerate(('port','frame','waveform'),2)],'!qir.pulse.ports = !{!5, !6}','!5 = !{i64 0, !"drive_q0"}','!6 = !{i64 1, !"readout_q0"}','!qir.pulse.frames = !{!7, !8}',f'!7 = !{{i64 0, i64 0, double {f(fd)}, double 0.0}}',f'!8 = !{{i64 1, i64 1, double {f(fr)}, double 0.0}}',*(['!qir.pulse.waveforms = !{}'] if empty_waveforms else ['!qir.pulse.waveforms = !{!9}',f'!9 = !{{i64 0, !"gaussian", double {f(a)}, double {f(s)}, double {f(t)}}}']),''])
if __name__=='__main__':
 c=json.load(open(sys.argv[1])); out=pathlib.Path(sys.argv[2]); out.mkdir(parents=True,exist_ok=True)
 for case in CASES: (out/(case+'.ll')).write_text(render(c,case))
