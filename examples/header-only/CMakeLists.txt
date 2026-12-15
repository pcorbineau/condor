cmake_minimum_required(VERSION 3.20)
project(condor_header_only CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

list(APPEND CMAKE_MODULE_PATH "${CMAKE_CURRENT_SOURCE_DIR}/../../cmake")
include(Condor)

enable_testing()
condor_setup(THRESHOLD 100 REPORTS terminal json html)

add_library(ringbuf INTERFACE)
target_include_directories(ringbuf INTERFACE include)
condor_instrument(ringbuf)

add_executable(test_ringbuf tests/test_ringbuf.cpp)
target_link_libraries(test_ringbuf PRIVATE ringbuf)
condor_add_test(test_ringbuf)
