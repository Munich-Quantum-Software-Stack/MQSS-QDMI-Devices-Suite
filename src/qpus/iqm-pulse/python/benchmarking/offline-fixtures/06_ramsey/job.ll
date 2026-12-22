; Candidate QIR Pulse draft program; hardware approval required.
@label = private constant [3 x i8] c"r0\00"
define i64 @main() #0 {
entry:
  call void @__quantum__rt__initialize(ptr null)
  call void @__quantum__qis__pulse__play__body(ptr null, ptr null)
  call void @__quantum__qis__pulse__delay__body(ptr null, double 1.6000000000000001e-08)
  call void @__quantum__qis__pulse__shift__phase__body(ptr null, double 1.5707963267948966e+00)
  call void @__quantum__qis__pulse__play__body(ptr null, ptr null)
  call void (i64, ...) @__quantum__qis__pulse__barrier__body(i64 2, ptr null, ptr inttoptr (i64 1 to ptr))
  call void @__quantum__qis__pulse__acquire__body(ptr inttoptr (i64 1 to ptr), double 1.9999999999999999e-06, ptr null)
  call void @__quantum__rt__result_record_output(ptr null, ptr @label)
  ret i64 0
}
declare void @__quantum__rt__initialize(ptr)
declare void @__quantum__rt__result_record_output(ptr, ptr)
declare void @__quantum__qis__pulse__play__body(ptr, ptr)
declare void @__quantum__qis__pulse__delay__body(ptr, double)
declare void @__quantum__qis__pulse__shift__phase__body(ptr, double)
declare void @__quantum__qis__pulse__barrier__body(i64, ...)
declare void @__quantum__qis__pulse__acquire__body(ptr, double, ptr writeonly) #1
attributes #0 = { "entry_point" "qir_profiles"="pulse_profile" "output_labeling_schema"="schema_id" "required_num_results"="1" }
attributes #1 = { "irreversible" }
!llvm.module.flags = !{!0, !1, !2, !3, !4}
!0 = !{i32 1, !"qir_major_version", i32 2}
!1 = !{i32 7, !"qir_minor_version", i32 0}
!2 = !{i32 1, !"dynamic_port_management", i1 false}
!3 = !{i32 1, !"dynamic_frame_management", i1 false}
!4 = !{i32 1, !"dynamic_waveform_management", i1 false}
!qir.pulse.ports = !{!5, !6}
!5 = !{i64 0, !"drive_q0"}
!6 = !{i64 1, !"readout_q0"}
!qir.pulse.frames = !{!7, !8}
!7 = !{i64 0, i64 0, double 5.0000000000000000e+09, double 0.0}
!8 = !{i64 1, i64 1, double 7.0000000000000000e+09, double 0.0}
!qir.pulse.waveforms = !{!9}
!9 = !{i64 0, !"gaussian", double 1.0000000000000001e-01, double 8.0000000000000005e-09, double 3.2000000000000002e-08}
