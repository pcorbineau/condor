# Package config so that find_package(Condor) works with
# -DCondor_DIR=<condor>/cmake or CMAKE_PREFIX_PATH.
include("${CMAKE_CURRENT_LIST_DIR}/Condor.cmake")
set(Condor_FOUND TRUE)
