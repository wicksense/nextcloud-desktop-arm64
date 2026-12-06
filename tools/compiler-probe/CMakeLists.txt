# SPDX-License-Identifier: GPL-2.0-or-later
cmake_minimum_required(VERSION 3.16)
project(NativeExceptionProbe LANGUAGES CXX)
add_library(unwind_shared SHARED shared.cpp)
add_library(unwind_module MODULE module.cpp)
add_executable(unwind_probe main.cpp)
target_link_libraries(unwind_probe PRIVATE unwind_shared)
enable_testing()
add_test(NAME standard_cpp_unwinding COMMAND unwind_probe $<TARGET_FILE:unwind_module>)
