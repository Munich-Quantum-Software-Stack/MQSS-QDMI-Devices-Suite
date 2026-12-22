// Author: Jorge Echavarria
// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
// Bounded POSIX process bridge. Worker configuration is operator-controlled.
#pragma once
#include <cerrno>
#include <chrono>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <signal.h>
#include <spawn.h>
#include <stdexcept>
#include <string>
#include <string_view>
#include <sys/wait.h>
#include <thread>
#include <unistd.h>
#include <vector>

namespace iqm::pulse_worker {
inline std::string run(std::string_view program, size_t shots,
                       const std::string &python, const std::string &worker,
                       const std::string &config) {
  namespace fs = std::filesystem;
  if (program.size() > 65536 || shots == 0 || shots > 4096 ||
      !fs::path(python).is_absolute() || !fs::path(worker).is_absolute())
    throw std::invalid_argument(
        "invalid offline worker configuration or job size");
  // A unique private directory isolates concurrent job files.
  auto pattern = (fs::temp_directory_path() / "iqm-pulse-test-XXXXXX").string();
  std::vector<char> temp(pattern.begin(), pattern.end());
  temp.push_back('\0');
  const auto *path = ::mkdtemp(temp.data());
  if (!path)
    throw std::runtime_error("cannot create offline job directory");
  struct Cleanup {
    fs::path directory;
    ~Cleanup() {
      std::error_code ec;
      fs::remove_all(directory, ec);
    }
  } cleanup{path};
  // No shell interpolation; program bytes never become command arguments.
  auto input = (cleanup.directory / "program.ll").string();
  auto output = (cleanup.directory / "result.json").string();
  {
    std::ofstream file(input, std::ios::binary);
    file.write(program.data(), static_cast<std::streamsize>(program.size()));
    file.close();
    if (!file)
      throw std::runtime_error("cannot write offline input");
  }
  std::vector<std::string> arguments{
      python,     worker, "--input", input,
      "--output", output, "--shots", std::to_string(shots)};
  // Only an administrator-selected absolute binding module enables live mode.
  if (!config.empty()) {
    arguments.push_back("--binding");
    arguments.push_back(config);
  }
  std::vector<char *> argv;
  for (auto &argument : arguments)
    argv.push_back(argument.data());
  argv.push_back(nullptr);
  // Never inherit caller tokens, credentials, or Python import paths.
  // A live binding module must obtain authorized credentials locally.
  char path_env[] = "PATH=/usr/bin:/bin";
  char user_env[] = "PYTHONNOUSERSITE=1";
  char *envp[] = {path_env, user_env, nullptr};
  pid_t pid{};
  if (::posix_spawn(&pid, python.c_str(), nullptr, nullptr, argv.data(),
                    envp) != 0)
    throw std::runtime_error("cannot start offline worker");
  int status = 0;
  const auto deadline =
      std::chrono::steady_clock::now() + std::chrono::seconds(120);
  for (;;) {
    const auto rc = ::waitpid(pid, &status, WNOHANG);
    if (rc == pid)
      break;
    if (rc < 0 && errno != EINTR)
      throw std::runtime_error("offline worker wait failed");
    if (std::chrono::steady_clock::now() >= deadline) {
      ::kill(pid, SIGKILL);
      while (::waitpid(pid, &status, 0) < 0 && errno == EINTR) {
      }
      throw std::runtime_error("offline worker timed out");
    }
    std::this_thread::sleep_for(std::chrono::milliseconds(20));
  }
  if (!WIFEXITED(status) || WEXITSTATUS(status) != 0)
    throw std::runtime_error("offline worker failed");
  if (fs::file_size(output) > 65536)
    throw std::runtime_error("offline result too large");
  std::ifstream result(output, std::ios::binary);
  if (!result)
    throw std::runtime_error("offline worker returned no result");
  return {std::istreambuf_iterator<char>(result),
          std::istreambuf_iterator<char>()};
}
} // namespace iqm::pulse_worker
