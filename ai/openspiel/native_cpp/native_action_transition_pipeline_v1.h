#ifndef AUGMENT_CHESS_NATIVE_ACTION_TRANSITION_PIPELINE_V1_H_
#define AUGMENT_CHESS_NATIVE_ACTION_TRANSITION_PIPELINE_V1_H_

// Transactional, ordered action-transition pipeline for the Native OpenSpiel
// game.  The host supplies the V19-derived handlers for each phase.  A phase
// without a registered rule handler is deliberately not interpreted here.

#include <algorithm>
#include <functional>
#include <set>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace open_spiel::augment_chess_v19_native_transition {

enum class Phase {
  kEffectUpdates = 10,
  kAutomaticTriggers = 20,
  kPendingResponses = 30,
  kFinalize = 40,
};

template <typename WorldState, typename Context>
class ActionTransitionPipelineV1 {
 public:
  using Handler = std::function<void(WorldState&, Context&)>;
  using Executor = std::function<void(WorldState&, Context&)>;
  using Validator = std::function<void(const WorldState&, const Context&)>;

  void Register(Phase phase, std::string name, Handler handler) {
    if (name.empty() || !handler) {
      throw std::invalid_argument("transition pipeline step needs a name and handler");
    }
    const auto key = std::make_pair(static_cast<int>(phase), name);
    if (!registered_.insert(key).second) {
      throw std::invalid_argument("duplicate transition pipeline step: " + name);
    }
    steps_.push_back({phase, std::move(name), std::move(handler)});
    std::stable_sort(steps_.begin(), steps_.end(), [](const Step& lhs, const Step& rhs) {
      return static_cast<int>(lhs.phase) < static_cast<int>(rhs.phase);
    });
  }

  // Every stage runs on copies. If action execution, an effect handler, a
  // trigger handler, response projection, or final validation throws, neither
  // the live WorldState nor the caller's Context is modified.
  void Execute(WorldState& live_state, Context& live_context,
               const Executor& execute_action,
               const Validator& validate_commit) const {
    if (!execute_action || !validate_commit) {
      throw std::invalid_argument("transition pipeline requires executor and commit validator");
    }
    WorldState working_state = live_state;
    Context working_context = live_context;

    working_context.phase_trace.push_back("action_execution");
    execute_action(working_state, working_context);

    for (const Step& step : steps_) {
      working_context.phase_trace.push_back(step.name);
      step.handler(working_state, working_context);
    }

    validate_commit(working_state, working_context);
    working_context.phase_trace.push_back("commit");
    live_state = std::move(working_state);
    live_context = std::move(working_context);
  }

 private:
  struct Step {
    Phase phase;
    std::string name;
    Handler handler;
  };

  std::vector<Step> steps_;
  std::set<std::pair<int, std::string>> registered_;
};

}  // namespace open_spiel::augment_chess_v19_native_transition

#endif  // AUGMENT_CHESS_NATIVE_ACTION_TRANSITION_PIPELINE_V1_H_
