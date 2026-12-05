#include "scan_queue.hpp"

namespace ctsave {

int32_t ScanQueue::Push(const SaveQuery& query) {
    ScanJob job;
    job.ticket = next_++;
    if (next_ <= 0) next_ = 1;  // wrap, never 0 (0 means "no ticket" to the script side)
    job.query = query;
    queue_.push_back(job);
    while (queue_.size() > kMaxQueued) {
        Finish(queue_.front().ticket, "{\"ok\": false, \"error\": \"superseded\"}");
        queue_.pop_front();
    }
    return job.ticket;
}

bool ScanQueue::Pop(ScanJob& out) {
    if (queue_.empty()) return false;
    out = queue_.front();
    queue_.pop_front();
    return true;
}

void ScanQueue::Finish(int32_t ticket, const std::string& json) {
    results_[ticket] = json;
    while (results_.size() > kMaxResults) results_.erase(results_.begin());
}

std::string ScanQueue::Take(int32_t ticket) {
    auto it = results_.find(ticket);
    if (it == results_.end()) return std::string();
    std::string out = it->second;
    results_.erase(it);
    return out;
}

}  // namespace ctsave
