$changes

## Install

Use this release from CMake (only the files needed to run condor, $size):

```cmake
include(FetchContent)
FetchContent_Declare(condor
  URL      https://github.com/pcorbineau/condor/releases/download/v$version/condor-$version.tar.gz
  URL_HASH SHA256=$sha256)
FetchContent_MakeAvailable(condor)
```

Documentation: https://pcorbineau.github.io/condor/
