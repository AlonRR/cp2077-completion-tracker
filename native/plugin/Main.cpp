// CompletionTracker RED4ext plugin (D9 (b), docs/research/red4ext-plugin.md): reads the save a load-screen row points to,
// off the main thread, and hands back the sidecar JSON tracker/scan.py would write for it. Read only.
//
// Script side (global functions, called through Codeware's Reflection so the mod works when this DLL is absent):
//   CompletionTracker_PluginVersion() -> Int32
//   CompletionTracker_RequestScan(internalName: String, playthroughID: String, playTimeSeconds: Int64,
//                                 gameHasPhantomLiberty: Bool) -> Int32 ticket   (the last is IsEP1() of the running game)
//   CompletionTracker_TakeResult(ticket: Int32) -> String   "" while pending; then the JSON, once
//
// Safety: the worker thread touches no engine object; every native callback and the worker catch everything; the parser
// is bounds-checked and fuzzed (tests/test_native_savereader.py); the CRT is static (/MT).
#include <RED4ext/RED4ext.hpp>
#include <RED4ext/Scripting/Utils.hpp>

#include <ShlObj.h>

#include <atomic>
#include <chrono>
#include <cstdio>
#include <condition_variable>
#include <filesystem>
#include <mutex>
#include <string>
#include <thread>

#include "../savereader/scan.hpp"
#include "scan_queue.hpp"

