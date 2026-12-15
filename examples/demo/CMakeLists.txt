cmake_minimum_required(VERSION 3.20)
project(condor_demo C)

list(APPEND CMAKE_MODULE_PATH "${CMAKE_CURRENT_SOURCE_DIR}/../../cmake")
include(Condor)

enable_testing()
condor_setup(THRESHOLD 100 REPORTS terminal json html)

add_library(access STATIC src/access.c)
target_include_directories(access PUBLIC include)
condor_instrument(access)

add_executable(test_access tests/test_access.c)
target_link_libraries(test_access PRIVATE access)
condor_add_test(test_access)
