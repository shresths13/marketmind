#include "marketmind/ledger.hpp"

#include <limits>
#include <stdexcept>

namespace marketmind {
namespace {

Cash add_cash(Cash a, Cash b) {
    if (a < 0 || b < 0) {
        throw std::invalid_argument("Negative cash amount");
    }

    if (a > std::numeric_limits<Cash>::max() - b) {
        throw std::overflow_error("Cash overflow");
    }

    return a + b;
}

hft::Quantity add_inventory(
    hft::Quantity a,
    hft::Quantity b
) {
    if (a > std::numeric_limits<hft::Quantity>::max() - b) {
        throw std::overflow_error("Inventory overflow");
    }

    return a + b;
}

Cash notional(hft::Price price, hft::Quantity quantity) {
    if (price <= 0 || quantity == 0) {
        throw std::invalid_argument("Invalid trade price or quantity");
    }

    const auto limit = static_cast<hft::Quantity>(
        std::numeric_limits<Cash>::max() / price
    );

    if (quantity > limit) {
        throw std::overflow_error("Trade notional overflow");
    }

    return price * static_cast<Cash>(quantity);
}

} // namespace

void Ledger::register_agent(AgentId id, Account initial) {
    if (accounts_.contains(id)) {
        throw std::invalid_argument("Agent already registered");
    }

    const Cash new_cash = add_cash(
        funded_cash_,
        initial.cash
    );

    const auto new_inventory = add_inventory(
        funded_inventory_,
        initial.inventory
    );

    accounts_.emplace(id, initial);

    funded_cash_ = new_cash;
    funded_inventory_ = new_inventory;
}

void Ledger::settle(const Settlement& trade) {
    if (trade.buyer == trade.seller) {
        throw std::invalid_argument("Self-trade not supported");
    }

    if (trade.buyer_fee < 0 || trade.seller_fee < 0) {
        throw std::invalid_argument("Negative transaction fee");
    }

    auto& buyer = accounts_.at(trade.buyer);
    auto& seller = accounts_.at(trade.seller);

    const Cash value = notional(
        trade.price,
        trade.quantity
    );

    if (trade.seller_fee > value) {
        throw std::invalid_argument(
            "Seller fee exceeds trade notional"
        );
    }

    const Cash buyer_cost = add_cash(
        value,
        trade.buyer_fee
    );

    const Cash seller_proceeds =
        value - trade.seller_fee;

    if (buyer.cash < buyer_cost) {
        throw std::invalid_argument("Insufficient buyer cash");
    }

    if (seller.inventory < trade.quantity) {
        throw std::invalid_argument("Insufficient seller inventory");
    }

    // Validate every prospective balance before committing.
    const Account new_buyer{
        buyer.cash - buyer_cost,
        add_inventory(buyer.inventory, trade.quantity)
    };

    const Account new_seller{
        add_cash(seller.cash, seller_proceeds),
        seller.inventory - trade.quantity
    };

    const Cash new_fees = add_cash(
        fees_collected_,
        add_cash(trade.buyer_fee, trade.seller_fee)
    );

    // No potentially throwing operations after validation.
    buyer = new_buyer;
    seller = new_seller;
    fees_collected_ = new_fees;
}

bool Ledger::reconciles() const {
    Cash cash = fees_collected_;
    hft::Quantity inventory = 0;

    try {
        for (const auto& [id, account] : accounts_) {
            static_cast<void>(id);

            cash = add_cash(cash, account.cash);

            inventory = add_inventory(
                inventory,
                account.inventory
            );
        }
    } catch (const std::exception&) {
        return false;
    }

    return cash == funded_cash_ &&
           inventory == funded_inventory_;
}

} // namespace marketmind
