#include <cassert>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

#include "native_lifecycle_v1.h"

using namespace open_spiel::augment_chess_v19_native_schema;
using namespace open_spiel::augment_chess_v19_native_lifecycle;

static std::string Opaque(const std::string& prefix, char fill) {
  return prefix + std::string(43, fill);
}

static Effect MakeEffect(const std::string& id, const std::string& kind,
                         std::optional<std::string> source = std::nullopt) {
  Effect e;
  e.effect_id = id;
  e.kind = kind;
  e.source_card_instance_id = source;
  e.stacks = 1;
  e.attributes = Json::object();
  return e;
}

static Trigger MakeTrigger(const std::string& id, const std::string& kind,
                           const std::string& actor, int due_ply) {
  Trigger t;
  t.trigger_id = id;
  t.kind = kind;
  t.actor = actor;
  t.source_card_instance_id = std::nullopt;
  t.payload = Json{{"duePly", due_ply}};
  return t;
}

static Window MakeWindow(const std::string& id, const std::string& kind,
                         std::vector<std::string> actors, int version = 1) {
  Window w;
  w.window_id = id;
  w.kind = kind;
  w.version = version;
  w.status = "OPEN";
  w.eligible_actors = std::move(actors);
  w.source_card_instance_id = std::nullopt;
  w.payload = Json::object();
  return w;
}

struct TestContext {
  std::vector<std::string> events;
};

