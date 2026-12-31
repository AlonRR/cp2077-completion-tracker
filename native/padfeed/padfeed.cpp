// A pretend controller for tests in the game. TEST ONLY: never in a release zip, and no part of CompletionTracker.dll.
//
// The game reads controllers through one imported function, XINPUT9_1_0!XInputGetState. This RED4ext plugin points that import
// at Fake(), which reports a controller in slot 0 whose buttons come from shared memory. scripts/pad_press.ps1 writes them from
// outside. While no script has switched the controller on, the call goes to the real function, so a real controller works.
// It writes one file, CtPadFeed.log beside the DLL: which module the import pointed at before and after. Buttons and triggers only: the sticks stay at rest. No driver, no Windows or Steam setting, nothing left behind.
//
// A press and the switching on carry their own end times, so a script that dies leaves neither a button held nor the real
// controller shut out.
#include <windows.h>

#include <cstdint>
#include <cstdio>
#include <cstring>

namespace {
// XInput's own layouts, written out so that no XInput header or library is needed.
struct Pad {
    WORD buttons;
    BYTE leftTrigger, rightTrigger;
    SHORT leftX, leftY, rightX, rightY;
};
struct State {
    DWORD packet;
    Pad pad;
};
using GetState = DWORD(WINAPI*)(DWORD, State*);

// Shared with scripts/pad_press.ps1, which knows these offsets. The script writes `until` first and `buttons` last.
struct Feed {
    uint32_t magic;             // 0: kMagic once the import is replaced
    volatile LONG buttons;      // 4: XInput button bits to hold
    volatile LONG64 until;      // 8: GetTickCount64 at which they are let go
    volatile LONG calls;        // 16: times the game asked for slot 0, answered here or not
    volatile LONG pressedCalls; // 20: times it was told that a button is down
    volatile LONG patched;      // 24: 1 while the import still points here, read again every 256 calls
    volatile LONG triggers;     // 28: how far the triggers are pulled, left in bits 0-7, right in bits 8-15
    volatile LONG64 onUntil;    // 32: GetTickCount64 until which this controller stands in for the real ones
};
static_assert(sizeof(Feed) == 40);

constexpr uint32_t kMagic = 0x44504354;  // "TCPD"
constexpr wchar_t kName[] = L"Local\\CtPadFeed";

Feed* gFeed = nullptr;
void** gSlot = nullptr;
void* gOriginal = nullptr;
DWORD gPacket = 1;
LONG gLast = 0;

DWORD WINAPI Fake(DWORD index, State* state) {
    const auto now = static_cast<LONG64>(GetTickCount64());
    if (index == 0 && (InterlockedIncrement(&gFeed->calls) & 0xFF) == 0) {
        gFeed->patched = *gSlot == reinterpret_cast<void*>(&Fake) ? 1 : 0;
    }
    if (now >= gFeed->onUntil) {
        return reinterpret_cast<GetState>(gOriginal)(index, state);
    }
    if (index != 0 || !state) {
        return ERROR_DEVICE_NOT_CONNECTED;
    }
    const auto held = now < gFeed->until;
    const WORD buttons = held ? static_cast<WORD>(gFeed->buttons) : 0;
    const LONG triggers = held ? gFeed->triggers & 0xFFFF : 0;
    const LONG all = (triggers << 16) | buttons;
    if (all != gLast) {
        gLast = all;
        ++gPacket;
    }
    if (all) {
        InterlockedIncrement(&gFeed->pressedCalls);
    }
    std::memset(state, 0, sizeof(*state));
    state->packet = gPacket;
    state->pad.buttons = buttons;
    state->pad.leftTrigger = static_cast<BYTE>(triggers & 0xFF);
    state->pad.rightTrigger = static_cast<BYTE>(triggers >> 8);
    return ERROR_SUCCESS;
}

// The place in the program's import table that holds the address of XInputGetState; null when it has none.
void** FindImport(BYTE* base) {
    const auto dos = reinterpret_cast<IMAGE_DOS_HEADER*>(base);
    const auto nt = reinterpret_cast<IMAGE_NT_HEADERS*>(base + dos->e_lfanew);
    const auto dir = nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT];
    if (!dir.VirtualAddress) {
        return nullptr;
    }
    for (auto d = reinterpret_cast<IMAGE_IMPORT_DESCRIPTOR*>(base + dir.VirtualAddress); d->Name; ++d) {
        if (_strnicmp(reinterpret_cast<char*>(base + d->Name), "XINPUT", 6) != 0 || !d->OriginalFirstThunk) {
            continue;
        }
        auto name = reinterpret_cast<IMAGE_THUNK_DATA*>(base + d->OriginalFirstThunk);
        auto slot = reinterpret_cast<void**>(base + d->FirstThunk);
        for (; name->u1.AddressOfData; ++name, ++slot) {
            if (IMAGE_SNAP_BY_ORDINAL(name->u1.Ordinal)) {
                continue;
            }
            const auto byName = reinterpret_cast<IMAGE_IMPORT_BY_NAME*>(base + name->u1.AddressOfData);
            if (std::strcmp(byName->Name, "XInputGetState") == 0) {
                return slot;
            }
        }
    }
    return nullptr;
}

