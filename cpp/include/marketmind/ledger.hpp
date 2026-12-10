#pragma once

#include "marketmind/event_scheduler.hpp"

#include <cstdint>
#include <map>

namespace marketmind {

using Cash = std::int64_t;

struct Account {
    Cash cash;
    hft::Quantity inventory;

    bool operator==(const Account&) const = default;
};

struct Settlement {
    AgentId buyer;
    AgentId seller;
    hft::Price price;
    hft::Quantity quantity;
    Cash buyer_fee = 0;
    Cash seller_fee = 0;
};

class Ledger {
public:
    void register_agent(AgentId id, Account initial);

    void settle(const Settlement& trade);

    [[nodiscard]] Account account(AgentId id) const {
        return accounts_.at(id);
    }

    [[nodiscard]] Cash fees_collected() const noexcept {
        return fees_collected_;
    }

    [[nodiscard]] Cash funded_cash() const noexcept {
        return funded_cash_;
    }

    [[nodiscard]] hft::Quantity funded_inventory() const noexcept {
        return funded_inventory_;
    }

    [[nodiscard]] bool reconciles() const;

    [[nodiscard]] const std::map<AgentId, Account>&
    accounts() const noexcept {
        return accounts_;
    }

private:
    std::map<AgentId, Account> accounts_;

    Cash funded_cash_ = 0;
    Cash fees_collected_ = 0;
    hft::Quantity funded_inventory_ = 0;
};

} // namespace marketmind
