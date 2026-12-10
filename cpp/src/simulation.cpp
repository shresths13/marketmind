#include "marketmind/simulation.hpp"

#include <stdexcept>
#include <utility>

namespace marketmind {

void Simulation::register_agent(
    AgentId id,
    Account initial
) {
    if (started_) {
        throw std::logic_error(
            "Cannot register agents after simulation starts"
        );
    }

    market_.register_agent(id, initial);
}

EventKey Simulation::schedule(
    Timestamp timestamp,
    std::uint32_t priority,
    EventPayload payload
) {
    return scheduler_.schedule(
        timestamp,
        priority,
        std::move(payload)
    );
}

std::optional<EventResult> Simulation::step() {
    const auto next = scheduler_.peek_next();

    if (!next) {
        return std::nullopt;
    }

    EventResult result{
        *next,
        EventOutcome::Submitted,
        {}
    };

    if (const auto* submit =
            std::get_if<SubmitOrder>(&next->payload)) {

        try {
            result.trades = market_.submit(
                submit->agent_id,
                submit->order
            );

        } catch (const std::invalid_argument&) {
            result.outcome = EventOutcome::InvalidOrder;

        } catch (const std::out_of_range&) {
            result.outcome = EventOutcome::UnknownAgent;

        } catch (const std::overflow_error&) {
            result.outcome = EventOutcome::ArithmeticOverflow;
        }

    } else {
        const auto& cancel =
            std::get<CancelOrder>(next->payload);

        result.outcome = market_.cancel(
            cancel.agent_id,
            cancel.order_id
        )
            ? EventOutcome::Cancelled
            : EventOutcome::CancellationRejected;
    }

    // Expected rejections still consume their event.
    // Unexpected exceptions leave the event queued.

    static_cast<void>(scheduler_.pop_next());

    started_ = true;

    return result;
}

} // namespace marketmind
