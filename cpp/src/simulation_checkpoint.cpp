#include "marketmind/simulation.hpp"

namespace marketmind {

Simulation::Checkpoint::Checkpoint(
    const Market& market,
    const EventScheduler& scheduler,
    bool started
)
    : market_(market.checkpoint()),
      scheduler_(scheduler),
      started_(started) {}

Simulation::Checkpoint Simulation::checkpoint() const {
    return Checkpoint{
        market_,
        scheduler_,
        started_
    };
}

std::unique_ptr<Simulation> Simulation::from_checkpoint(
    const Checkpoint& checkpoint
) {
    auto restored = std::make_unique<Simulation>();

    restored->market_.restore(checkpoint.market_);
    restored->scheduler_ = checkpoint.scheduler_;
    restored->started_ = checkpoint.started_;

    return restored;
}

} // namespace marketmind
