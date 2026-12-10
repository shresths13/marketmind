#pragma once

#include "marketmind/market.hpp"
#include "marketmind/event_scheduler.hpp"

#include <memory>
#include <optional>
#include <vector>

namespace marketmind {

enum class EventOutcome {
    Submitted,
    Cancelled,
    CancellationRejected,
    InvalidOrder,
    UnknownAgent,
    ArithmeticOverflow
};

struct EventResult {
    Event event;
    EventOutcome outcome;
    std::vector<hft::Trade> trades;
};

class Simulation {
public:
    class Checkpoint {
    public:
        Checkpoint(const Checkpoint&) = default;
        Checkpoint& operator=(const Checkpoint&) = delete;

    private:
        friend class Simulation;

        Checkpoint(
            const Market& market,
            const EventScheduler& scheduler,
            bool started
        );

        Market::Checkpoint market_;
        EventScheduler scheduler_;
        bool started_;
    };

    [[nodiscard]] Checkpoint checkpoint() const;

    [[nodiscard]] static std::unique_ptr<Simulation>
    from_checkpoint(const Checkpoint& checkpoint);

    void register_agent(AgentId id, Account initial);

    EventKey schedule(
        Timestamp timestamp,
        std::uint32_t priority,
        EventPayload payload
    );

    [[nodiscard]] std::optional<EventResult> step();

    [[nodiscard]] const Market& market() const noexcept {
        return market_;
    }

    [[nodiscard]] Timestamp now() const noexcept {
        return scheduler_.now();
    }

    [[nodiscard]] std::size_t pending() const noexcept {
        return scheduler_.pending();
    }

private:
    Market market_;
    EventScheduler scheduler_;
    bool started_ = false;
};

} // namespace marketmind
