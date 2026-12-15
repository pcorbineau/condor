#pragma once

namespace motor {

// Requirement REQ-42: raise the overheat alarm when the temperature is
// above 90 °C, or above 70 °C while the cooling fan is broken.
bool overheat_alarm(int temperature_c, bool fan_broken);

} // namespace motor
