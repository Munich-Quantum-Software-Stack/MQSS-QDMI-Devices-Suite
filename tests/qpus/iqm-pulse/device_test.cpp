// Author: Jorge Echavarria
// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
// Exercise the exported QDMI ABI directly with actual generated IR.
#include <array>
#include <chrono>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <iqmpulse_qdmi/device.h>
#include <iterator>
#include <string>
#include <string_view>
#define CHECK(expr)                                                            \
  do {                                                                         \
    if (!(expr)) {                                                             \
      std::cerr << "Failed line " << __LINE__ << ": " << #expr << '\n';        \
      return 1;                                                                \
    }                                                                          \
  } while (false)

int main(int argc, char **argv) {
  CHECK(argc == 2 || (argc == 3 && std::string_view(argv[2]) == "--once"));
  const bool once = argc == 3;
  long long submitNs = 0, lifecycleNs = 0;
  std::ifstream input(argv[1]);
  CHECK(input.good());
  std::string source{std::istreambuf_iterator<char>(input), {}};
  CHECK(!source.empty());
  CHECK(IQMPULSE_QDMI_device_initialize() == QDMI_SUCCESS);
  IQMPULSE_QDMI_Device_Session session{};
  CHECK(IQMPULSE_QDMI_device_session_alloc(&session) == QDMI_SUCCESS);
  // No implicit live/offline mode; missing configuration fails closed.
  CHECK(setenv("IQMPULSE_MODE", "", 1) == 0);
  CHECK(IQMPULSE_QDMI_device_session_init(session) ==
        QDMI_ERROR_PERMISSIONDENIED);
  CHECK(setenv("IQMPULSE_MODE", "live", 1) == 0);
  CHECK(setenv("IQMPULSE_BINDING", "/nonexistent/gtc27-binding.py", 1) == 0);
  CHECK(IQMPULSE_QDMI_device_session_init(session) ==
        QDMI_ERROR_PERMISSIONDENIED);
  CHECK(setenv("IQMPULSE_MODE", "offline", 1) == 0);
  CHECK(IQMPULSE_QDMI_device_session_init(session) == QDMI_SUCCESS);
  QDMI_Program_Format format{};
  CHECK(IQMPULSE_QDMI_device_session_query_device_property(
            session, QDMI_DEVICE_PROPERTY_SUPPORTEDPROGRAMFORMATS,
            sizeof(format), &format, nullptr) == QDMI_SUCCESS);
  CHECK(format == QDMI_PROGRAM_FORMAT_CUSTOM1);
  // Submit a valid pulse job, then an invalid job through the same ABI.
  for (bool valid : {true, false}) {
    // Single valid job in the timed path; no intentional rejection in that
    // sample.
    if (once && !valid)
      break;
    const auto started = std::chrono::steady_clock::now();
    IQMPULSE_QDMI_Device_Job job{};
    CHECK(IQMPULSE_QDMI_device_session_create_device_job(session, &job) ==
          QDMI_SUCCESS);
    auto wrong = QDMI_PROGRAM_FORMAT_QIRBASESTRING;
    if (!once)
      CHECK(IQMPULSE_QDMI_device_job_set_parameter(
                job, QDMI_DEVICE_JOB_PARAMETER_PROGRAMFORMAT, sizeof(wrong),
                &wrong) == QDMI_ERROR_NOTSUPPORTED);
    CHECK(IQMPULSE_QDMI_device_job_set_parameter(
              job, QDMI_DEVICE_JOB_PARAMETER_PROGRAMFORMAT, sizeof(format),
              &format) == QDMI_SUCCESS);
    const size_t shots = 4;
    CHECK(IQMPULSE_QDMI_device_job_set_parameter(
              job, QDMI_DEVICE_JOB_PARAMETER_SHOTSNUM, sizeof(shots), &shots) ==
          QDMI_SUCCESS);
    const std::string program = valid ? source : "not LLVM IR";
    CHECK(IQMPULSE_QDMI_device_job_set_parameter(
              job, QDMI_DEVICE_JOB_PARAMETER_PROGRAM, program.size() + 1,
              program.c_str()) == QDMI_SUCCESS);
    const auto submitting = std::chrono::steady_clock::now();
    CHECK(IQMPULSE_QDMI_device_job_submit(job) ==
          (valid ? QDMI_SUCCESS : QDMI_ERROR_FATAL));
    submitNs = std::chrono::duration_cast<std::chrono::nanoseconds>(
                   std::chrono::steady_clock::now() - submitting)
                   .count();
    QDMI_Job_Status status{};
    CHECK(IQMPULSE_QDMI_device_job_check(job, &status) == QDMI_SUCCESS);
    CHECK(status == (valid ? QDMI_JOB_STATUS_DONE : QDMI_JOB_STATUS_FAILED));
    if (!once)
      CHECK(IQMPULSE_QDMI_device_job_submit(job) == QDMI_ERROR_BADSTATE);
    if (valid) {
      size_t n{};
      CHECK(IQMPULSE_QDMI_device_job_get_results(job, QDMI_JOB_RESULT_SHOTS, 0,
                                                 nullptr, &n) == QDMI_SUCCESS);
      CHECK(n == 8);
      std::array<char, 8> bits{};
      CHECK(IQMPULSE_QDMI_device_job_get_results(job, QDMI_JOB_RESULT_SHOTS,
                                                 bits.size(), bits.data(),
                                                 nullptr) == QDMI_SUCCESS);
      CHECK(std::string(bits.data()) == "0,1,0,1");
      std::array<size_t, 2> counts{};
      CHECK(IQMPULSE_QDMI_device_job_get_results(
                job, QDMI_JOB_RESULT_HIST_VALUES, sizeof(counts), counts.data(),
                nullptr) == QDMI_SUCCESS);
      CHECK(counts[0] == 2 && counts[1] == 2);
      std::array<char, 129> id{};
      CHECK(IQMPULSE_QDMI_device_job_query_property(
                job, QDMI_DEVICE_JOB_PROPERTY_ID, id.size(), id.data(),
                nullptr) == QDMI_SUCCESS);
      CHECK(std::string(id.data()).rfind("offline-", 0) == 0);
    } else {
      size_t n{};
      CHECK(IQMPULSE_QDMI_device_job_get_results(job, QDMI_JOB_RESULT_SHOTS, 0,
                                                 nullptr,
                                                 &n) == QDMI_ERROR_BADSTATE);
    }
    IQMPULSE_QDMI_device_job_free(job);
    lifecycleNs = std::chrono::duration_cast<std::chrono::nanoseconds>(
                      std::chrono::steady_clock::now() - started)
                      .count();
  }
  IQMPULSE_QDMI_device_session_free(session);
  CHECK(IQMPULSE_QDMI_device_finalize() == QDMI_SUCCESS);
  if (once)
    std::cout << "{\"qdmi_submit_ns\":" << submitNs
              << ",\"qdmi_job_lifecycle_ns\":" << lifecycleNs << "}\n";
  else
    std::cout << "QDMI pulse device lifecycle passed (synthetic mock, not "
                 "hardware)\n";
}
