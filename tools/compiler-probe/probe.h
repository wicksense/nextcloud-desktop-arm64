// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include <stdexcept>
struct Scope {
    int &destroyed;
    ~Scope() { ++destroyed; }
};
__declspec(noinline) inline void raise_exception() { throw std::runtime_error("public unwind fixture"); }
__declspec(noinline) inline void intermediate_frame(int &destroyed)
{
    Scope scope{destroyed};
    // Exercise an actual CFG-instrumented indirect call in each DLL too.
    auto volatile callback = &raise_exception;
    callback(); // Deliberately outside try: the missing /EHsc regression.
}
