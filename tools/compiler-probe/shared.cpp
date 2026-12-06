// SPDX-License-Identifier: GPL-2.0-or-later
#include "probe.h"
__declspec(dllexport) void shared_throw(int &destroyed)
{
    Scope scope{destroyed};
    intermediate_frame(destroyed);
}
