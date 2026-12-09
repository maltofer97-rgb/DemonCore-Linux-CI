// Adapted from Hisha/mod-living-world RuntimeSignalManager (MIT).
// Copyright (c) 2026 Kevin Smith. See LICENSE.LivingWorld in this directory.
// Source blobs: header 9798de37bfe4c95dc5cfabb9b7c48058efea6096,
// implementation 28d80376f242f58f68037ae6d3ec4cc413cab04c.
// Portable first-stage adapter; not yet attached to worldserver hooks.
#pragma once
#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <unordered_map>
#include <vector>
namespace demoncore::living {
struct Signal {
    std::uint32_t id;
    std::uint64_t emittedAt;
};
enum class EmitResult { Inserted, Duplicate, Invalid, Capacity };
class RuntimeSignals {
public:
    explicit RuntimeSignals(std::size_t maxRuntimes, std::size_t maxSignals)
        : maxRuntimes_(maxRuntimes), maxSignals_(maxSignals) {}
    // Single world-thread ownership. Time is supplied by the caller for testing.
    EmitResult emit(std::uint64_t runtime, std::uint32_t signal, std::uint64_t now) {
        if (!runtime || !signal) return EmitResult::Invalid;
        auto it = signals_.find(runtime);
        if (it != signals_.end() && it->second.count(signal)) return EmitResult::Duplicate;
        if (!maxSignals_ || (it == signals_.end() && signals_.size() >= maxRuntimes_) ||
            (it != signals_.end() && it->second.size() >= maxSignals_))
            return EmitResult::Capacity;
        signals_[runtime].emplace(signal, Signal{signal, now});
        return EmitResult::Inserted;
    }
    bool has(std::uint64_t runtime, std::uint32_t signal) const {
        const auto it = signals_.find(runtime);
        return it != signals_.end() && it->second.count(signal);
    }
    std::vector<Signal> list(std::uint64_t runtime) const {
        std::vector<Signal> result;
        const auto it = signals_.find(runtime);
        if (it == signals_.end()) return result;
        for (const auto& item : it->second) result.push_back(item.second);
        std::sort(result.begin(), result.end(), [](const Signal& a, const Signal& b) {
            return a.emittedAt == b.emittedAt ? a.id < b.id : a.emittedAt < b.emittedAt;
        });
        return result;
    }
    void clear(std::uint64_t runtime) { signals_.erase(runtime); }
    void reset() { signals_.clear(); }
private:
    std::size_t maxRuntimes_, maxSignals_;
    std::unordered_map<std::uint64_t, std::unordered_map<std::uint32_t, Signal>> signals_;
};
}
