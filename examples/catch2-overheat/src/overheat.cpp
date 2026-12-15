#include "overheat.hpp"

namespace motor {

bool overheat_alarm(int temperature_c, bool fan_broken)
{
    return temperature_c > 70 || (temperature_c > 90 && fan_broken);
}

} // namespace motor
