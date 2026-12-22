// Author: Jorge Echavarria
// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
// Restricted QDMI v1.3.2 device; a blocking one-program pulse job only.
#include "worker.hpp"
#include <algorithm>
#include <atomic>
#include <cstring>
#include <iqmpulse_qdmi/device.h>
#include <memory>
#include <new>
#include <sstream>

namespace {
constexpr auto pulse_format = QDMI_PROGRAM_FORMAT_CUSTOM1;
std::atomic<bool> initialized{false};

// QDMI's two-phase property API returns required size before copying.
int property(size_t n, const void *src, size_t size, void *dst,
             size_t *required) {
  if (required)
    *required = n;
  if (!dst)
    return required ? QDMI_SUCCESS : QDMI_ERROR_INVALIDARGUMENT;
  if (size < n)
    return QDMI_ERROR_INVALIDARGUMENT;
  if (n)
    std::memcpy(dst, src, n);
  return QDMI_SUCCESS;
}
template <class T> int scalar(const T &v, size_t size, void *dst, size_t *req) {
  return property(sizeof(v), &v, size, dst, req);
}
int string_property(const std::string &s, size_t size, void *dst, size_t *req) {
  return property(s.size() + 1, s.c_str(), size, dst, req);
}
std::string env(const char *key) {
  const char *v = std::getenv(key);
  return v ? v : "";
}
bool absolute_file(const std::string &path) {
  std::error_code ec;
  return std::filesystem::path(path).is_absolute() &&
         std::filesystem::is_regular_file(path, ec);
}
} // namespace

// A session snapshots only trusted deployment configuration, never job
// parameters.
struct IQMPULSE_QDMI_Device_Session_impl_d {
  bool ready = false;
  std::string python, worker, binding;
};
struct IQMPULSE_QDMI_Device_Job_impl_d {
  std::string python, worker, binding, program, id, bits;
  size_t shots = 0;
  bool format_set = false;
  QDMI_Job_Status status = QDMI_JOB_STATUS_CREATED;
};