int main() {
  Schema schema;
  PieceInstance piece;
  piece.instance_id = "piece-white-1";
  piece.color = "white";
  piece.base_type = "rook";
  piece.attributes = Json::object();
  schema.pieces.emplace(piece.instance_id, piece);

  // Scoped effect insertion, lookup, replacement and removal.
  const std::string fx_global = Opaque("fx1_", 'A');
  const std::string fx_white_old = Opaque("fx1_", 'B');
  const std::string fx_white_new = Opaque("fx1_", 'C');
  const std::string fx_piece = Opaque("fx1_", 'D');
  NativeLifecycleV1::AddEffect(schema, EffectScope::kGlobal, "", MakeEffect(fx_global, "global-rule"));
  NativeLifecycleV1::AddEffect(schema, EffectScope::kColor, "white", MakeEffect(fx_white_old, "progress"));
  NativeLifecycleV1::AddEffect(schema, EffectScope::kPiece, piece.instance_id, MakeEffect(fx_piece, "piece-rule"));
  assert(NativeLifecycleV1::EffectCount(schema) == 3);
  assert(NativeLifecycleV1::FindEffect(schema, fx_piece).has_value());

  // A timer is an explicit binding to an existing effect. No generic countdown
  // is assumed: the source engine delegates expiry to rule-specific handlers.
  Timer timer{fx_global, "HALF_TURN", 2, std::optional<std::string>("white")};
  NativeLifecycleV1::BindTimer(schema, timer);
  assert(schema.timed_effects.size() == 1);
  bool rejected_orphan_timer = false;
  try {
    NativeLifecycleV1::BindTimer(schema, Timer{Opaque("fx1_", 'Z'), "MOVE", 1, std::nullopt});
  } catch (const std::invalid_argument&) { rejected_orphan_timer = true; }
  assert(rejected_orphan_timer);

  Effect replacement = MakeEffect(fx_white_new, "progress");
  NativeLifecycleV1::SetColorEffectByKind(schema, "white", "progress", fx_white_new, replacement);
  assert(schema.color_effects[0].size() == 1);
  assert(schema.color_effects[0][0].effect_id == fx_white_new);
  assert(!NativeLifecycleV1::FindEffect(schema, fx_white_old).has_value());
  NativeLifecycleV1::SetColorEffectByKind(schema, "white", "progress", std::nullopt,
                                           MakeEffect(Opaque("fx1_", 'H'), "progress"));
  assert(schema.color_effects[0].empty());

  assert(NativeLifecycleV1::RemoveEffect(schema, fx_global));
  assert(schema.timed_effects.empty());
  assert(!NativeLifecycleV1::RemoveEffect(schema, fx_global));
  NativeLifecycleV1::Validate(schema);

  // V19's V12 turn-start trigger ordering: kind priority first, original
  // queue order within each kind. Not due / wrong-actor triggers are retained.
  const auto tr_trolley_1 = Opaque("tr1_", 'A');
  const auto tr_rule = Opaque("tr1_", 'B');
  const auto tr_trolley_2 = Opaque("tr1_", 'C');
  const auto tr_premove = Opaque("tr1_", 'D');
  const auto tr_future = Opaque("tr1_", 'E');
  const auto tr_wrong_actor = Opaque("tr1_", 'F');
  NativeLifecycleV1::QueueTrigger(schema, MakeTrigger(tr_trolley_1, "trolley", "white", 3));
  NativeLifecycleV1::QueueTrigger(schema, MakeTrigger(tr_rule, "rule-ticket", "white", 2));
  NativeLifecycleV1::QueueTrigger(schema, MakeTrigger(tr_trolley_2, "trolley", "white", 1));
  NativeLifecycleV1::QueueTrigger(schema, MakeTrigger(tr_premove, "premove", "white", 3));
  NativeLifecycleV1::QueueTrigger(schema, MakeTrigger(tr_future, "trolley", "white", 9));
  NativeLifecycleV1::QueueTrigger(schema, MakeTrigger(tr_wrong_actor, "trolley", "black", 1));
  const auto due = NativeLifecycleV1::DueV12TurnStartTriggers(schema, "white", 3);
  assert(due.size() == 4);
  assert(due[0].trigger_id == tr_premove);
  assert(due[1].trigger_id == tr_rule);
  assert(due[2].trigger_id == tr_trolley_1);
  assert(due[3].trigger_id == tr_trolley_2);

  // Registered handlers process a due batch; an unsupported handler prevents
  // consumption rather than silently deleting pending work.
  TriggerHandlerRegistry<TestContext> triggers;
  triggers.Register("premove", [](TestContext& ctx, Schema&, const Trigger& t) { ctx.events.push_back("p:" + t.trigger_id); });
  triggers.Register("rule-ticket", [](TestContext& ctx, Schema&, const Trigger& t) { ctx.events.push_back("r:" + t.trigger_id); });
  triggers.Register("trolley", [](TestContext& ctx, Schema&, const Trigger& t) { ctx.events.push_back("t:" + t.trigger_id); });
  TestContext context;
  triggers.DispatchV12TurnStart(schema, context, "white", 3);
  assert(context.events.size() == 4);
  assert(context.events[0] == "p:" + tr_premove);
  assert(context.events[1] == "r:" + tr_rule);
  assert(context.events[2] == "t:" + tr_trolley_1);
  assert(context.events[3] == "t:" + tr_trolley_2);
  assert(schema.pending_triggers.size() == 2);
  assert(schema.pending_triggers[0].trigger_id == tr_future);
  assert(schema.pending_triggers[1].trigger_id == tr_wrong_actor);

  // Source V19 performs a profile/state-specific pre-trigger cleanup and may
  // return before consuming due work. The common dispatcher exposes that as a
  // caller hook rather than guessing the predicate here.
  Schema guarded_schema;
  const auto tr_guarded = Opaque("tr1_", 'P');
  NativeLifecycleV1::QueueTrigger(guarded_schema, MakeTrigger(tr_guarded, "trolley", "white", 1));
  TriggerHandlerRegistry<TestContext> guarded_dispatch;
  guarded_dispatch.Register("trolley", [](TestContext& ctx, Schema&, const Trigger&) {
    ctx.events.push_back("must-not-run");
  });
  TestContext guarded_context;
  guarded_dispatch.DispatchV12TurnStart(
      guarded_schema, guarded_context, "white", 1,
      [](TestContext& ctx, Schema&, const std::string&, std::uint64_t) {
        ctx.events.push_back("pre-trigger-cleanup");
        return false;
      });
  assert(guarded_context.events.size() == 1);
  assert(guarded_context.events[0] == "pre-trigger-cleanup");
  assert(guarded_schema.pending_triggers.size() == 1);
  assert(guarded_schema.pending_triggers[0].trigger_id == tr_guarded);

  // A due source-known trigger kind without a registered native handler is
  // rejected and remains pending; it is never silently consumed.
  const auto tr_unsupported = Opaque("tr1_", 'G');
  NativeLifecycleV1::QueueTrigger(schema, MakeTrigger(tr_unsupported, "trolley", "white", 3));
  TriggerHandlerRegistry<TestContext> incomplete;
  incomplete.Register("premove", [](TestContext& ctx, Schema&, const Trigger& t) { ctx.events.push_back("p:" + t.trigger_id); });
  incomplete.Register("rule-ticket", [](TestContext& ctx, Schema&, const Trigger& t) { ctx.events.push_back("r:" + t.trigger_id); });
  bool rejected_unsupported = false;
  try { incomplete.DispatchV12TurnStart(schema, context, "white", 3); }
  catch (const std::runtime_error& e) { rejected_unsupported = std::string(e.what()).find("UNSUPPORTED_NATIVE_TRIGGER") == 0; }
  assert(rejected_unsupported);
  assert(std::any_of(schema.pending_triggers.begin(), schema.pending_triggers.end(), [&](const Trigger& t) { return t.trigger_id == tr_unsupported; }));

  Schema rollback_schema;
  const auto tr_rb1 = Opaque("tr1_", 'J');
  const auto tr_rb2 = Opaque("tr1_", 'K');
  NativeLifecycleV1::QueueTrigger(rollback_schema, MakeTrigger(tr_rb1, "premove", "white", 1));
  NativeLifecycleV1::QueueTrigger(rollback_schema, MakeTrigger(tr_rb2, "rule-ticket", "white", 1));
  TriggerHandlerRegistry<TestContext> failing_triggers;
  failing_triggers.Register("premove", [](TestContext& ctx, Schema&, const Trigger&) { ctx.events.push_back("first"); });
  failing_triggers.Register("rule-ticket", [](TestContext& ctx, Schema&, const Trigger&) {
    ctx.events.push_back("second");
    throw std::runtime_error("synthetic handler failure");
  });
  TestContext rollback_context;
  bool rolled_back = false;
  try { failing_triggers.DispatchV12TurnStart(rollback_schema, rollback_context, "white", 1); }
  catch (const std::runtime_error&) { rolled_back = true; }
  assert(rolled_back && rollback_context.events.empty());
  assert(rollback_schema.pending_triggers.size() == 2);

  // Window open replaces the same ID and appends it at the end, as in V19.
  const auto aw1 = Opaque("aw1_", 'A');
  const auto aw2 = Opaque("aw1_", 'B');
  NativeLifecycleV1::OpenActionWindow(schema, MakeWindow(aw1, "trolley", {"white"}));
  NativeLifecycleV1::OpenActionWindow(schema, MakeWindow(aw2, "optional-extra-move", {"black"}));
  Window replacement_window = MakeWindow(aw1, "trolley", {"white"}, 2);
  replacement_window.payload = Json{{"payloadRevision", 2}};
  NativeLifecycleV1::OpenActionWindow(schema, replacement_window);
  assert(schema.action_windows.size() == 2);
  assert(schema.action_windows[0].window_id == aw2);
  assert(schema.action_windows[1].window_id == aw1);
  assert(NativeLifecycleV1::FindWindow(schema, aw1)->version == 2);

  auto valid = NativeLifecycleV1::ValidateResponseEnvelope(schema, "white", aw1, 2, "remove_left", "trolley");
  assert(valid.ok && valid.code == "OK");
  assert(NativeLifecycleV1::ValidateResponseEnvelope(schema, "white", aw1, 1, "remove_left").code == "STALE_CARD_RESPONSE");
  assert(NativeLifecycleV1::ValidateResponseEnvelope(schema, "black", aw1, 2, "remove_left").code == "CARD_RESPONSE_NOT_ELIGIBLE");
  assert(NativeLifecycleV1::ValidateResponseEnvelope(schema, "white", aw1, 2, "RemoveLeft").code == "CARD_RESPONSE_INVALID_CHOICE");

  // A registered response handler owns the actual rule effect. Window removal
  // occurs only after its handler completes successfully.
  ResponseHandlerRegistry<TestContext> responses;
  responses.Register("trolley", [](TestContext& ctx, Schema&, const Window& w, const std::string& choice) {
    ctx.events.push_back("response:" + w.window_id + ":" + choice);
  });
  responses.Resolve(context, schema, "white", aw1, 2, "remove_left");
  assert(context.events.back() == "response:" + aw1 + ":remove_left");
  assert(NativeLifecycleV1::FindWindow(schema, aw1) == nullptr);

  const auto aw_rollback = Opaque("aw1_", 'L');
  NativeLifecycleV1::OpenActionWindow(schema, MakeWindow(aw_rollback, "trolley", {"white"}));
  ResponseHandlerRegistry<TestContext> failing_responses;
  failing_responses.Register("trolley", [](TestContext& ctx, Schema& working, const Window& w, const std::string&) {
    ctx.events.push_back("partial");
    NativeLifecycleV1::MarkWindowResolving(working, w.window_id, w.version);
    throw std::runtime_error("synthetic response failure");
  });
  const auto context_size_before_failure = context.events.size();
  bool response_rolled_back = false;
  try { failing_responses.Resolve(context, schema, "white", aw_rollback, 1, "remove_left"); }
  catch (const std::runtime_error&) { response_rolled_back = true; }
  assert(response_rolled_back && context.events.size() == context_size_before_failure);
  assert(NativeLifecycleV1::FindWindow(schema, aw_rollback)->status == "OPEN");
  assert(NativeLifecycleV1::CloseActionWindow(schema, aw_rollback));

  const auto aw_unhandled = Opaque("aw1_", 'M');
  NativeLifecycleV1::OpenActionWindow(schema, MakeWindow(aw_unhandled, "unported-response", {"white"}));
  ResponseHandlerRegistry<TestContext> incomplete_responses;
  bool unhandled_response_blocked = false;
  try { incomplete_responses.Resolve(context, schema, "white", aw_unhandled, 1, "accept"); }
  catch (const std::runtime_error& e) { unhandled_response_blocked = std::string(e.what()).find("UNSUPPORTED_NATIVE_RESPONSE") == 0; }
  assert(unhandled_response_blocked);
  assert(NativeLifecycleV1::FindWindow(schema, aw_unhandled)->status == "OPEN");
  assert(NativeLifecycleV1::CloseActionWindow(schema, aw_unhandled));

  // Mark/close lifecycle is versioned and explicit.
  NativeLifecycleV1::MarkWindowResolving(schema, aw2, 1);
  assert(NativeLifecycleV1::FindWindow(schema, aw2)->status == "RESOLVING");
  auto closed = NativeLifecycleV1::ValidateResponseEnvelope(schema, "black", aw2, 1, "skip_extra_move");
  assert(!closed.ok && closed.code == "CARD_RESPONSE_CLOSED");
  assert(NativeLifecycleV1::CloseActionWindow(schema, aw2));
  assert(!NativeLifecycleV1::CloseActionWindow(schema, aw2));
  assert(schema.action_windows.empty());

  NativeLifecycleV1::Validate(schema);
  std::cout << "native_lifecycle_v1_test: PASS\n";
  std::cout << "effects=" << NativeLifecycleV1::EffectCount(schema)
            << " pending_triggers=" << schema.pending_triggers.size()
            << " action_windows=" << schema.action_windows.size() << "\n";
  return 0;
}
