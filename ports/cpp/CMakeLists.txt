# ports/cpp/CMakeLists.txt — build the four canonical baseAgent models (C++17, std-only, no deps).
#
# OPERATOR-OOB: not configured/built in-session. clang++ is present but xcrun's cache write is denied
# by the session sandbox, so cmake/clang cannot run here. This file is authored for an operator to run
# on an unsandboxed host. See README.md for the direct clang++ one-liners (no CMake required).
cmake_minimum_required(VERSION 3.15)
project(baseagent_cpp_port LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()

# Header-only core: an INTERFACE target carrying the include path.
add_library(baseagent_core INTERFACE)
target_include_directories(baseagent_core INTERFACE ${CMAKE_CURRENT_SOURCE_DIR}/include)

add_compile_options(-Wall -Wextra)

foreach(model schelling sugarscape zi_traders axtell_firms)
  add_executable(${model} src/${model}.cpp)
  target_link_libraries(${model} PRIVATE baseagent_core)
endforeach()
