#include "marketmind/market.hpp"

#include <stdexcept>
#include <type_traits>
#include <utility>

namespace marketmind {

void Market::register_agent(
    AgentId id,
    Account initial
) {
    state_->ledger.register_agent(id, initial);
}

std::unique_ptr<Market::State>
Market::staged_state() const {
    return std::make_unique<State>(State{
        state_->exchange->clone_active_state(),
        state_->ledger,
        state_->reservations
    });
}

std::vector<hft::Trade> Market::submit(
    AgentId owner,
    const hft::Order& order
) {
    if (state_->exchange->seen_ids_.contains(order.id)) {
        throw std::invalid_argument("Duplicate order ID");
    }

    auto ledger = state_->ledger;
    auto reservations = state_->reservations;

    reservations.reserve(owner, order, ledger);

    // Matching is read-only until financial validation
    // has completed successfully.

    auto trades = state_->exchange->preview_limit(order);

    for (const auto& trade : trades) {
        const auto buy =
            reservations.reservation(trade.buy_order_id);

        const auto sell =
            reservations.reservation(trade.sell_order_id);

        if (buy.side != hft::Side::Buy ||
            sell.side != hft::Side::Sell ||
            trade.quantity == 0 ||
            trade.quantity > buy.remaining ||
            trade.quantity > sell.remaining ||
            trade.price > buy.limit_price ||
            trade.price < sell.limit_price) {
            throw std::logic_error(
                "Execution violated reservation constraints"
            );
        }

        if (buy.owner == sell.owner) {
            throw std::invalid_argument(
                "Self-trade would occur"
            );
        }

        ledger.settle({
            buy.owner,
            sell.owner,
            trade.price,
            trade.quantity
        });

        reservations.consume(
            trade.buy_order_id,
            trade.quantity
        );

        reservations.consume(
            trade.sell_order_id,
            trade.quantity
        );

        static_cast<void>(
            reservations.available(buy.owner, ledger)
        );

        static_cast<void>(
            reservations.available(sell.owner, ledger)
        );
    }

    if (!ledger.reconciles()) {
        throw std::logic_error(
            "Financial conservation violated"
        );
    }

    static_assert(
        std::is_nothrow_move_assignable_v<Ledger>
    );

    static_assert(
        std::is_nothrow_move_assignable_v<ReservationBook>
    );

    // Exchange commit prepares allocations before applying
    // fills. Publishing the financial state cannot throw.

    state_->exchange->commit_limit(order, trades);

    state_->ledger = std::move(ledger);
    state_->reservations = std::move(reservations);

    return trades;
}

bool Market::cancel(
    AgentId owner,
    hft::OrderId id
) {
    if (!state_->reservations.contains(id) ||
        state_->reservations.reservation(id).owner != owner) {
        return false;
    }

    auto staged = staged_state();

    if (!staged->exchange->cancel(id) ||
        !staged->reservations.cancel(owner, id)) {
        throw std::logic_error(
            "Exchange and reservation state disagree"
        );
    }

    state_->exchange->transfer_history_to(
        *staged->exchange,
        std::nullopt
    );

    state_.swap(staged);

    return true;
}

} // namespace marketmind
