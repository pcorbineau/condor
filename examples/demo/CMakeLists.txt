cmake_minimum_required(VERSION 3.20)
project(condor_demo C)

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

add_library(access STATIC src/access.c)
target_include_directories(access PUBLIC include)
condor_instrument(access)

add_executable(test_access tests/test_access.c)
target_link_libraries(test_access PRIVATE access)
condor_add_test(test_access)
