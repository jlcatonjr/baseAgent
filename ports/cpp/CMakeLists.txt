# ports/cpp/CMakeLists.txt — build the four canonical baseAgent models (C++17, std-only, no deps).
#
# BUILD STATUS: the direct clang++ one-liner (see README.md) DOES build+run in-session — the DGA
# model `src/dga.cpp` is compiled and run here (`clang++ -std=c++17 -O2 -I include ...`) and its
# fixture (viz/samples/cpp-dga.trace.json) is fidelity-gated by viz/check_dga_native.mjs. CMake itself
# is not exercised in the session sandbox (use the one-liners); this file is for an operator's CMake build.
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

foreach(model schelling sugarscape zi_traders axtell_firms dga)
  add_executable(${model} src/${model}.cpp)
  target_link_libraries(${model} PRIVATE baseagent_core)
endforeach()
