#include "marketmind/reservations.hpp"

#include <iostream>
#include <limits>
#include <random>
#include <stdexcept>

using namespace marketmind;
using namespace hft;

void require(bool ok, const char* message) {
    if (!ok) {
        throw std::runtime_error(message);
    }
}

template<class E, class F>
void rejects(F action) {
    try {
        action();
    } catch (const E&) {
        return;
    }

    throw std::runtime_error("Expected rejection");
}

Order limit(OrderId id, Side side, Price p, Quantity q) {
    return {id, side, OrderType::Limit, p, q};
}

int main() {
    try {
        Ledger ledger;

        ledger.register_agent(1, {10000, 0});
        ledger.register_agent(2, {0, 100});

        ReservationBook book;

        // Prevent cash double-spending.

        book.reserve(
            1, limit(1, Side::Buy, 100, 70), ledger
        );

        rejects<std::invalid_argument>([&] {
            book.reserve(
                1, limit(2, Side::Buy, 100, 40), ledger
            );
        });

        require(
            book.available(1, ledger) == Account{3000, 0},
            "Buy capacity"
        );

        book.reserve(
            1, limit(2, Side::Buy, 100, 30), ledger
        );

        // Cancellation authorization.

        require(!book.cancel(2, 1), "Foreign cancellation");
        require(book.cancel(1, 1), "Cancellation failed");
        require(!book.cancel(1, 1), "Duplicate cancellation");

        require(
            book.available(1, ledger) == Account{7000, 0},
            "Cancel release"
        );

        // Prevent inventory double-spending.

        book.reserve(
            2, limit(3, Side::Sell, 100, 80), ledger
        );

        rejects<std::invalid_argument>([&] {
            book.reserve(
                2, limit(4, Side::Sell, 100, 21), ledger
            );
        });

        require(
            book.available(2, ledger) == Account{0, 20},
            "Sell capacity"
        );

        require(
            book.cancel(1, 2) && book.cancel(2, 3),
            "Cleanup failed"
        );

        // Partial settlement with price improvement.

        book.reserve(
            1, limit(5, Side::Buy, 100, 10), ledger
        );

        book.reserve(
            2, limit(6, Side::Sell, 90, 10), ledger
        );

        ledger.settle({1, 2, 90, 4});

        book.consume(5, 4);
        book.consume(6, 4);

        require(
            book.reservation(5).remaining == 6,
            "Partial fill"
        );

        require(
            book.available(1, ledger) == Account{9040, 4},
            "Price improvement"
        );

        require(
            book.available(2, ledger) == Account{360, 90},
            "Seller free balance"
        );

        rejects<std::invalid_argument>([&] {
            book.consume(5, 7);
        });

        rejects<std::invalid_argument>([&] {
            book.consume(5, 0);
        });

        require(
            book.reservation(5).remaining == 6,
            "Invalid fill mutated state"
        );

        // Fully filled orders must release all reservations.

        ledger.settle({1, 2, 90, 6});

        book.consume(5, 6);
        book.consume(6, 6);

        require(
            !book.contains(5) && !book.contains(6),
            "Full fill not removed"
        );

        require(
            book.reserved(1) == Account{0, 0},
            "Residual cash"
        );

        require(
            book.reserved(2) == Account{0, 0},
            "Residual inventory"
        );

        require(ledger.reconciles(), "Ledger mismatch");

        // Overflow and invalid order rejection.

        rejects<std::overflow_error>([&] {
            book.reserve(
                1,
                limit(7, Side::Buy,
                      std::numeric_limits<Price>::max(), 2),
                ledger
            );
        });

        rejects<std::invalid_argument>([&] {
            book.reserve(
                1,
                {7, Side::Buy, OrderType::Market, 0, 1},
                ledger
            );
        });

        rejects<std::invalid_argument>([&] {
            book.reserve(
                1, limit(7, Side::Buy, 0, 1), ledger
            );
        });

        rejects<std::invalid_argument>([&] {
            book.reserve(
                1, limit(7, Side::Buy, 1, 0), ledger
            );
        });

        rejects<std::out_of_range>([&] {
            book.reserve(
                99, limit(7, Side::Buy, 1, 1), ledger
            );
        });

        book.reserve(
            1, limit(7, Side::Buy, 1, 1), ledger
        );

        rejects<std::invalid_argument>([&] {
            book.reserve(
                1, limit(7, Side::Buy, 1, 1), ledger
            );
        });

        require(
            book.reserved(1) == Account{1, 0},
            "Duplicate mutated state"
        );

        require(book.cancel(1, 7), "Cleanup failed");

        // Randomized reference-model comparison.

        std::mt19937 rng(42);

        std::map<OrderId, Cash> reference;
        Cash locked = 0;

        for (OrderId i = 100; i < 2100; ++i) {
            if (!reference.empty() && rng() % 2 == 0) {
                auto it = reference.begin();

                require(
                    book.cancel(1, it->first),
                    "Random cancellation failed"
                );

                locked -= it->second;
                reference.erase(it);
            } else {
                const Cash value = 1 + rng() % 100;

                if (value <= ledger.account(1).cash - locked) {
                    book.reserve(
                        1,
                        limit(i, Side::Buy, value, 1),
                        ledger
                    );

                    reference.emplace(i, value);
                    locked += value;
                } else {
                    rejects<std::invalid_argument>([&] {
                        book.reserve(
                            1,
                            limit(i, Side::Buy, value, 1),
                            ledger
                        );
                    });
                }
            }

            require(
                book.reserved(1) == Account{locked, 0},
                "Reference mismatch"
            );

            require(
                book.available(1, ledger).cash ==
                    ledger.account(1).cash - locked,
                "Free cash mismatch"
            );
        }

        require(ledger.reconciles(), "Conservation failed");

        std::cout
            << "Reservation lifecycle tests passed\n"
            << "2000 randomized operations passed\n";

        return 0;

    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << '\n';
        return 1;
    }
}
