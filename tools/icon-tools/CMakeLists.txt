# SPDX-License-Identifier: GPL-2.0-or-later
cmake_minimum_required(VERSION 3.24)
project(NativeIconTools LANGUAGES CXX)
find_package(Qt6 REQUIRED COMPONENTS Core Gui Svg)
add_executable(nc-svg-render svg-render.cpp)
target_link_libraries(nc-svg-render PRIVATE Qt6::Core Qt6::Gui Qt6::Svg)
