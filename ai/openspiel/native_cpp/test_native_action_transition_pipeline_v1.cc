#include <cassert>
#include <stdexcept>
#include <string>
#include <vector>

#include "native_action_transition_pipeline_v1.h"

using open_spiel::augment_chess_v19_native_transition::ActionTransitionPipelineV1;
using open_spiel::augment_chess_v19_native_transition::Phase;

struct World {
  std::vector<std::string> events;
  int effect_updates = 0;
  int trigger_resolutions = 0;
  int response_windows = 0;
  bool terminal = false;
};

struct Context {
  std::vector<std::string> phase_trace;
};

void TestOrderedPipeline() {
  ActionTransitionPipelineV1<World, Context> pipeline;
  // Register out of order: the pipeline must still execute V19 phase order.
  pipeline.Register(Phase::kFinalize, "finalize",
      [](World& world, Context&) {
        world.events.push_back("finalize");
        world.terminal = true;
      });
  pipeline.Register(Phase::kPendingResponses, "pending_response_creation",
      [](World& world, Context&) {
        world.events.push_back("response");
        ++world.response_windows;
      });
  pipeline.Register(Phase::kAutomaticTriggers, "automatic_trigger_dispatch",
      [](World& world, Context&) {
        world.events.push_back("trigger");
        ++world.trigger_resolutions;
      });
  pipeline.Register(Phase::kEffectUpdates, "effect_updates",
      [](World& world, Context&) {
        world.events.push_back("effect");
        ++world.effect_updates;
      });

  World world;
  Context context;
  pipeline.Execute(world, context,
      [](World& staged, Context&) { staged.events.push_back("action"); },
      [](const World& staged, const Context&) {
        assert(staged.events.size() == 5);
        assert(staged.terminal);
      });

  const std::vector<std::string> expected{
      "action", "effect", "trigger", "response", "finalize"};
  assert(world.events == expected);
  assert(world.effect_updates == 1);
  assert(world.trigger_resolutions == 1);
  assert(world.response_windows == 1);
  assert((context.phase_trace == std::vector<std::string>{
      "action_execution", "effect_updates", "automatic_trigger_dispatch",
      "pending_response_creation", "finalize", "commit"}));
}

void TestTransactionalRollbackOnTriggerFailure() {
  ActionTransitionPipelineV1<World, Context> pipeline;
  pipeline.Register(Phase::kEffectUpdates, "effect_updates",
      [](World& world, Context&) { ++world.effect_updates; world.events.push_back("effect"); });
  pipeline.Register(Phase::kAutomaticTriggers, "automatic_trigger_dispatch",
      [](World& world, Context&) {
        ++world.trigger_resolutions;
        world.events.push_back("trigger");
        throw std::runtime_error("UNSUPPORTED_NATIVE_TRIGGER");
      });
  pipeline.Register(Phase::kPendingResponses, "pending_response_creation",
      [](World& world, Context&) { ++world.response_windows; });

  World world;
  world.events = {"before"};
  Context context;
  context.phase_trace = {"before"};
  bool failed = false;
  try {
    pipeline.Execute(world, context,
        [](World& staged, Context&) { staged.events.push_back("action"); },
        [](const World&, const Context&) {});
  } catch (const std::runtime_error& error) {
    failed = std::string(error.what()) == "UNSUPPORTED_NATIVE_TRIGGER";
  }
  assert(failed);
  assert((world.events == std::vector<std::string>{"before"}));
  assert(world.effect_updates == 0);
  assert(world.trigger_resolutions == 0);
  assert(world.response_windows == 0);
  assert((context.phase_trace == std::vector<std::string>{"before"}));
}

void TestDuplicateRegistrationRejected() {
  ActionTransitionPipelineV1<World, Context> pipeline;
  auto handler = [](World&, Context&) {};
  pipeline.Register(Phase::kEffectUpdates, "same", handler);
  bool failed = false;
  try {
    pipeline.Register(Phase::kEffectUpdates, "same", handler);
  } catch (const std::invalid_argument&) {
    failed = true;
  }
  assert(failed);
}

int main() {
  TestOrderedPipeline();
  TestTransactionalRollbackOnTriggerFailure();
  TestDuplicateRegistrationRejected();
  return 0;
}
