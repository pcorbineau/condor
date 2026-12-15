cmake_minimum_required(VERSION 3.20)
project(condor_header_only CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Condor via FetchContent. Inside the condor repository the local checkout is
# used; a copy of this example elsewhere downloads it.
include(FetchContent)
if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/../../cmake/Condor.cmake")
  set(FETCHCONTENT_SOURCE_DIR_CONDOR "${CMAKE_CURRENT_SOURCE_DIR}/../.." CACHE PATH "")
endif()
FetchContent_Declare(condor
  GIT_REPOSITORY https://github.com/pcorbineau/condor.git
  GIT_TAG main
  GIT_SHALLOW TRUE)
FetchContent_MakeAvailable(condor)

enable_testing()
condor_setup(THRESHOLD 100 REPORTS terminal json html)

add_library(ringbuf INTERFACE)
target_include_directories(ringbuf INTERFACE include)
condor_instrument(ringbuf)

add_executable(test_ringbuf tests/test_ringbuf.cpp)
target_link_libraries(test_ringbuf PRIVATE ringbuf)
condor_add_test(test_ringbuf)
