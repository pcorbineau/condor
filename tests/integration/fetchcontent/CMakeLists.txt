# A consumer project that gets condor with FetchContent. The test points
# FETCHCONTENT_SOURCE_DIR_CONDOR at this checkout instead of downloading it.
cmake_minimum_required(VERSION 3.20)
project(condor_fetchcontent C)

include(FetchContent)
FetchContent_Declare(condor
  GIT_REPOSITORY https://github.com/pcorbineau/condor.git
  GIT_TAG main
  GIT_SHALLOW TRUE)
FetchContent_MakeAvailable(condor)

enable_testing()
condor_setup(REPORTS terminal json)

add_library(gate STATIC src/gate.c)
condor_instrument(gate)

add_executable(test_gate tests/test_gate.c)
target_link_libraries(test_gate PRIVATE gate)
condor_add_test(test_gate)
