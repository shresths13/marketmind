#include "marketmind/ledger.hpp"

#include <iostream>
#include <limits>
#include <random>
#include <stdexcept>

using namespace marketmind;

void require(bool condition, const char* message) {
    if (!condition) {
        throw std::runtime_error(message);
    }
}

template <typename Exception, typename F>
void require_rejected(F&& action) {
    bool rejected = false;

    try {
        action();
    } catch (const Exception&) {
        rejected = true;
    }

    require(rejected, "Expected transaction rejection");
}

Ledger make_ledger() {
    Ledger ledger;
    ledger.register_agent(1, {10000, 0});
    ledger.register_agent(2, {500, 100});
    return ledger;
}

void test_initial_funding() {
    auto ledger = make_ledger();

    require(ledger.funded_cash() == 10500, "Funding mismatch");

    require(
        ledger.funded_inventory() == 100,
        "Inventory mismatch"
    );

    require(ledger.reconciles(), "Initial reconciliation failed");

    require_rejected<std::invalid_argument>([&] {
        ledger.register_agent(1, {100, 1});
    });

    require_rejected<std::invalid_argument>([&] {
        ledger.register_agent(3, {-1, 0});
    });

    require(
        ledger.accounts().size() == 2,
        "Invalid registration changed ledger"
    );

    require(ledger.reconciles(), "Registration changed funding");
}

void test_settlement_without_fees() {
    auto ledger = make_ledger();

    ledger.settle({1, 2, 100, 20});

    require(
        ledger.account(1) == Account{8000, 20},
        "Buyer settlement mismatch"
    );

    require(
        ledger.account(2) == Account{2500, 80},
        "Seller settlement mismatch"
    );

    require(ledger.fees_collected() == 0, "Unexpected fees");
    require(ledger.reconciles(), "Trade reconciliation failed");
}

void test_settlement_with_fees() {
    auto ledger = make_ledger();

    ledger.settle({1, 2, 100, 20, 5, 7});

    require(
        ledger.account(1) == Account{7995, 20},
        "Buyer fee mismatch"
    );

    require(
        ledger.account(2) == Account{2493, 80},
        "Seller fee mismatch"
    );

    require(ledger.fees_collected() == 12, "Fee account mismatch");
    require(ledger.reconciles(), "Fee reconciliation failed");

    ledger.settle({2, 1, 50, 5, 2, 3});

    require(
        ledger.account(1) == Account{8242, 15},
        "Second trade seller mismatch"
    );

    require(
        ledger.account(2) == Account{2241, 85},
        "Second trade buyer mismatch"
    );

    require(ledger.fees_collected() == 17, "Accumulated fees mismatch");
    require(ledger.reconciles(), "Second reconciliation failed");
}

void test_insufficient_balances() {
    auto ledger = make_ledger();

    const auto before = ledger.accounts();

    require_rejected<std::invalid_argument>([&] {
        ledger.settle({1, 2, 1000, 20});
    });

    require_rejected<std::invalid_argument>([&] {
        ledger.settle({1, 2, 1, 101});
    });

    require_rejected<std::invalid_argument>([&] {
        ledger.settle({1, 2, 100, 100, 1, 0});
    });

    require(ledger.accounts() == before, "Rejected trade changed balances");
    require(ledger.fees_collected() == 0, "Rejected trade changed fees");
    require(ledger.reconciles(), "Rejection broke conservation");
}

void test_invalid_transactions() {
    auto ledger = make_ledger();

    const auto before = ledger.accounts();

    require_rejected<std::invalid_argument>([&] {
        ledger.settle({1, 2, 0, 1});
    });

    require_rejected<std::invalid_argument>([&] {
        ledger.settle({1, 2, 10, 0});
    });

    require_rejected<std::invalid_argument>([&] {
        ledger.settle({1, 2, 10, 1, -1, 0});
    });

    require_rejected<std::invalid_argument>([&] {
        ledger.settle({1, 2, 10, 1, 0, -1});
    });

    require_rejected<std::invalid_argument>([&] {
        ledger.settle({1, 2, 10, 1, 0, 11});
    });

    require_rejected<std::invalid_argument>([&] {
        ledger.settle({1, 1, 10, 1});
    });

    require_rejected<std::out_of_range>([&] {
        ledger.settle({1, 99, 10, 1});
    });

    require(ledger.accounts() == before, "Invalid trade mutated accounts");
    require(ledger.fees_collected() == 0, "Invalid trade charged fees");
    require(ledger.reconciles(), "Invalid trade broke conservation");
}

void test_arithmetic_overflow() {
    auto ledger = make_ledger();

    const auto before = ledger.accounts();

    const auto max_cash =
        std::numeric_limits<Cash>::max();

    require_rejected<std::overflow_error>([&] {
        ledger.settle({1, 2, max_cash, 2});
    });

    require_rejected<std::overflow_error>([&] {
        ledger.settle({1, 2, max_cash, 1, 1, 0});
    });

    require_rejected<std::overflow_error>([&] {
        ledger.register_agent(3, {max_cash, 0});
    });

    require_rejected<std::overflow_error>([&] {
        ledger.register_agent(3, {
            0,
            std::numeric_limits<hft::Quantity>::max()
        });
    });

    require(ledger.accounts() == before, "Overflow mutated accounts");
    require(ledger.fees_collected() == 0, "Overflow changed fees");
    require(ledger.reconciles(), "Overflow broke conservation");
}

void test_randomized_conservation() {
    Ledger ledger;

    ledger.register_agent(1, {200000, 10000});
    ledger.register_agent(2, {200000, 10000});

    Account reference[2]{
        {200000, 10000},
        {200000, 10000}
    };

    std::mt19937 rng(2026);

    Cash expected_fees = 0;

    for (int i = 0; i < 2000; ++i) {
        const unsigned buyer = rng() % 2;
        const unsigned seller = 1 - buyer;

        const Cash price = 1 + rng() % 10;
        const hft::Quantity quantity = 1 + rng() % 5;
        const Cash value = price * static_cast<Cash>(quantity);

        ledger.settle({
            buyer + 1,
            seller + 1,
            price,
            quantity,
            1,
            1
        });

        reference[buyer].cash -= value + 1;
        reference[buyer].inventory += quantity;

        reference[seller].cash += value - 1;
        reference[seller].inventory -= quantity;

        expected_fees += 2;

        require(
            ledger.account(1) == reference[0],
            "Randomized account 1 mismatch"
        );

        require(
            ledger.account(2) == reference[1],
            "Randomized account 2 mismatch"
        );

        require(
            ledger.fees_collected() == expected_fees,
            "Randomized fee mismatch"
        );

        require(
            ledger.reconciles(),
            "Randomized conservation failure"
        );
    }
}

int main() {
    try {
        test_initial_funding();
        test_settlement_without_fees();
        test_settlement_with_fees();
        test_insufficient_balances();
        test_invalid_transactions();
        test_arithmetic_overflow();
        test_randomized_conservation();

        std::cout
            << "7 ledger test cases passed\n"
            << "2000 randomized settlements reconciled\n";

        return 0;
    } catch (const std::exception& error) {
        std::cerr << "FAIL: " << error.what() << '\n';
        return 1;
    }
}
