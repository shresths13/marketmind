#include "marketmind/reservations.hpp"

#include <limits>
#include <stdexcept>

namespace marketmind {
namespace {

Cash cost(hft::Price price, hft::Quantity quantity) {
    if (price <= 0 || quantity == 0) {
        throw std::invalid_argument(
            "Invalid price or quantity"
        );
    }

    if (quantity > static_cast<hft::Quantity>(
            std::numeric_limits<Cash>::max() / price)) {
        throw std::overflow_error(
            "Reservation notional overflow"
        );
    }

    return price * static_cast<Cash>(quantity);
}

} // namespace

Account ReservationBook::reserved(AgentId owner) const {
    auto it = totals_.find(owner);

    return it == totals_.end()
        ? Account{0, 0}
        : it->second;
}

Account ReservationBook::available(
    AgentId owner,
    const Ledger& ledger
) const {
    const auto balance = ledger.account(owner);
    const auto locked = reserved(owner);

    if (locked.cash > balance.cash ||
        locked.inventory > balance.inventory) {
        throw std::logic_error(
            "Reservations exceed settled balance"
        );
    }

    return {
        balance.cash - locked.cash,
        balance.inventory - locked.inventory
    };
}

void ReservationBook::reserve(
    AgentId owner,
    const hft::Order& order,
    const Ledger& ledger
) {
    if (order.type != hft::OrderType::Limit ||
        (order.side != hft::Side::Buy &&
         order.side != hft::Side::Sell)) {
        throw std::invalid_argument(
            "Only valid limit orders supported"
        );
    }

    if (orders_.contains(order.id)) {
        throw std::invalid_argument(
            "Order already reserved"
        );
    }

    const Cash value = cost(
        order.price,
        order.quantity
    );

    const auto free = available(owner, ledger);

    const Account extra = order.side == hft::Side::Buy
        ? Account{value, 0}
        : Account{0, order.quantity};

    if (extra.cash > free.cash ||
        extra.inventory > free.inventory) {
        throw std::invalid_argument(
            "Insufficient unreserved balance"
        );
    }

    auto [it, inserted] = totals_.try_emplace(
        owner,
        Account{0, 0}
    );

    try {
        orders_.emplace(
            order.id,
            Reservation{
                owner,
                order.side,
                order.price,
                order.quantity
            }
        );
    } catch (...) {
        if (inserted) {
            totals_.erase(it);
        }
        throw;
    }

    it->second.cash += extra.cash;
    it->second.inventory += extra.inventory;
}

void ReservationBook::consume(
    hft::OrderId id,
    hft::Quantity quantity
) {
    auto& order = orders_.at(id);

    if (quantity == 0 || quantity > order.remaining) {
        throw std::invalid_argument(
            "Invalid fill quantity"
        );
    }

    auto total = totals_.find(order.owner);

    if (order.side == hft::Side::Buy) {
        total->second.cash -= cost(
            order.limit_price,
            quantity
        );
    } else {
        total->second.inventory -= quantity;
    }

    order.remaining -= quantity;

    if (order.remaining == 0) {
        orders_.erase(id);
    }

    if (total->second == Account{0, 0}) {
        totals_.erase(total);
    }
}

bool ReservationBook::cancel(
    AgentId owner,
    hft::OrderId id
) {
    auto it = orders_.find(id);

    if (it == orders_.end() ||
        it->second.owner != owner) {
        return false;
    }

    consume(id, it->second.remaining);

    return true;
}

} // namespace marketmind
