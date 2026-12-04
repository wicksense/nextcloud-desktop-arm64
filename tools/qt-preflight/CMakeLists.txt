# SPDX-License-Identifier: GPL-2.0-or-later
cmake_minimum_required(VERSION 3.24)
project(NextcloudQtPreflight LANGUAGES CXX)
find_package(Qt6 REQUIRED COMPONENTS Core Gui OpenGL)
add_executable(qt-preflight main.cpp)
target_link_libraries(qt-preflight PRIVATE Qt6::Core Qt6::Gui Qt6::OpenGL)
