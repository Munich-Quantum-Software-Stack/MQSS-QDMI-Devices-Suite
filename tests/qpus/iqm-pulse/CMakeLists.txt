# Author: Jorge Echavarria SPDX-License-Identifier: Apache-2.0 WITH
# LLVM-exception Use the actual dynamically linked device ABI; no test-only
# alternate library.
find_package(Python3 3.12 REQUIRED COMPONENTS Interpreter)
add_executable(iqm-pulse-device-test device_test.cpp)
target_link_libraries(iqm-pulse-device-test PRIVATE qdmi::iqm_pulse_device)
set(_pulse_python "${PROJECT_SOURCE_DIR}/src/qpus/iqm-pulse/python")
add_test(NAME iqm-pulse-sdk COMMAND "${Python3_EXECUTABLE}" -m pytest -q
                                    "${_pulse_python}")
# Exercise actual compiler outputs through the linked device ABI, not just
# through the Python translator. The coordinated CI regenerates these.
set(_pulse_cases
    amp_0.1
    amp_0.2
    corrected
    readout
    pair
    delayed
    shifted
    ramsey)
foreach(_case IN LISTS _pulse_cases)
  set(_test "iqm-pulse-device-${_case}")
  add_test(NAME "${_test}" COMMAND iqm-pulse-device-test
                                   "${_pulse_python}/native-output/${_case}.ll")
  set_tests_properties(
    "${_test}"
    PROPERTIES
      ENVIRONMENT
      "IQMPULSE_MODE=offline;IQMPULSE_PYTHON=${Python3_EXECUTABLE};IQMPULSE_WORKER=${_pulse_python}/worker.py;IQMPULSE_BINDING="
      LABELS
      pulse
      TIMEOUT
      180)
endforeach()
set_tests_properties(iqm-pulse-sdk PROPERTIES LABELS pulse TIMEOUT 180)