// "<when>: <module>+<offset>" for the function the import points at, one line in CtPadFeed.log beside the DLL.
void Log(const char* when, bool fresh) {
    char path[MAX_PATH]{}, owner[MAX_PATH] = "no module";
    HMODULE self = nullptr, module = nullptr;
    constexpr DWORD kFlags = GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT;
    GetModuleHandleExA(kFlags, reinterpret_cast<LPCSTR>(&Log), &self);
    const auto length = GetModuleFileNameA(self, path, MAX_PATH);
    const auto slash = std::strrchr(path, '\\');
    if (!length || !slash || slash - path > MAX_PATH - 20) {
        return;
    }
    std::memcpy(slash + 1, "CtPadFeed.log", 14);
    const auto target = gSlot ? *gSlot : nullptr;
    if (target && GetModuleHandleExA(kFlags, static_cast<LPCSTR>(target), &module)) {
        GetModuleFileNameA(module, owner, MAX_PATH);
    }
    const auto name = std::strrchr(owner, '\\');
    if (const auto file = std::fopen(path, fresh ? "w" : "a")) {
        std::fprintf(file, "%s: %s+0x%llX, asked %ld times, %ld with a button down\n", when, name ? name + 1 : owner,
                     module ? static_cast<unsigned long long>(static_cast<BYTE*>(target) - reinterpret_cast<BYTE*>(module)) : 0ULL,
                     gFeed ? gFeed->calls : 0L, gFeed ? gFeed->pressedCalls : 0L);
        std::fclose(file);
    }
}

bool Point(void* to) {
    DWORD old = 0;
    if (!VirtualProtect(gSlot, sizeof(void*), PAGE_READWRITE, &old)) {
        return false;
    }
    InterlockedExchangePointer(gSlot, to);
    VirtualProtect(gSlot, sizeof(void*), old, &old);
    return true;
}
}  // namespace

// The two calls the test host makes; Main uses the same ones.
extern "C" __declspec(dllexport) bool PadFeedStart() {
    gSlot = FindImport(reinterpret_cast<BYTE*>(GetModuleHandleW(nullptr)));
    Log(gSlot ? "import before" : "no XInputGetState import", true);
    if (!gSlot) {
        return false;
    }
    const auto map = CreateFileMappingW(INVALID_HANDLE_VALUE, nullptr, PAGE_READWRITE, 0, sizeof(Feed), kName);
    if (!map) {
        return false;
    }
    gFeed = static_cast<Feed*>(MapViewOfFile(map, FILE_MAP_ALL_ACCESS, 0, 0, sizeof(Feed)));
    if (!gFeed) {
        return false;
    }
    std::memset(gFeed, 0, sizeof(Feed));
    gOriginal = *gSlot;
    if (!Point(reinterpret_cast<void*>(&Fake))) {
        return false;
    }
    gFeed->patched = 1;
    gFeed->magic = kMagic;
    Log("import after", false);
    return true;
}

// The memory stays mapped: a call may still be inside Fake().
extern "C" __declspec(dllexport) void PadFeedStop() {
    Log("import at the end", false);
    if (gSlot && gOriginal && *gSlot == reinterpret_cast<void*>(&Fake)) {
        Point(gOriginal);
        gFeed->patched = 0;
    }
}

#ifndef PADFEED_NO_RED4EXT
#include <RED4ext/RED4ext.hpp>

RED4EXT_C_EXPORT bool RED4EXT_CALL Main(RED4ext::v1::PluginHandle, RED4ext::v1::EMainReason aReason, const RED4ext::v1::Sdk*) {
    if (aReason == RED4ext::v1::EMainReason::Load) {
        return PadFeedStart();
    }
    PadFeedStop();
    return true;
}

RED4EXT_C_EXPORT void RED4EXT_CALL Query(RED4ext::v1::PluginInfo* aInfo) {
    aInfo->name = L"CtPadFeed (test only)";
    aInfo->author = L"cp2077-completion-tracker";
    aInfo->version = RED4EXT_V1_SEMVER(0, 1, 0);
    aInfo->runtime = RED4EXT_V1_FILEVER(3, 0, 88, 65183);  // as native/plugin/Main.cpp
    aInfo->sdk = RED4EXT_V1_SDK_VERSION_CURRENT;
}

RED4EXT_C_EXPORT uint32_t RED4EXT_CALL Supports() {
    return RED4EXT_API_VERSION_1;
}
#endif
