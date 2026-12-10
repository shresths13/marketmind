#pragma once

#include "marketmind/ledger.hpp"
#include <map>

namespace marketmind {

struct Reservation {
    AgentId owner;
    hft::Side side;
    hft::Price limit_price;
    hft::Quantity remaining;
};

class ReservationBook {
public:
    void reserve(
        AgentId owner,
        const hft::Order& order,
        const Ledger& ledger
    );

    void consume(
        hft::OrderId id,
        hft::Quantity quantity
    );

    bool cancel(AgentId owner, hft::OrderId id);

    [[nodiscard]] Account reserved(AgentId owner) const;

    [[nodiscard]] Account available(
        AgentId owner,
        const Ledger& ledger
    ) const;

    [[nodiscard]] Reservation reservation(
        hft::OrderId id
    ) const {
        return orders_.at(id);
    }

    [[nodiscard]] bool contains(hft::OrderId id) const {
        return orders_.contains(id);
    }

private:
    std::map<hft::OrderId, Reservation> orders_;
    std::map<AgentId, Account> totals_;
};

} // namespace marketmind
