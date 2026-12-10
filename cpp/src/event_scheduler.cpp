#include "marketmind/event_scheduler.hpp"

#include <limits>
#include <stdexcept>
#include <utility>

namespace marketmind {

EventKey EventScheduler::schedule(
    Timestamp timestamp,
    std::uint32_t priority,
    EventPayload payload
) {
    if (next_sequence_ ==
        std::numeric_limits<std::uint64_t>::max()) {
        throw std::overflow_error(
            "Event sequence exhausted"
        );
    }

    const EventKey key{
        timestamp,
        priority,
        next_sequence_
    };

    if (last_key_ && key <= *last_key_) {
        throw std::invalid_argument(
            "Cannot schedule an event before the "
            "last processed event"
        );
    }

    queue_.push(Event{key, std::move(payload)});
    ++next_sequence_;

    return key;
}

std::optional<Event> EventScheduler::pop_next() {
    if (queue_.empty()) {
        return std::nullopt;
    }

    Event event = queue_.top();
    queue_.pop();

    last_key_ = event.key;

    return event;
}

} // namespace marketmind
