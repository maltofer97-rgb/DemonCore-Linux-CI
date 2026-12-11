#pragma once
#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <vector>

namespace demoncore::living {
// Single world-thread ownership. Occurrence identity = (eventId, dueAt).
// This scheduler admits signals only. Persistent transactional world actions
// must be supplied by a future database-backed consumer.
struct EventSchedule {
    std::uint32_t eventId;
    std::uint64_t firstAt;
    std::uint64_t interval;
    std::uint64_t catchup;
};
struct EventOccurrence {
    std::uint32_t eventId;
    std::uint64_t dueAt;
};
struct EventCheckpoint {
    std::uint32_t eventId;
    std::uint64_t lastConsumed;
};
class EventScheduler {
public:
    static constexpr std::size_t maxSchedules=128;
    static constexpr std::size_t maxAdmissionsPerTick=8;
    bool add(EventSchedule spec) {
        if (!spec.eventId || !spec.interval || spec.catchup>=spec.interval ||
            entries_.size()>=maxSchedules || find(spec.eventId)!=entries_.end()) return false;
        entries_.push_back({spec,std::nullopt});
        return true;
    }
    // Restore an externally persisted checkpoint before allowing ticks.
    bool restore(EventCheckpoint cp) {
        auto it=find(cp.eventId);
        if (it==entries_.end() || cp.lastConsumed<it->spec.firstAt ||
            (cp.lastConsumed-it->spec.firstAt)%it->spec.interval ||
            (it->last && cp.lastConsumed<*it->last)) return false;
        it->last=cp.lastConsumed;
        return true;
    }
    std::vector<EventCheckpoint> checkpoints() const {
        std::vector<EventCheckpoint> out;
        for (const auto& e:entries_) if (e.last) out.push_back({e.spec.eventId,*e.last});
        return out;
    }
    // No replay flood: only most recent occurrence, within grace. Old
    // occurrences are consumed even when expired. Clock rollback never replays.
    std::vector<EventOccurrence> tick(std::uint64_t now) {
        std::vector<EventOccurrence> out;
        if (entries_.empty()) return out;
        const auto n=entries_.size();
        std::size_t scanned=0;
        while (scanned<n && out.size()<maxAdmissionsPerTick) {
            auto& e=entries_[cursor_];
            cursor_=(cursor_+1)%n; ++scanned;
            if (now<e.spec.firstAt) continue;
            const auto due=now-(now-e.spec.firstAt)%e.spec.interval;
            if (e.last && due<=*e.last) continue;
            e.last=due;
            if (now-due<=e.spec.catchup) out.push_back({e.spec.eventId,due});
        }
        return out;
    }
    void clear() { entries_.clear();cursor_=0; }
private:
    struct Entry { EventSchedule spec;std::optional<std::uint64_t> last; };
    std::vector<Entry> entries_;
    std::size_t cursor_=0;
    std::vector<Entry>::iterator find(std::uint32_t id) {
        return std::find_if(entries_.begin(),entries_.end(),[id](const Entry& e){return e.spec.eventId==id;});
    }
};
}