namespace {

constexpr int32_t kPluginVersion = 1;

// Load-test diagnostics, OFF in every committed build: only scripts/build_plugin.ps1 -Diag defines CT_PLUGIN_DIAG. When on, each
// native's time on the calling (game) thread is measured and the script's once-a-second DiagNote writes the totals, with the
// queue state, to red4ext/plugins/CompletionTracker/ct_plugin_diag.log under the game folder. When off, none of it runs.
#ifdef CT_PLUGIN_DIAG
constexpr bool kDiag = true;
#else
constexpr bool kDiag = false;
#endif

std::mutex gMutex;  // guards gQueue, gStop, gWorkerStarted, gWorkerDone
std::condition_variable gWake;
ctsave::ScanQueue gQueue;
bool gStop = false;
bool gWorkerStarted = false;
bool gWorkerDone = false;  // set by the worker as it leaves; Unload waits on it, bounded
// The thread object is never destroyed: a joinable std::thread destroyed at exit ends the process, and Unload may not run
// before static destructors. It is detached once started.

struct NativeStat {
    std::atomic<uint64_t> calls{0}, maxUs{0}, winMaxUs{0}, totalUs{0}, lockMaxUs{0}, lockTotalUs{0};
};
NativeStat gStatVersion, gStatRequest, gStatTake;
std::atomic<uint64_t> gJobs{0}, gWorkerBusyUs{0}, gWorkerMaxUs{0};
std::atomic<int> gRunning{0};  // the worker is inside Work

uint64_t NowUs() {
    LARGE_INTEGER f, c;
    QueryPerformanceFrequency(&f);
    QueryPerformanceCounter(&c);
    return uint64_t(c.QuadPart) * 1000000ull / uint64_t(f.QuadPart);
}

void RaiseTo(std::atomic<uint64_t>& a, uint64_t v) {
    uint64_t cur = a.load(std::memory_order_relaxed);
    while (v > cur && !a.compare_exchange_weak(cur, v, std::memory_order_relaxed)) {
    }
}

// Times one native from entry to exit; AddLockWait records the part spent waiting for gMutex. No-ops unless kDiag.
class NativeTimer {
public:
    explicit NativeTimer(NativeStat& s) : s_(s), t0_(kDiag ? NowUs() : 0) {}
    ~NativeTimer() {
        if (!kDiag) return;
        uint64_t us = NowUs() - t0_;
        s_.calls.fetch_add(1, std::memory_order_relaxed);
        s_.totalUs.fetch_add(us, std::memory_order_relaxed);
        RaiseTo(s_.maxUs, us);
        RaiseTo(s_.winMaxUs, us);
    }
    uint64_t Mark() const { return kDiag ? NowUs() : 0; }
    void AddLockWait(uint64_t since) {
        if (!kDiag) return;
        uint64_t us = NowUs() - since;
        s_.lockTotalUs.fetch_add(us, std::memory_order_relaxed);
        RaiseTo(s_.lockMaxUs, us);
    }

private:
    NativeStat& s_;
    uint64_t t0_;
};

std::filesystem::path gGameRoot;  // the game folder, from this DLL's own path
std::filesystem::path gSavesDir;  // Saved Games\CD Projekt Red\Cyberpunk 2077

std::string ToUtf8(const std::wstring& w) {
    if (w.empty()) return std::string();
    int n = WideCharToMultiByte(CP_UTF8, 0, w.c_str(), int(w.size()), nullptr, 0, nullptr, nullptr);
    std::string s(size_t(n > 0 ? n : 0), '\0');
    if (n > 0) WideCharToMultiByte(CP_UTF8, 0, w.c_str(), int(w.size()), s.data(), n, nullptr, nullptr);
    return s;
}

std::string JsonEscape(const std::string& in) {
    std::string out;
    for (char c : in) {
        if (c == '"' || c == '\\') out += '\\';
        if (static_cast<unsigned char>(c) >= 0x20) out += c;
    }
    return out;
}

ctsave::Switches ReadModSwitches() {
    auto settings = gGameRoot / L"bin" / L"x64" / L"plugins" / L"cyber_engine_tweaks" / L"mods" / L"completion_tracker" /
                    L"settings.json";
    return ctsave::ReadSwitches(ToUtf8(settings.wstring()));
}

std::string Work(const ctsave::SaveQuery& q) {
    if (gSavesDir.empty()) return "{\"ok\": false, \"error\": \"the Saved Games folder was not found\"}";
    std::string folder = ctsave::FindSaveFolder(ToUtf8(gSavesDir.wstring()), q);
    if (folder.empty())
        return "{\"ok\": false, \"error\": \"no save folder matches this row (name '" + JsonEscape(q.internalName) +
               "', playthrough '" + JsonEscape(q.playthroughID) + "', play time " + std::to_string(q.playTimeSeconds) +
               " s)\"}";
    ctsave::Switches sw = ReadModSwitches();
    sw.gameHasPhantomLiberty = q.gameHasPhantomLiberty;
    return ctsave::ScanSaveFolder(ToUtf8((gSavesDir / std::filesystem::u8path(folder)).wstring()), sw);
}

void WorkerLoop() {
    // The read yields CPU and disk to the game's own menu loading (load test 1.2.1: a spinner that ran 73 s). Failure is ignored.
    SetThreadPriority(GetCurrentThread(), THREAD_MODE_BACKGROUND_BEGIN);
    for (;;) {
        ctsave::ScanJob r;
        {
            std::unique_lock<std::mutex> lock(gMutex);
            gWake.wait(lock, [] { return gStop || !gQueue.Empty(); });
            if (gStop) {
                gWorkerDone = true;
                gWake.notify_all();
                return;
            }
            gQueue.Pop(r);
        }
        std::string out;
        const uint64_t workStart = kDiag ? NowUs() : 0;
        if (kDiag) gRunning.store(1);
        try {
            out = Work(r.query);
        } catch (const std::exception& e) {
            out = std::string("{\"ok\": false, \"error\": \"") + JsonEscape(e.what()) + "\"}";
        } catch (...) {
            out = "{\"ok\": false, \"error\": \"unknown failure\"}";
        }
        if (kDiag) {
            uint64_t us = NowUs() - workStart;
            gJobs.fetch_add(1);
            gWorkerBusyUs.fetch_add(us);
            RaiseTo(gWorkerMaxUs, us);
            gRunning.store(0);
        }
        try {
            std::lock_guard<std::mutex> lock(gMutex);
            gQueue.Finish(r.ticket, out);
        } catch (...) {
        }
    }
}

void FindPaths() {
    wchar_t buf[MAX_PATH * 4] = {};
    HMODULE self = nullptr;
    if (GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                           reinterpret_cast<LPCWSTR>(&FindPaths), &self) &&
        GetModuleFileNameW(self, buf, DWORD(std::size(buf))) > 0) {
        // <game>/red4ext/plugins/CompletionTracker/CompletionTracker.dll
        gGameRoot = std::filesystem::path(buf).parent_path().parent_path().parent_path().parent_path();
    }
    PWSTR saved = nullptr;
    if (SUCCEEDED(SHGetKnownFolderPath(FOLDERID_SavedGames, KF_FLAG_DEFAULT, nullptr, &saved)) && saved != nullptr) {
        gSavesDir = std::filesystem::path(saved) / L"CD Projekt Red" / L"Cyberpunk 2077";
    }
    if (saved != nullptr) CoTaskMemFree(saved);
}

// ---- natives ------------------------------------------------------------------------------------------------------

void PluginVersion(RED4ext::IScriptable*, RED4ext::CStackFrame* aFrame, int32_t* aOut, const RED4ext::rtti::IType*) {
    NativeTimer timer(gStatVersion);
    aFrame->code++;  // ParamEnd
    if (aOut) *aOut = kPluginVersion;
}

