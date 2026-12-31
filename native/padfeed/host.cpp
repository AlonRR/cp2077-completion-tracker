// Stands in for the game in tests/test_padfeed.py: reads controllers through the same import, XINPUT9_1_0!XInputGetState.
//
//   host.exe <padfeed dll or -> <milliseconds>
//
// Prints a line for each change of slot 0 ("pad <result> <buttons in hex> <left trigger> <right trigger> <packet>"), the other slots once, and after
// the plugin has stopped the result of slot 0 again.
#include <windows.h>
#include <xinput.h>

#include <cstdio>
#include <cstdlib>
#include <cstring>

int main(int argc, char** argv) {
    if (argc < 3) {
        return 2;
    }
    HMODULE dll = nullptr;
    if (std::strcmp(argv[1], "-") != 0) {
        dll = LoadLibraryA(argv[1]);
        const auto start = dll ? reinterpret_cast<bool (*)()>(GetProcAddress(dll, "PadFeedStart")) : nullptr;
        if (!start || !start()) {
            std::puts("start failed");
            return 3;
        }
    }
    XINPUT_STATE s{};
    for (DWORD i = 1; i < 4; ++i) {
        std::printf("slot %lu %lu\n", i, XInputGetState(i, &s));
    }
    DWORD lastResult = 0xFFFFFFFF, lastPacket = 0;
    const auto end = GetTickCount64() + std::strtoull(argv[2], nullptr, 10);
    while (GetTickCount64() < end) {
        s = {};
        const DWORD r = XInputGetState(0, &s);
        if (r != lastResult || s.dwPacketNumber != lastPacket) {
            std::printf("pad %lu %04X %u %u %lu\n", r, s.Gamepad.wButtons, s.Gamepad.bLeftTrigger, s.Gamepad.bRightTrigger,
                        s.dwPacketNumber);
            std::fflush(stdout);
            lastResult = r;
            lastPacket = s.dwPacketNumber;
        }
        Sleep(5);
    }
    if (dll) {
        reinterpret_cast<void (*)()>(GetProcAddress(dll, "PadFeedStop"))();
        std::printf("stopped %lu\n", XInputGetState(0, &s));
    }
    return 0;
}
