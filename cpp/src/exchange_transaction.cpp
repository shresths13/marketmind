#include "order_book.hpp"

#include <stdexcept>
#include <utility>

namespace hft {

std::unique_ptr<OrderBook>
OrderBook::clone_active_state() const {
    auto staged = std::make_unique<OrderBook>();

    staged->bids_ = bids_;
    staged->asks_ = asks_;

    staged->active_orders_.reserve(
        active_orders_.size()
    );

    auto rebuild = [&](auto& levels, Side side) {
        for (auto& [price, queue] : levels) {
            for (auto it = queue.begin();
                 it != queue.end();
                 ++it) {

                const auto inserted =
                    staged->active_orders_.emplace(
                        it->id,
                        OrderLocation{
                            side,
                            price,
                            it
                        }
                    ).second;

                if (!inserted) {
                    throw std::logic_error(
                        "Duplicate active order in clone"
                    );
                }
            }
        }
    };

    rebuild(staged->bids_, Side::Buy);
    rebuild(staged->asks_, Side::Sell);

    if (staged->active_orders_.size() !=
        active_orders_.size()) {
        throw std::logic_error(
            "Active order index mismatch"
        );
    }

    // Historical IDs intentionally remain in the
    // authoritative exchange until transaction commit.
    return staged;
}

void OrderBook::transfer_history_to(
    OrderBook& staged,
    std::optional<OrderId> accepted_id
) {
    if (&staged == this) {
        throw std::logic_error(
            "Cannot transfer history to self"
        );
    }

    if (accepted_id) {
        if (staged.seen_ids_.size() != 1 ||
            !staged.seen_ids_.contains(*accepted_id)) {
            throw std::logic_error(
                "Invalid staged submission history"
            );
        }

        // This is the final potentially throwing
        // operation before the non-throwing swaps.
        if (!seen_ids_.insert(*accepted_id).second) {
            throw std::invalid_argument(
                "Duplicate order ID"
            );
        }
    } else {
        if (!staged.seen_ids_.empty()) {
            throw std::logic_error(
                "Cancellation changed order history"
            );
        }
    }

    static_assert(
        noexcept(seen_ids_.swap(staged.seen_ids_))
    );

    seen_ids_.swap(staged.seen_ids_);
}

} // namespace hft