void RequestScan(RED4ext::IScriptable*, RED4ext::CStackFrame* aFrame, int32_t* aOut, const RED4ext::rtti::IType*) {
    NativeTimer timer(gStatRequest);
    RED4ext::CString internalName;
    RED4ext::CString playthroughID;
    int64_t playTimeSeconds = 0;
    bool gameHasPhantomLiberty = false;
    RED4ext::GetParameter(aFrame, &internalName);
    RED4ext::GetParameter(aFrame, &playthroughID);
    RED4ext::GetParameter(aFrame, &playTimeSeconds);
    RED4ext::GetParameter(aFrame, &gameHasPhantomLiberty);
    aFrame->code++;  // ParamEnd
    int32_t ticket = 0;
    try {
        ctsave::SaveQuery q;
        q.internalName = internalName.c_str();
        q.playthroughID = playthroughID.c_str();
        q.playTimeSeconds = playTimeSeconds;
        q.gameHasPhantomLiberty = gameHasPhantomLiberty;
        const uint64_t waitFrom = timer.Mark();
        std::lock_guard<std::mutex> lock(gMutex);
        timer.AddLockWait(waitFrom);
        if (!gStop) {
            if (!gWorkerStarted) {
                std::thread(WorkerLoop).detach();
                gWorkerStarted = true;
            }
            ticket = gQueue.Push(q);
            gWake.notify_one();
        }
    } catch (...) {
        ticket = 0;
    }
    if (aOut) *aOut = ticket;
}

void TakeResult(RED4ext::IScriptable*, RED4ext::CStackFrame* aFrame, RED4ext::CString* aOut,
                const RED4ext::rtti::IType*) {
    NativeTimer timer(gStatTake);
    int32_t ticket = 0;
    RED4ext::GetParameter(aFrame, &ticket);
    aFrame->code++;  // ParamEnd
    std::string out;
    try {
        const uint64_t waitFrom = timer.Mark();
        std::lock_guard<std::mutex> lock(gMutex);
        timer.AddLockWait(waitFrom);
        out = gQueue.Take(ticket);
    } catch (...) {
        out.clear();
    }
    if (aOut) *aOut = RED4ext::CString(out.c_str());
}

// Diagnostics only (kDiag): one line to ct_plugin_diag.log, on the calling thread. "win_max_us" is the longest call since the
// previous line, "max_us" the longest since the game started.
void WriteDiagLine(const char* kind, int32_t openCount) {
    static FILE* file = nullptr;
    if (file == nullptr) {
        auto path = gGameRoot / L"red4ext" / L"plugins" / L"CompletionTracker" / L"ct_plugin_diag.log";
        if (_wfopen_s(&file, path.c_str(), L"ab") != 0 || file == nullptr) return;
    }
    const uint64_t t0 = NowUs();
    size_t queued = 0, results = 0;
    {
        std::lock_guard<std::mutex> lock(gMutex);
        queued = gQueue.Queued();
        results = gQueue.Results();
    }
    SYSTEMTIME st;
    GetLocalTime(&st);
    auto one = [](std::string& s, const char* name, NativeStat& n) {
        char b[256];
        std::snprintf(b, sizeof b, " | %s calls=%llu max_us=%llu win_max_us=%llu total_us=%llu lock_max_us=%llu lock_total_us=%llu", name,
                      (unsigned long long)n.calls.load(), (unsigned long long)n.maxUs.load(),
                      (unsigned long long)n.winMaxUs.exchange(0), (unsigned long long)n.totalUs.load(),
                      (unsigned long long)n.lockMaxUs.load(), (unsigned long long)n.lockTotalUs.load());
        s += b;
    };
    char head[256];
    std::snprintf(head, sizeof head,
                  "[CTP] %02d:%02d:%02d.%03d %.16s open=%d queued=%zu running=%d results=%zu jobs=%llu worker_busy_us=%llu worker_max_us=%llu",
                  st.wHour, st.wMinute, st.wSecond, st.wMilliseconds, kind, int(openCount), queued, gRunning.load(), results,
                  (unsigned long long)gJobs.load(), (unsigned long long)gWorkerBusyUs.load(),
                  (unsigned long long)gWorkerMaxUs.load());
    std::string line = head;
    one(line, "RequestScan", gStatRequest);
    one(line, "TakeResult", gStatTake);
    one(line, "PluginVersion", gStatVersion);
    char tail[64];
    std::snprintf(tail, sizeof tail, " | log_us=%llu\n", (unsigned long long)(NowUs() - t0));
    line += tail;
    std::fwrite(line.data(), 1, line.size(), file);
    std::fflush(file);
}

// CompletionTracker_DiagNote(kind, openCount) -> 1 when this build logs, else 0 and nothing done.
void DiagNote(RED4ext::IScriptable*, RED4ext::CStackFrame* aFrame, int32_t* aOut, const RED4ext::rtti::IType*) {
    RED4ext::CString kind;
    int32_t openCount = 0;
    RED4ext::GetParameter(aFrame, &kind);
    RED4ext::GetParameter(aFrame, &openCount);
    aFrame->code++;  // ParamEnd
    if (kDiag) {
        try {
            WriteDiagLine(kind.c_str(), openCount);
        } catch (...) {
        }
    }
    if (aOut) *aOut = kDiag ? 1 : 0;
}

