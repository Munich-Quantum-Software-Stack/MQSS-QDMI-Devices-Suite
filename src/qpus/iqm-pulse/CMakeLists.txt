# Author: Jorge Echavarria SPDX-License-Identifier: Apache-2.0 WITH
# LLVM-exception Match the LRZ module's QDMI ABI and generate a distinct symbol
# namespace.
if(NOT UNIX)
  message(FATAL_ERROR "The IQM Pulse worker requires POSIX")
endif()
fetch_qdmi("Munich-Quantum-Software-Stack" "v1.3.2")
generate_prefixed_qdmi_headers(IQMPULSE)
add_library(iqm_pulse_device SHARED device.cpp)
target_link_libraries(iqm_pulse_device PUBLIC qdmi::qdmi)
target_include_directories(iqm_pulse_device
                           PUBLIC ${CMAKE_CURRENT_BINARY_DIR}/include)
add_library(qdmi::iqm_pulse_device ALIAS iqm_pulse_device)
