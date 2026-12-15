cmake_minimum_required(VERSION 3.20)
project(condor_overheat CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

list(APPEND CMAKE_MODULE_PATH "${CMAKE_CURRENT_SOURCE_DIR}/../../cmake")
include(Condor)

find_package(Catch2 3 QUIET)
if(NOT Catch2_FOUND)
  include(FetchContent)
  FetchContent_Declare(Catch2
    GIT_REPOSITORY https://github.com/catchorg/Catch2.git
    GIT_TAG v3.7.1
    GIT_SHALLOW TRUE)
  FetchContent_MakeAvailable(Catch2)
endif()

enable_testing()
condor_setup(THRESHOLD 100 REPORTS terminal json html)

add_library(overheat STATIC src/overheat.cpp)
target_include_directories(overheat PUBLIC include)
condor_instrument(overheat)

add_executable(test_overheat tests/test_overheat.cpp)
target_link_libraries(test_overheat PRIVATE overheat Catch2::Catch2WithMain)
condor_add_test(test_overheat)
