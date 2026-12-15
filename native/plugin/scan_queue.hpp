// The plugin's request book-keeping, kept apart from Main.cpp so it builds and is tested without RED4ext
// (tests/test_native_savereader.py, through savereader_cli --queue). Not thread-safe: Main.cpp holds one mutex around it.
#pragma once

#include <cstddef>
#include <cstdint>
#include <deque>
#include <map>
#include <string>

#include "../savereader/scan.hpp"

namespace ctsave {

struct ScanJob {
    int32_t ticket = 0;
    SaveQuery query;
};

class ScanQueue {
public:
    static constexpr size_t kMaxQueued = 1;     // one row is highlighted at a time: only the newest waiting request is kept
    static constexpr size_t kMaxResults = 256;  // finished results not yet taken: the oldest go first

    // A new ticket (from 1). Past kMaxQueued waiting jobs, the oldest are dropped and answered "superseded".
    int32_t Push(const SaveQuery& query);
    // The oldest waiting job, if any.
    bool Pop(ScanJob& out);
    bool Empty() const { return queue_.empty(); }
    size_t Queued() const { return queue_.size(); }    // diagnostics only
    size_t Results() const { return results_.size(); }  // finished and not yet taken
    void Finish(int32_t ticket, const std::string& json);
    // The result once ready, then never again; "" while pending or for an unknown ticket.
    std::string Take(int32_t ticket);

private:
    std::deque<ScanJob> queue_;
    std::map<int32_t, std::string> results_;
    int32_t next_ = 1;
};

}  // namespace ctsave
