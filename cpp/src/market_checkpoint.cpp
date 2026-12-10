#include "marketmind/market.hpp"

#include <utility>

namespace marketmind {

Market::Checkpoint::Checkpoint(
    hft::OrderBookSnapshot exchange,
    const Ledger& ledger,
    const ReservationBook& reservations
)
    : exchange_(std::move(exchange)),
      ledger_(ledger),
      reservations_(reservations) {}

Market::Checkpoint Market::checkpoint() const {
    return Checkpoint{
        state_->exchange->snapshot(),
        state_->ledger,
        state_->reservations
    };
}

void Market::restore(const Checkpoint& checkpoint) {
    auto restored = std::make_unique<State>(State{
        hft::OrderBook::from_snapshot(checkpoint.exchange_),
        checkpoint.ledger_,
        checkpoint.reservations_
    });

    state_.swap(restored);
}

} // namespace marketmind
