# SPDX-License-Identifier: GPL-2.0-or-later
cmake_minimum_required(VERSION 3.24)
project(DateBoundaryProbe LANGUAGES CXX)
set(CMAKE_AUTOMOC ON)
find_package(Qt6 REQUIRED COMPONENTS Core)
add_executable(date-boundary-probe main.cpp
    "${NEXTCLOUD_SOURCE}/src/gui/filedetails/datefieldbackend.cpp"
    "${NEXTCLOUD_SOURCE}/src/gui/filedetails/datefieldbackend.h")
target_include_directories(date-boundary-probe PRIVATE "${NEXTCLOUD_SOURCE}/src")
target_link_libraries(date-boundary-probe PRIVATE Qt6::Core)
