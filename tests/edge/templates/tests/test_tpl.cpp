#include <tpl/tpl.hpp>

int main() {
    Box<int> b{3};
    int fails = 0;
    fails += !in_range(5, 0, 10);
    fails += in_range(11, 0, 10);
    fails += in_range(-1, 0, 10);
    fails += !b.ok();
    return fails;
}
