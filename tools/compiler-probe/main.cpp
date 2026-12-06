// SPDX-License-Identifier: GPL-2.0-or-later
#include "probe.h"
#include <windows.h>
__declspec(dllimport) void shared_throw(int &destroyed);
__declspec(noinline) void executable_frame(int &destroyed)
{
    Scope scope{destroyed};
    shared_throw(destroyed);
}
int main(int argc, char **argv)
{
    if (argc != 2) return 1;
    int destroyed = 0;
    bool caught = false;
    try { executable_frame(destroyed); }
    catch (const std::runtime_error &) { caught = true; }
    if (!caught || destroyed != 3) return 2;
    const auto module = LoadLibraryA(argv[1]);
    if (!module) return 3;
    const auto probe = reinterpret_cast<int (*)()>(GetProcAddress(module, "module_probe"));
    const auto result = probe ? probe() : 4;
    FreeLibrary(module);
    return result;
}
