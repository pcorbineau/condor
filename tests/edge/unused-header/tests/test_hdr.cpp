#include "hdr/used.hpp"
#include "hdr/included_not_called.hpp"
#include "hdr/types.hpp"

int main() {
    Point p{1, 2};
    return (both(true, true) && both(true, false) == false && both(false, true) == false
            && p.x == 1) ? 0 : 1;
}
