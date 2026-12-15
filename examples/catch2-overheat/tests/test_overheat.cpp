#include <catch2/catch_test_macros.hpp>

#include "overheat.hpp"

using motor::overheat_alarm;

TEST_CASE("alarm when the motor is very hot", "[REQ-42]")
{
    CHECK(overheat_alarm(95, false));
}

TEST_CASE("no alarm when the motor is cool", "[REQ-42]")
{
    CHECK_FALSE(overheat_alarm(50, false));
}
