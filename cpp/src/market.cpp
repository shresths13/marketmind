#include "marketmind/market.hpp"

#include <stdexcept>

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
    // All potentially failing operations occur on
    // an independent working state.

    if (state_->exchange->seen_ids_.contains(order.id)) {
        throw std::invalid_argument("Duplicate order ID");
    }

    auto staged = staged_state();

    staged->reservations.reserve(
        owner,
        order,
        staged->ledger
    );

    auto trades = staged->exchange->submit(order);

    for (const auto& trade : trades) {
        const auto buy =
            staged->reservations.reservation(
                trade.buy_order_id
            );

        const auto sell =
            staged->reservations.reservation(
                trade.sell_order_id
            );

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

        staged->ledger.settle({
            buy.owner,
            sell.owner,
            trade.price,
            trade.quantity
        });

        staged->reservations.consume(
            trade.buy_order_id,
            trade.quantity
        );

        staged->reservations.consume(
            trade.sell_order_id,
            trade.quantity
        );

        static_cast<void>(
            staged->reservations.available(
                buy.owner,
                staged->ledger
            )
        );

        static_cast<void>(
            staged->reservations.available(
                sell.owner,
                staged->ledger
            )
        );
    }

    if (!staged->ledger.reconciles()) {
        throw std::logic_error(
            "Financial conservation violated"
        );
    }

    // A single non-throwing pointer swap publishes
    // all exchange and accounting changes together.

    state_->exchange->transfer_history_to(
        *staged->exchange,
        order.id
    );

    state_.swap(staged);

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