int IQMPULSE_QDMI_device_initialize() {
  initialized = true;
  return QDMI_SUCCESS;
}
int IQMPULSE_QDMI_device_finalize() {
  initialized = false;
  return QDMI_SUCCESS;
}
int IQMPULSE_QDMI_device_session_alloc(IQMPULSE_QDMI_Device_Session *s) {
  if (!s)
    return QDMI_ERROR_INVALIDARGUMENT;
  *s = new (std::nothrow) IQMPULSE_QDMI_Device_Session_impl_d;
  return *s ? QDMI_SUCCESS : QDMI_ERROR_OUTOFMEM;
}
void IQMPULSE_QDMI_device_session_free(IQMPULSE_QDMI_Device_Session s) {
  delete s;
}
int IQMPULSE_QDMI_device_session_set_parameter(IQMPULSE_QDMI_Device_Session s,
                                               QDMI_Device_Session_Parameter,
                                               size_t, const void *) {
  // Credentials/configuration must not be supplied by remote users.
  return s ? QDMI_ERROR_NOTSUPPORTED : QDMI_ERROR_INVALIDARGUMENT;
}
int IQMPULSE_QDMI_device_session_init(IQMPULSE_QDMI_Device_Session s) {
  if (!s)
    return QDMI_ERROR_INVALIDARGUMENT;
  if (!initialized || s->ready)
    return QDMI_ERROR_BADSTATE;
  try {
    s->python = env("IQMPULSE_PYTHON");
    s->worker = env("IQMPULSE_WORKER");
    const auto mode = env("IQMPULSE_MODE");
    s->binding.clear(); // A failed live initialization must not contaminate an
                        // offline retry.
    if (mode != "offline" && mode != "live")
      return QDMI_ERROR_PERMISSIONDENIED;
    if (!absolute_file(s->python) || !absolute_file(s->worker))
      return QDMI_ERROR_PERMISSIONDENIED;
    if (mode == "live") {
      s->binding = env("IQMPULSE_BINDING");
      if (!absolute_file(s->binding))
        return QDMI_ERROR_PERMISSIONDENIED;
    }
    s->ready = true;
    return QDMI_SUCCESS;
  } catch (...) {
    return QDMI_ERROR_FATAL;
  }
}
int IQMPULSE_QDMI_device_session_query_device_property(
    IQMPULSE_QDMI_Device_Session s, QDMI_Device_Property prop, size_t size,
    void *dst, size_t *req) {
  if (!s)
    return QDMI_ERROR_INVALIDARGUMENT;
  if (!s->ready)
    return QDMI_ERROR_BADSTATE;
  // Offline sessions deliberately identify themselves as synthetic, not
  // Euro-Q-Exa.
  try {
    switch (prop) {
    case QDMI_DEVICE_PROPERTY_NAME:
      return string_property(s->binding.empty() ? "IQM Pulse offline rehearsal"
                                                : "IQM Pulse experimental live",
                             size, dst, req);
    case QDMI_DEVICE_PROPERTY_VERSION:
      return string_property("0.1.0", size, dst, req);
    case QDMI_DEVICE_PROPERTY_LIBRARYVERSION:
      // LIBRARYVERSION denotes the QDMI specification, not device release.
      return string_property("1.3.2", size, dst, req);
    case QDMI_DEVICE_PROPERTY_STATUS:
      return scalar(initialized ? QDMI_DEVICE_STATUS_IDLE
                                : QDMI_DEVICE_STATUS_OFFLINE,
                    size, dst, req);
    case QDMI_DEVICE_PROPERTY_SUPPORTEDPROGRAMFORMATS:
      return scalar(pulse_format, size, dst, req);
    case QDMI_DEVICE_PROPERTY_CUSTOM1:
      // The distributed demo contract is synthetic only. A live session may
      // still use the separate operator-reviewed direct QDMI path, but must
      // not advertise this experimental offline routing capability.
      return s->binding.empty()
                 ? string_property("mqss.qir-pulse.draft.v1", size, dst, req)
                 : QDMI_ERROR_NOTSUPPORTED;
    case QDMI_DEVICE_PROPERTY_OPERATIONS:
      return property(0, nullptr, size, dst, req);
    case QDMI_DEVICE_PROPERTY_QUBITSNUM:
      return scalar(size_t{1}, size, dst, req);
    // Custom format contract describes frames, not a standardized channel
    // topology.
    default:
      return QDMI_ERROR_NOTSUPPORTED;
    }
  } catch (...) {
    return QDMI_ERROR_FATAL;
  }
}
int IQMPULSE_QDMI_device_session_query_site_property(
    IQMPULSE_QDMI_Device_Session s, IQMPULSE_QDMI_Site, QDMI_Site_Property,
    size_t, void *, size_t *) {
  return !s          ? QDMI_ERROR_INVALIDARGUMENT
         : !s->ready ? QDMI_ERROR_BADSTATE
                     : QDMI_ERROR_NOTSUPPORTED;
}
int IQMPULSE_QDMI_device_session_query_operation_property(
    IQMPULSE_QDMI_Device_Session s, IQMPULSE_QDMI_Operation, size_t,
    const IQMPULSE_QDMI_Site *, size_t, const double *, QDMI_Operation_Property,
    size_t, void *, size_t *) {
  return !s          ? QDMI_ERROR_INVALIDARGUMENT
         : !s->ready ? QDMI_ERROR_BADSTATE
                     : QDMI_ERROR_NOTSUPPORTED;
}
int IQMPULSE_QDMI_device_session_create_device_job(
    IQMPULSE_QDMI_Device_Session s, IQMPULSE_QDMI_Device_Job *j) {
  if (!s || !j)
    return QDMI_ERROR_INVALIDARGUMENT;
  if (!s->ready)
    return QDMI_ERROR_BADSTATE;
  *j = nullptr;
  try {
    auto x = std::make_unique<IQMPULSE_QDMI_Device_Job_impl_d>();
    x->python = s->python;
    x->worker = s->worker;
    x->binding = s->binding;
    *j = x.release();
    return QDMI_SUCCESS;
  } catch (...) {
    return QDMI_ERROR_FATAL;
  }
}
void IQMPULSE_QDMI_device_job_free(IQMPULSE_QDMI_Device_Job j) { delete j; }
int IQMPULSE_QDMI_device_job_set_parameter(IQMPULSE_QDMI_Device_Job j,
                                           QDMI_Device_Job_Parameter p,
                                           size_t size, const void *v) {
  if (!j)
    return QDMI_ERROR_INVALIDARGUMENT;
  if (j->status != QDMI_JOB_STATUS_CREATED)
    return QDMI_ERROR_BADSTATE;
  try {
    switch (p) {
    case QDMI_DEVICE_JOB_PARAMETER_PROGRAMFORMAT: {
      if (!v)
        return QDMI_SUCCESS;
      if (size != sizeof(QDMI_Program_Format))
        return QDMI_ERROR_INVALIDARGUMENT;
      QDMI_Program_Format f;
      std::memcpy(&f, v, size);
      if (f != pulse_format)
        return QDMI_ERROR_NOTSUPPORTED;
      j->format_set = true;
      return QDMI_SUCCESS;
    }
    case QDMI_DEVICE_JOB_PARAMETER_SHOTSNUM: {
      if (!v)
        return QDMI_SUCCESS;
      if (size != sizeof(size_t))
        return QDMI_ERROR_INVALIDARGUMENT;
      size_t n;
      std::memcpy(&n, v, size);
      if (!n || n > 4096)
        return QDMI_ERROR_INVALIDARGUMENT;
      j->shots = n;
      return QDMI_SUCCESS;
    }
    case QDMI_DEVICE_JOB_PARAMETER_PROGRAM: {
      if (!v)
        return QDMI_SUCCESS;
      if (!size || size > 65537)
        return QDMI_ERROR_INVALIDARGUMENT;
      std::string src(static_cast<const char *>(v), size);
      if (src.back() == '\0')
        src.pop_back();
      if (src.empty() || src.size() > 65536 ||
          src.find('\0') != std::string::npos)
        return QDMI_ERROR_INVALIDARGUMENT;
      j->program = std::move(src);
      return QDMI_SUCCESS;
    }
    default:
      return QDMI_ERROR_NOTSUPPORTED;
    }
  } catch (...) {
    return QDMI_ERROR_FATAL;
  }
}
int IQMPULSE_QDMI_device_job_query_property(IQMPULSE_QDMI_Device_Job j,
                                            QDMI_Device_Job_Property p,
                                            size_t size, void *dst,
                                            size_t *req) {
  if (!j)
    return QDMI_ERROR_INVALIDARGUMENT;
  switch (p) {
  case QDMI_DEVICE_JOB_PROPERTY_ID:
    return j->id.empty() ? QDMI_ERROR_BADSTATE
                         : string_property(j->id, size, dst, req);
  case QDMI_DEVICE_JOB_PROPERTY_PROGRAMFORMAT:
    return j->format_set ? scalar(pulse_format, size, dst, req)
                         : QDMI_ERROR_BADSTATE;
  case QDMI_DEVICE_JOB_PROPERTY_PROGRAM:
    return string_property(j->program, size, dst, req);
  case QDMI_DEVICE_JOB_PROPERTY_SHOTSNUM:
    return scalar(j->shots, size, dst, req);
  default:
    return QDMI_ERROR_NOTSUPPORTED;
  }
}
int IQMPULSE_QDMI_device_job_submit(IQMPULSE_QDMI_Device_Job j) {
  if (!j)
    return QDMI_ERROR_INVALIDARGUMENT;
  if (!initialized || j->status != QDMI_JOB_STATUS_CREATED || !j->format_set ||
      j->program.empty() || !j->shots)
    return QDMI_ERROR_BADSTATE;
  // Blocking prototype, exactly one submission attempt. Never automatically
  // retry.
  j->status = QDMI_JOB_STATUS_RUNNING;
  try {
    std::istringstream response(iqm::pulse_worker::run(
        j->program, j->shots, j->python, j->worker, j->binding));
    std::string mode, id, bits, extra;
    if (!std::getline(response, mode) || !std::getline(response, id) ||
        !std::getline(response, bits) || std::getline(response, extra) ||
        mode != (j->binding.empty() ? "offline" : "live") || id.empty() ||
        id.size() > 128 || bits.size() != j->shots ||
        bits.find_first_not_of("01") != std::string::npos ||
        (j->binding.empty() && id.rfind("offline-", 0) != 0))
      throw std::runtime_error("invalid worker response");
    j->id = std::move(id);
    j->bits = std::move(bits);
    j->status = QDMI_JOB_STATUS_DONE;
    return QDMI_SUCCESS;
  } catch (...) {
    j->status = QDMI_JOB_STATUS_FAILED;
    return QDMI_ERROR_FATAL;
  }
}
int IQMPULSE_QDMI_device_job_check(IQMPULSE_QDMI_Device_Job j,
                                   QDMI_Job_Status *status) {
  if (!j || !status)
    return QDMI_ERROR_INVALIDARGUMENT;
  *status = j->status;
  return QDMI_SUCCESS;
}
int IQMPULSE_QDMI_device_job_wait(IQMPULSE_QDMI_Device_Job j, size_t) {
  if (!j)
    return QDMI_ERROR_INVALIDARGUMENT;
  return j->status == QDMI_JOB_STATUS_DONE ||
                 j->status == QDMI_JOB_STATUS_FAILED ||
                 j->status == QDMI_JOB_STATUS_CANCELED
             ? QDMI_SUCCESS
             : QDMI_ERROR_BADSTATE;
}
int IQMPULSE_QDMI_device_job_cancel(IQMPULSE_QDMI_Device_Job j) {
  // No remote cancellation API is claimed; only a not-yet-submitted job can be
  // canceled.
  if (!j)
    return QDMI_ERROR_INVALIDARGUMENT;
  if (j->status != QDMI_JOB_STATUS_CREATED)
    return QDMI_ERROR_NOTSUPPORTED;
  j->status = QDMI_JOB_STATUS_CANCELED;
  return QDMI_SUCCESS;
}
int IQMPULSE_QDMI_device_job_get_results(IQMPULSE_QDMI_Device_Job j,
                                         QDMI_Job_Result p, size_t size,
                                         void *dst, size_t *req) {
  if (!j)
    return QDMI_ERROR_INVALIDARGUMENT;
  if (j->status != QDMI_JOB_STATUS_DONE)
    return QDMI_ERROR_BADSTATE;
  try {
    if (p == QDMI_JOB_RESULT_SHOTS) {
      std::string shots;
      for (char bit : j->bits) {
        if (!shots.empty())
          shots += ',';
        shots += bit;
      }
      return string_property(shots, size, dst, req);
    }
    const size_t zeros = std::count(j->bits.begin(), j->bits.end(), '0'),
                 ones = j->bits.size() - zeros;
    if (p == QDMI_JOB_RESULT_HIST_KEYS)
      return string_property(!zeros  ? "1"
                             : !ones ? "0"
                                     : "0,1",
                             size, dst, req);
    if (p == QDMI_JOB_RESULT_HIST_VALUES) {
      const size_t counts[] = {zeros, ones};
      return !zeros  ? scalar(ones, size, dst, req)
             : !ones ? scalar(zeros, size, dst, req)
                     : property(sizeof(counts), counts, size, dst, req);
    }
    return QDMI_ERROR_NOTSUPPORTED;
  } catch (...) {
    return QDMI_ERROR_FATAL;
  }
}
