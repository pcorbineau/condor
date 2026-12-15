cmake_minimum_required(VERSION 3.20)
project(condor_single_conditions CXX)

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
condor_setup(THRESHOLD 100 REPORTS terminal json html DECISIONS all)

add_library(fizzbuzz STATIC src/fizzbuzz.cpp)
target_include_directories(fizzbuzz PUBLIC include)
condor_instrument(fizzbuzz)

add_executable(test_fizzbuzz tests/test_fizzbuzz.cpp)
target_link_libraries(test_fizzbuzz PRIVATE fizzbuzz)
condor_add_test(test_fizzbuzz)
