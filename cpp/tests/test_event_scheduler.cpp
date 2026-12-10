#include "marketmind/event_scheduler.hpp"

#include <algorithm>
#include <iostream>
#include <random>
#include <stdexcept>
#include <tuple>
#include <vector>

using namespace marketmind;

void require(bool condition, const char* message) {
    if (!condition) {
        throw std::runtime_error(message);
    }
}

template <typename F>
void require_invalid(F&& action) {
    bool rejected = false;

    try {
        action();
    } catch (const std::invalid_argument&) {
        rejected = true;
    }

    require(rejected, "Expected invalid_argument");
}

Event take(EventScheduler& scheduler) {
    auto event = scheduler.pop_next();
    require(event.has_value(), "Expected queued event");
    return *event;
}

void test_empty_queue() {
    EventScheduler scheduler;

    require(scheduler.empty(), "Initial queue not empty");
    require(scheduler.now() == 0, "Invalid initial clock");
    require(!scheduler.pop_next(), "Unexpected event");
    require(scheduler.pending() == 0, "Invalid queue size");
}

void test_timestamp_ordering() {
    EventScheduler scheduler;

    scheduler.schedule(30, 0, CancelOrder{1, 1});
    scheduler.schedule(10, 0, CancelOrder{1, 2});
    scheduler.schedule(20, 0, CancelOrder{1, 3});

    for (Timestamp expected : {10, 20, 30}) {
        require(
            take(scheduler).key.timestamp == expected,
            "Incorrect timestamp ordering"
        );
        require(
            scheduler.now() == expected,
            "Clock not updated"
        );
    }

    require(scheduler.empty(), "Queue not drained");
}

void test_priority_ordering() {
    EventScheduler scheduler;

    scheduler.schedule(10, 3, CancelOrder{1, 1});
    scheduler.schedule(10, 1, CancelOrder{1, 2});
    scheduler.schedule(10, 2, CancelOrder{1, 3});

    for (std::uint32_t expected : {1, 2, 3}) {
        require(
            take(scheduler).key.priority == expected,
            "Incorrect priority ordering"
        );
    }
}

void test_fifo_tie_breaking() {
    EventScheduler scheduler;

    for (std::uint64_t id = 0; id < 100; ++id) {
        scheduler.schedule(10, 0, CancelOrder{1, id});
    }

    for (std::uint64_t id = 0; id < 100; ++id) {
        auto event = take(scheduler);

        require(event.key.sequence == id, "Sequence mismatch");

        require(
            std::get<CancelOrder>(event.payload).order_id == id,
            "FIFO ordering violated"
        );
    }
}

void test_reject_past_events() {
    EventScheduler scheduler;

    scheduler.schedule(20, 2, CancelOrder{1, 1});
    take(scheduler);

    require_invalid([&] {
        scheduler.schedule(19, 2, CancelOrder{1, 2});
    });

    require_invalid([&] {
        scheduler.schedule(20, 1, CancelOrder{1, 3});
    });

    require(scheduler.empty(), "Rejected event was queued");
    require(scheduler.now() == 20, "Rejected event changed clock");

    auto key = scheduler.schedule(20, 2, CancelOrder{1, 4});
    require(key.sequence == 1, "Rejected events consumed sequence");

    require(
        take(scheduler).key == key,
        "Valid same-time event not preserved"
    );
}

void test_payload_integrity() {
    EventScheduler scheduler;

    hft::Order order{
        42,
        hft::Side::Buy,
        hft::OrderType::Limit,
        10000,
        25
    };

    scheduler.schedule(5, 0, SubmitOrder{7, order});

    auto event = take(scheduler);
    const auto& payload = std::get<SubmitOrder>(event.payload);

    require(payload.agent_id == 7, "Incorrect agent ID");
    require(payload.order.id == 42, "Incorrect order ID");
    require(payload.order.side == hft::Side::Buy, "Incorrect side");
    require(payload.order.type == hft::OrderType::Limit, "Incorrect type");
    require(payload.order.price == 10000, "Incorrect price");
    require(payload.order.quantity == 25, "Incorrect quantity");
}

void test_randomized_reference_order() {
    EventScheduler scheduler;
    std::mt19937 rng(42);

    using Reference = std::tuple<
        Timestamp,
        std::uint32_t,
        std::uint64_t
    >;

    std::vector<Reference> expected;

    for (std::uint64_t id = 0; id < 4096; ++id) {
        Timestamp timestamp = rng() % 100;
        std::uint32_t priority = rng() % 5;

        scheduler.schedule(
            timestamp,
            priority,
            CancelOrder{1, id}
        );

        expected.emplace_back(timestamp, priority, id);
    }

    std::sort(expected.begin(), expected.end());

    require(
        scheduler.pending() == expected.size(),
        "Incorrect queue size"
    );

    for (const auto& reference : expected) {
        auto event = take(scheduler);

        auto actual = std::make_tuple(
            event.key.timestamp,
            event.key.priority,
            event.key.sequence
        );

        require(actual == reference, "Reference ordering mismatch");

        require(
            std::get<CancelOrder>(event.payload).order_id ==
                std::get<2>(reference),
            "Payload detached from event key"
        );
    }

    require(scheduler.empty(), "Queue not fully drained");
}

int main() {
    try {
        test_empty_queue();
        test_timestamp_ordering();
        test_priority_ordering();
        test_fifo_tie_breaking();
        test_reject_past_events();
        test_payload_integrity();
        test_randomized_reference_order();

        std::cout
            << "7 scheduler test cases passed\n"
            << "4096 randomized events matched reference ordering\n";

        return 0;

    } catch (const std::exception& error) {
        std::cerr << "FAIL: " << error.what() << '\n';
        return 1;
    }
}
