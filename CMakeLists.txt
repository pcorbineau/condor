# Entry point for FetchContent / add_subdirectory:
#
#   include(FetchContent)
#   FetchContent_Declare(condor GIT_REPOSITORY https://github.com/pcorbineau/condor.git
#                               GIT_TAG main GIT_SHALLOW TRUE)
#   FetchContent_MakeAvailable(condor)
#   condor_setup(...)
#
# CMake functions are global, so condor_setup(), condor_instrument() and
# condor_add_test() become available to the whole project.
cmake_minimum_required(VERSION 3.20)
project(condor LANGUAGES NONE)

include("${CMAKE_CURRENT_LIST_DIR}/cmake/Condor.cmake")
