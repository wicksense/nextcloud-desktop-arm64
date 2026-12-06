// SPDX-License-Identifier: GPL-2.0-or-later
#include "probe.h"
extern "C" __declspec(dllexport) int module_probe()
{
    int destroyed = 0;
    try { intermediate_frame(destroyed); }
    catch (const std::runtime_error &) { return destroyed == 1 ? 0 : 11; }
    return 12;
}
