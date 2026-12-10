#include "marketmind/simulation.hpp"

#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

namespace py = pybind11;

using namespace marketmind;
using namespace hft;

PYBIND11_MODULE(_marketmind, m) {
    m.doc() = "MarketMind native financial simulation runtime";

    m.attr("__version__") = "0.1.0";

    py::enum_<Side>(m, "Side")
        .value("Buy", Side::Buy)
        .value("Sell", Side::Sell);

    py::enum_<OrderType>(m, "OrderType")
        .value("Limit", OrderType::Limit)
        .value("Market", OrderType::Market);

    py::class_<Order>(m, "Order")
        .def(py::init([](
            OrderId id,
            Side side,
            OrderType type,
            Price price,
            Quantity quantity
        ) {
            return Order{id, side, type, price, quantity};
        }),
        py::arg("id"),
        py::arg("side"),
        py::arg("type"),
        py::arg("price"),
        py::arg("quantity"))
        .def_readonly("id", &Order::id)
        .def_readonly("side", &Order::side)
        .def_readonly("type", &Order::type)
        .def_readonly("price", &Order::price)
        .def_readonly("quantity", &Order::quantity);

    py::class_<Account>(m, "Account")
        .def_readonly("cash", &Account::cash)
        .def_readonly("inventory", &Account::inventory);

    py::class_<Trade>(m, "Trade")
        .def_readonly("buy_order_id", &Trade::buy_order_id)
        .def_readonly("sell_order_id", &Trade::sell_order_id)
        .def_readonly("price", &Trade::price)
        .def_readonly("quantity", &Trade::quantity);

    py::class_<EventKey>(m, "EventKey")
        .def_readonly("timestamp", &EventKey::timestamp)
        .def_readonly("priority", &EventKey::priority)
        .def_readonly("sequence", &EventKey::sequence);

    py::class_<SubmitOrder>(m, "SubmitOrder")
        .def_readonly("agent_id", &SubmitOrder::agent_id)
        .def_readonly("order", &SubmitOrder::order);

    py::class_<CancelOrder>(m, "CancelOrder")
        .def_readonly("agent_id", &CancelOrder::agent_id)
        .def_readonly("order_id", &CancelOrder::order_id);

    py::class_<Event>(m, "Event")
        .def_readonly("key", &Event::key)
        .def_readonly("payload", &Event::payload);

    py::enum_<EventOutcome>(m, "EventOutcome")
        .value("Submitted", EventOutcome::Submitted)
        .value("Cancelled", EventOutcome::Cancelled)
        .value("CancellationRejected",
               EventOutcome::CancellationRejected)
        .value("InvalidOrder", EventOutcome::InvalidOrder)
        .value("UnknownAgent", EventOutcome::UnknownAgent)
        .value("ArithmeticOverflow",
               EventOutcome::ArithmeticOverflow);

    py::class_<EventResult>(m, "EventResult")
        .def_readonly("event", &EventResult::event)
        .def_readonly("outcome", &EventResult::outcome)
        .def_readonly("trades", &EventResult::trades);

    py::class_<OrderBookSnapshot>(m, "OrderBookSnapshot")
        .def_readonly(
            "resting_orders",
            &OrderBookSnapshot::resting_orders
        )
        .def_readonly(
            "seen_ids",
            &OrderBookSnapshot::seen_ids
        );

    py::class_<Simulation::Checkpoint>(m, "Checkpoint")
        .def("__repr__", [](const Simulation::Checkpoint&) {
            return "<MarketMind in-memory checkpoint>";
        });

    py::class_<Simulation>(m, "Simulation")
        .def(py::init<>())
        .def(
            "register_agent",
            [](Simulation& simulation,
               AgentId id,
               Cash cash,
               Quantity inventory) {

                simulation.register_agent(
                    id, Account{cash, inventory}
                );
            },
            py::arg("id"),
            py::arg("cash"),
            py::arg("inventory")
        )
        .def(
            "schedule_submit",
            [](Simulation& simulation,
               Timestamp timestamp,
               std::uint32_t priority,
               AgentId agent,
               const Order& order) {

                return simulation.schedule(
                    timestamp,
                    priority,
                    SubmitOrder{agent, order}
                );
            },
            py::arg("timestamp"),
            py::arg("priority"),
            py::arg("agent_id"),
            py::arg("order")
        )
        .def(
            "schedule_cancel",
            [](Simulation& simulation,
               Timestamp timestamp,
               std::uint32_t priority,
               AgentId agent,
               OrderId id) {

                return simulation.schedule(
                    timestamp,
                    priority,
                    CancelOrder{agent, id}
                );
            },
            py::arg("timestamp"),
            py::arg("priority"),
            py::arg("agent_id"),
            py::arg("order_id")
        )
        .def("step", &Simulation::step)
        .def("checkpoint", &Simulation::checkpoint)
        .def_static(
            "from_checkpoint",
            &Simulation::from_checkpoint,
            py::arg("checkpoint")
        )
        .def(
            "account",
            [](const Simulation& simulation, AgentId id) {
                return simulation.market().account(id);
            },
            py::arg("id")
        )
        .def(
            "available",
            [](const Simulation& simulation, AgentId id) {
                return simulation.market().available(id);
            },
            py::arg("id")
        )
        .def(
            "is_active",
            [](const Simulation& simulation, OrderId id) {
                return simulation.market().is_active(id);
            },
            py::arg("order_id")
        )
        .def(
            "exchange_snapshot",
            [](const Simulation& simulation) {
                return simulation.market().exchange_snapshot();
            }
        )
        .def(
            "ledger_reconciles",
            [](const Simulation& simulation) {
                return simulation.market().ledger_reconciles();
            }
        )
        .def_property_readonly("now", &Simulation::now)
        .def_property_readonly("pending", &Simulation::pending);
}
