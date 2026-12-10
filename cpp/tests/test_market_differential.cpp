#include "marketmind/market.hpp"

#include <iostream>
#include <memory>
#include <random>
#include <stdexcept>
#include <tuple>
#include <utility>
#include <vector>

using namespace marketmind;
using namespace hft;

void require(bool ok, const char* message) {
    if (!ok) {
        throw std::runtime_error(message);
    }
}

class ReferenceMarket {
public:
    void register_agent(AgentId id, Account account) {
        ledger_.register_agent(id, account);
    }

    std::vector<Trade> submit(
        AgentId owner,
        const Order& order
    ) {
        auto exchange =
            OrderBook::from_snapshot(exchange_->snapshot());

        auto ledger = ledger_;
        auto reservations = reservations_;

        reservations.reserve(owner, order, ledger);

        auto trades = exchange->submit(order);

        for (const auto& trade : trades) {
            auto buy = reservations.reservation(
                trade.buy_order_id
            );

            auto sell = reservations.reservation(
                trade.sell_order_id
            );

            ledger.settle({
                buy.owner,
                sell.owner,
                trade.price,
                trade.quantity
            });

            reservations.consume(
                trade.buy_order_id, trade.quantity
            );

            reservations.consume(
                trade.sell_order_id, trade.quantity
            );

            static_cast<void>(
                reservations.available(buy.owner, ledger)
            );

            static_cast<void>(
                reservations.available(sell.owner, ledger)
            );
        }

        require(
            ledger.reconciles(),
            "Reference ledger failed"
        );

        exchange_ = std::move(exchange);
        ledger_ = std::move(ledger);
        reservations_ = std::move(reservations);

        return trades;
    }

    bool cancel(AgentId owner, OrderId id) {
        if (!reservations_.contains(id) ||
            reservations_.reservation(id).owner != owner) {
            return false;
        }

        require(
            exchange_->cancel(id),
            "Reference exchange cancellation failed"
        );

        require(
            reservations_.cancel(owner, id),
            "Reference reservation cancellation failed"
        );

        return true;
    }

    Account account(AgentId id) const {
        return ledger_.account(id);
    }

    Account available(AgentId id) const {
        return reservations_.available(id, ledger_);
    }

    OrderBookSnapshot exchange_snapshot() const {
        return exchange_->snapshot();
    }

private:
    std::unique_ptr<OrderBook> exchange_ =
        std::make_unique<OrderBook>();

    Ledger ledger_;
    ReservationBook reservations_;
};

using Fill = std::tuple<OrderId, OrderId, Price, Quantity>;

struct Outcome {
    int status;
    std::vector<Fill> fills;

    bool operator==(const Outcome&) const = default;
};

template<class M>
Outcome submit(M& market, AgentId agent, const Order& order) {
    try {
        auto trades = market.submit(agent, order);

        Outcome result{0, {}};

        for (const auto& trade : trades) {
            result.fills.emplace_back(
                trade.buy_order_id,
                trade.sell_order_id,
                trade.price,
                trade.quantity
            );
        }

        return result;

    } catch (const std::invalid_argument&) {
        return {1, {}};

    } catch (const std::out_of_range&) {
        return {2, {}};

    } catch (const std::overflow_error&) {
        return {3, {}};
    }
}

auto fields(const Order& order) {
    return std::make_tuple(
        order.id,
        order.side,
        order.type,
        order.price,
        order.quantity
    );
}

void compare(
    const Market& candidate,
    const ReferenceMarket& reference
) {
    const auto actual = candidate.exchange_snapshot();
    const auto expected = reference.exchange_snapshot();

    require(
        actual.seen_ids == expected.seen_ids,
        "Historical ID mismatch"
    );

    require(
        actual.resting_orders.size() ==
            expected.resting_orders.size(),
        "Resting order count mismatch"
    );

    for (std::size_t i = 0;
         i < actual.resting_orders.size();
         ++i) {
        require(
            fields(actual.resting_orders[i]) ==
                fields(expected.resting_orders[i]),
            "Order book or FIFO mismatch"
        );
    }

    for (AgentId id = 1; id <= 4; ++id) {
        require(
            candidate.account(id) == reference.account(id),
            "Financial balance mismatch"
        );

        require(
            candidate.available(id) == reference.available(id),
            "Reservation mismatch"
        );
    }

    require(
        candidate.ledger_reconciles(),
        "Candidate conservation failed"
    );
}

void run(std::uint32_t seed) {
    Market candidate;
    ReferenceMarket reference;

    for (AgentId id = 1; id <= 4; ++id) {
        candidate.register_agent(id, {1000000, 5000});
        reference.register_agent(id, {1000000, 5000});
    }

    // Populate the market with substantial resting depth.

    for (OrderId id = 1; id <= 128; ++id) {
        Order order{
            id,
            Side::Buy,
            OrderType::Limit,
            80,
            1
        };

        require(
            submit(candidate, 4, order) ==
                submit(reference, 4, order),
            "Initial depth mismatch"
        );
    }

    std::mt19937 rng(seed);
    OrderId next_id = 129;

    for (int i = 0; i < 1500; ++i) {
        AgentId agent = 1 + rng() % 4;

        if (rng() % 4 == 0) {
            OrderId id = 1 + rng() % next_id;

            require(
                candidate.cancel(agent, id) ==
                    reference.cancel(agent, id),
                "Cancellation outcome mismatch"
            );

        } else {
            const OrderId id = rng() % 10 == 0
                ? 1 + rng() % (next_id - 1)
                : next_id++;

            Order order{
                id,
                rng() % 2 ? Side::Buy : Side::Sell,
                OrderType::Limit,
                static_cast<Price>(85 + rng() % 31),
                1 + rng() % 20
            };

            // Invalid order quantities and prices.
            // Keep agent valid when testing duplicate IDs
            // so rejection precedence is not ambiguous.

            if (rng() % 20 == 0) {
                order.quantity = 0;
            }

            if (rng() % 20 == 0) {
                order.price = 0;
            }

            require(
                submit(candidate, agent, order) ==
                    submit(reference, agent, order),
                "Submission or execution mismatch"
            );
        }

        compare(candidate, reference);
    }
}

int main() {
    try {
        for (std::uint32_t seed : {42, 123, 2026, 9999}) {
            run(seed);

            std::cout
                << "Differential seed "
                << seed << " passed\n";
        }

        std::cout
            << "6000 randomized market operations matched\n"
            << "Exchange, accounting, reservations, "
            << "and outcomes verified\n";

        return 0;

    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << '\n';
        return 1;
    }
}
