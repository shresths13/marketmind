#pragma once

#include "marketmind/reservations.hpp"
#include "order_book.hpp"

#include <memory>
#include <vector>

namespace marketmind {

class Market {
public:
    Market() = default;

    class Checkpoint {
    public:
        Checkpoint(const Checkpoint&) = default;
        Checkpoint& operator=(const Checkpoint&) = delete;

    private:
        friend class Market;

        Checkpoint(
            hft::OrderBookSnapshot exchange,
            const Ledger& ledger,
            const ReservationBook& reservations
        );

        hft::OrderBookSnapshot exchange_;
        Ledger ledger_;
        ReservationBook reservations_;
    };

    [[nodiscard]] Checkpoint checkpoint() const;

    void restore(const Checkpoint& checkpoint);


    Market(const Market&) = delete;
    Market& operator=(const Market&) = delete;

    void register_agent(AgentId id, Account initial);

    [[nodiscard]] std::vector<hft::Trade> submit(
        AgentId owner,
        const hft::Order& order
    );

    bool cancel(AgentId owner, hft::OrderId id);

    [[nodiscard]] Account account(AgentId id) const {
        return state_->ledger.account(id);
    }

    [[nodiscard]] Account available(AgentId id) const {
        return state_->reservations.available(
            id,
            state_->ledger
        );
    }

    [[nodiscard]] bool is_active(hft::OrderId id) const {
        return state_->exchange->is_active(id);
    }

    [[nodiscard]] bool ledger_reconciles() const {
        return state_->ledger.reconciles();
    }

    [[nodiscard]] hft::OrderBookSnapshot
    exchange_snapshot() const {
        return state_->exchange->snapshot();
    }

private:
    struct State {
        std::unique_ptr<hft::OrderBook> exchange =
            std::make_unique<hft::OrderBook>();

        Ledger ledger;
        ReservationBook reservations;
    };

    [[nodiscard]] std::unique_ptr<State>
    staged_state() const;

    std::unique_ptr<State> state_ =
        std::make_unique<State>();
};

} // namespace marketmind