// CompletionTracker_CountSwitches() -> the settings a scan would count with now (ctsave::SwitchSignature), "" when unreadable.
void CountSwitches(RED4ext::IScriptable*, RED4ext::CStackFrame* aFrame, RED4ext::CString* aOut,
                   const RED4ext::rtti::IType*) {
    aFrame->code++;  // ParamEnd
    std::string out;
    try {
        out = ctsave::SwitchSignature(ReadModSwitches());
    } catch (...) {
        out.clear();
    }
    if (aOut) *aOut = RED4ext::CString(out.c_str());
}

template <typename T>
void Register(RED4ext::CRTTISystem* rtti, const char* name, RED4ext::NativeFunction<T> fn, const char* ret,
              std::initializer_list<std::pair<const char*, const char*>> params) {
    auto func = RED4ext::CGlobalFunction::Create(name, name, fn);
    func->flags = {.isNative = true, .isStatic = true};
    for (auto& p : params) func->AddParam(p.first, p.second);
    func->SetReturnType(ret);
    rtti->RegisterFunction(func);
}

}  // namespace

RED4EXT_C_EXPORT void RED4EXT_CALL RegisterTypes() {}

RED4EXT_C_EXPORT void RED4EXT_CALL PostRegisterTypes() {
    auto rtti = RED4ext::CRTTISystem::Get();
    Register(rtti, "CompletionTracker_PluginVersion", &PluginVersion,
             "Int32", {});
    Register(rtti, "CompletionTracker_RequestScan", &RequestScan,
             "Int32", {{"String", "internalName"}, {"String", "playthroughID"}, {"Int64", "playTimeSeconds"},
                       {"Bool", "gameHasPhantomLiberty"}});
    Register(rtti, "CompletionTracker_TakeResult", &TakeResult,
             "String", {{"Int32", "ticket"}});
    Register(rtti, "CompletionTracker_CountSwitches", &CountSwitches,
             "String", {});
    Register(rtti, "CompletionTracker_DiagNote", &DiagNote,
             "Int32", {{"String", "kind"}, {"Int32", "openCount"}});
}

RED4EXT_C_EXPORT bool RED4EXT_CALL Main(RED4ext::v1::PluginHandle aHandle, RED4ext::v1::EMainReason aReason,
                                        const RED4ext::v1::Sdk* aSdk) {
    RED4EXT_UNUSED_PARAMETER(aHandle);
    RED4EXT_UNUSED_PARAMETER(aSdk);
    switch (aReason) {
    case RED4ext::v1::EMainReason::Load: {
        FindPaths();
        auto rtti = RED4ext::CRTTISystem::Get();
        rtti->AddRegisterCallback(RegisterTypes);
        rtti->AddPostRegisterCallback(PostRegisterTypes);
        break;
    }
    case RED4ext::v1::EMainReason::Unload: {
        {
            std::lock_guard<std::mutex> lock(gMutex);
            gStop = true;
        }
        gWake.notify_all();
        // Wait for the worker to leave (a scan in progress takes well under a second), at most 2 s: if Unload ever ran
        // under the loader lock, a thread's exit could not finish and an unbounded join would hang the game's exit.
        {
            std::unique_lock<std::mutex> lock(gMutex);
            gWake.wait_for(lock, std::chrono::seconds(2), [] { return !gWorkerStarted || gWorkerDone; });
        }
        break;
    }
    }
    return true;
}

RED4EXT_C_EXPORT void RED4EXT_CALL Query(RED4ext::v1::PluginInfo* aInfo) {
    aInfo->name = L"CompletionTracker";
    aInfo->author = L"cp2077-completion-tracker";
    aInfo->version = RED4EXT_V1_SEMVER(1, 3, 0);
    // Pinned to patch 2.51's exe (RED4ext 1.32.0's minimum), written as the file version so a later SDK head that
    // renames its constant cannot change it. After a game patch the loader skips the plugin and the mod falls back to
    // sidecars, rather than running with layouts that may have moved. Whether 2.51 kept the layouts the SDK headers
    // hold is shown only by a load test.
    aInfo->runtime = RED4EXT_V1_FILEVER(3, 0, 88, 65183);
    aInfo->sdk = RED4EXT_V1_SDK_VERSION_CURRENT;
}

RED4EXT_C_EXPORT uint32_t RED4EXT_CALL Supports() {
    return RED4EXT_API_VERSION_1;
}
