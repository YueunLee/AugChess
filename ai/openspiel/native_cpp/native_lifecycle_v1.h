#ifndef AUGMENT_CHESS_NATIVE_LIFECYCLE_V1_H_
#define AUGMENT_CHESS_NATIVE_LIFECYCLE_V1_H_

// Common Native lifecycle primitives derived from the V19 Card Authority
// State V2 contract. This file deliberately does not implement individual
// card effects. Rule-specific handlers remain responsible for interpreting
// effect/trigger/window payloads and for their game-state consequences.

#include <algorithm>
#include <cstdint>
#include <functional>
#include <map>
#include <optional>
#include <set>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

#include "native_state_schema_v1.h"

namespace open_spiel::augment_chess_v19_native_lifecycle {

using Schema = augment_chess_v19_native_schema::NativeStateSchemaV1;
using Effect = augment_chess_v19_native_schema::EffectInstance;
using Trigger = augment_chess_v19_native_schema::PendingTrigger;
using Window = augment_chess_v19_native_schema::ActionWindow;
using Timer = augment_chess_v19_native_schema::TimedEffect;
using Json = augment_chess_v19_native_schema::Json;

constexpr std::size_t kMaxEffectsTotal = 256;
constexpr std::size_t kMaxScopedEffects = 128;
constexpr std::size_t kMaxTimedEffects = 128;
constexpr std::size_t kMaxPendingTriggers = 128;
constexpr std::size_t kMaxActionWindows = 16;

inline bool IsToken(const std::string& value) {
  if (value.empty() || value.size() > 64 || value[0] < 'a' || value[0] > 'z') return false;
  for (char c : value) {
    if (!((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '-')) return false;
  }
  return true;
}

inline bool HasOpaqueId(const std::string& value, const std::string& prefix) {
  if (value.size() != prefix.size() + 43 || value.compare(0, prefix.size(), prefix) != 0) return false;
  for (std::size_t i = prefix.size(); i < value.size(); ++i) {
    const char c = value[i];
    if (!((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') ||
          (c >= '0' && c <= '9') || c == '_' || c == '-')) return false;
  }
  return true;
}
inline bool IsValidEffectId(const std::string& value,
                            const std::optional<std::string>& source_card_instance_id,
                            const std::string& kind) {
  if (HasOpaqueId(value, "fx1_")) return true;
  // V19 also uses `${cardInstanceId}:${cardId}` for card-owned progress
  // effects (e.g. Acceleration and Armistice). Preserve and validate that
  // source-issued identity instead of rejecting a valid effect as malformed.
  if (!source_card_instance_id || !HasOpaqueId(*source_card_instance_id, "ci1_")) return false;
  const std::string prefix = *source_card_instance_id + ":";
  if (value.compare(0, prefix.size(), prefix) != 0) return false;
  const std::string suffix = value.substr(prefix.size());
  if (suffix.empty()) return false;
  std::size_t begin = 0;
  while (begin < suffix.size()) {
    const auto end = suffix.find(':', begin);
    const auto token = suffix.substr(begin, end == std::string::npos ? std::string::npos : end - begin);
    if (token.empty()) return false;
    for (char c : token) {
      if (!((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '-')) return false;
    }
    if (end == std::string::npos) return true;
    begin = end + 1;
  }
  return false;
}

inline bool IsColor(const std::string& color) {
  return color == "white" || color == "black";
}

inline int ColorIndex(const std::string& color) {
  if (color == "white") return 0;
  if (color == "black") return 1;
  throw std::invalid_argument("invalid color: " + color);
}

enum class EffectScope { kGlobal, kColor, kPiece };

struct EffectLocation {
  EffectScope scope = EffectScope::kGlobal;
  std::string owner;
  std::size_t index = 0;
};

struct ResponseValidation {
  bool ok = false;
  std::string code;
};

class NativeLifecycleV1 {
 public:
  // Validate the structural contract that V19's Card Authority State V2
  // normalizer enforces for effect, timer, trigger, and response-window data.
  static void Validate(const Schema& state) {
    std::set<std::string> effect_ids;
    std::size_t total_effects = 0;
    auto validate_effects = [&](const std::vector<Effect>& effects, const char* scope) {
      if (effects.size() > kMaxScopedEffects) {
        throw std::invalid_argument(std::string("too many ") + scope + " effects");
      }
      for (const auto& effect : effects) {
        if (!IsValidEffectId(effect.effect_id, effect.source_card_instance_id, effect.kind) || !IsToken(effect.kind) ||
            effect.stacks < 1 || effect.stacks > 255 ||
            !effect.attributes.is_object() ||
            (effect.source_card_instance_id && !HasOpaqueId(*effect.source_card_instance_id, "ci1_"))) {
          throw std::invalid_argument(std::string("invalid ") + scope + " effect: id=" + effect.effect_id +
              ", kind=" + effect.kind + ", stacks=" + std::to_string(effect.stacks) +
              ", source=" + effect.source_card_instance_id.value_or("<none>") +
              ", attributes_object=" + (effect.attributes.is_object() ? "true" : "false"));
        }
        if (!effect_ids.insert(effect.effect_id).second) {
          throw std::invalid_argument("duplicate effectId across scopes");
        }
        ++total_effects;
      }
    };
    validate_effects(state.global_effects, "global");
    for (int player = 0; player < 2; ++player) validate_effects(state.color_effects[player], "color");
    for (const auto& [piece_id, effects] : state.piece_effects) {
      if (!state.pieces.count(piece_id)) throw std::invalid_argument("piece effect references unknown piece");
      validate_effects(effects, "piece");
    }
    if (total_effects > kMaxEffectsTotal) throw std::invalid_argument("too many effects in total");

    if (state.timed_effects.size() > kMaxTimedEffects) throw std::invalid_argument("too many timed effects");
    std::set<std::string> timed_ids;
    static const std::set<std::string> units = {
        "HALF_TURN", "OWN_TURN", "OPPONENT_TURN", "MOVE", "SERVER_MS"};
    for (const auto& timer : state.timed_effects) {
      if (!effect_ids.count(timer.effect_id) || !timed_ids.insert(timer.effect_id).second ||
          !units.count(timer.unit) || timer.remaining < 1 ||
          (timer.tick_color && !IsColor(*timer.tick_color))) {
        throw std::invalid_argument("invalid timed effect binding");
      }
    }

    if (state.pending_triggers.size() > kMaxPendingTriggers) throw std::invalid_argument("too many pending triggers");
    std::set<std::string> trigger_ids;
    for (const auto& trigger : state.pending_triggers) {
      if (!HasOpaqueId(trigger.trigger_id, "tr1_") || !trigger_ids.insert(trigger.trigger_id).second ||
          !IsToken(trigger.kind) || (trigger.actor && !IsColor(*trigger.actor)) ||
          (trigger.source_card_instance_id && !HasOpaqueId(*trigger.source_card_instance_id, "ci1_")) ||
          !trigger.payload.is_object()) {
        throw std::invalid_argument("invalid pending trigger");
      }
    }

    if (state.action_windows.size() > kMaxActionWindows) throw std::invalid_argument("too many action windows");
    std::set<std::string> window_ids;
    for (const auto& window : state.action_windows) {
      if (!HasOpaqueId(window.window_id, "aw1_") || !window_ids.insert(window.window_id).second ||
          !IsToken(window.kind) || window.version < 0 ||
          (window.status != "OPEN" && window.status != "RESOLVING") ||
          window.eligible_actors.empty() || window.eligible_actors.size() > 2 ||
          (window.source_card_instance_id && !HasOpaqueId(*window.source_card_instance_id, "ci1_")) ||
          !window.payload.is_object()) {
        throw std::invalid_argument("invalid action window");
      }
      std::set<std::string> actors;
      std::string previous;
      for (const auto& actor : window.eligible_actors) {
        if (!IsColor(actor) || !actors.insert(actor).second || (!previous.empty() && previous >= actor)) {
          throw std::invalid_argument("invalid action window eligibleActors order");
        }
        previous = actor;
      }
    }
  }

  static std::size_t EffectCount(const Schema& state) {
    std::size_t count = state.global_effects.size();
    for (const auto& effects : state.color_effects) count += effects.size();
    for (const auto& [_, effects] : state.piece_effects) count += effects.size();
    return count;
  }

  static std::optional<EffectLocation> FindEffect(const Schema& state, const std::string& id) {
    for (std::size_t i = 0; i < state.global_effects.size(); ++i)
      if (state.global_effects[i].effect_id == id) return EffectLocation{EffectScope::kGlobal, "", i};
    for (int p = 0; p < 2; ++p) for (std::size_t i = 0; i < state.color_effects[p].size(); ++i)
      if (state.color_effects[p][i].effect_id == id)
        return EffectLocation{EffectScope::kColor, p == 0 ? "white" : "black", i};
    for (const auto& [piece_id, effects] : state.piece_effects)
      for (std::size_t i = 0; i < effects.size(); ++i)
        if (effects[i].effect_id == id) return EffectLocation{EffectScope::kPiece, piece_id, i};
    return std::nullopt;
  }

  // Generic scoped effect insertion. IDs are globally unique across all scopes,
  // matching normalizeEffectsV2's effectIds set.
  static void AddEffect(Schema& state, EffectScope scope, const std::string& owner, Effect effect) {
    if (FindEffect(state, effect.effect_id)) throw std::invalid_argument("effectId already exists");
    if (!IsValidEffectId(effect.effect_id, effect.source_card_instance_id, effect.kind) || !IsToken(effect.kind) ||
        effect.stacks < 1 || effect.stacks > 255 || !effect.attributes.is_object() ||
        (effect.source_card_instance_id && !HasOpaqueId(*effect.source_card_instance_id, "ci1_"))) {
      throw std::invalid_argument("invalid effect insertion");
    }
    if (EffectCount(state) >= kMaxEffectsTotal) throw std::invalid_argument("effect capacity exceeded");
    switch (scope) {
      case EffectScope::kGlobal:
        if (!owner.empty()) throw std::invalid_argument("global effect owner must be empty");
        if (state.global_effects.size() >= kMaxScopedEffects) throw std::invalid_argument("global effect capacity exceeded");
        state.global_effects.push_back(std::move(effect));
        break;
      case EffectScope::kColor: {
        const int index = ColorIndex(owner);
        if (state.color_effects[index].size() >= kMaxScopedEffects) throw std::invalid_argument("color effect capacity exceeded");
        state.color_effects[index].push_back(std::move(effect));
        break;
      }
      case EffectScope::kPiece:
        if (owner.empty() || !state.pieces.count(owner)) throw std::invalid_argument("piece effect owner not found");
        if (state.piece_effects[owner].size() >= kMaxScopedEffects) throw std::invalid_argument("piece effect capacity exceeded");
        state.piece_effects[owner].push_back(std::move(effect));
        break;
    }
    Validate(state);
  }

  // Mirrors V19 setColorProgressEffect: remove all effects of the same kind
  // from one color scope, then append a replacement if effect_id_source exists.
  static void SetColorEffectByKind(Schema& state, const std::string& color,
                                   const std::string& kind,
                                   const std::optional<std::string>& effect_id,
                                   Effect replacement) {
    const int index = ColorIndex(color);
    if (!IsToken(kind) || replacement.kind != kind) throw std::invalid_argument("invalid color effect replacement kind");
    auto& effects = state.color_effects[index];
    std::vector<std::string> removed_ids;
    effects.erase(std::remove_if(effects.begin(), effects.end(), [&](const Effect& item) {
      if (item.kind != kind) return false;
      removed_ids.push_back(item.effect_id);
      return true;
    }), effects.end());
    for (const auto& id : removed_ids) RemoveTimerBinding(state, id);
    if (effect_id) {
      replacement.effect_id = *effect_id;
      AddEffect(state, EffectScope::kColor, color, std::move(replacement));
    }
    Validate(state);
  }

  static bool RemoveEffect(Schema& state, const std::string& id) {
    bool removed = false;
    auto erase = [&](std::vector<Effect>& effects) {
      const auto before = effects.size();
      effects.erase(std::remove_if(effects.begin(), effects.end(), [&](const Effect& item) {
        return item.effect_id == id;
      }), effects.end());
      removed = removed || effects.size() != before;
    };
    erase(state.global_effects);
    for (auto& effects : state.color_effects) erase(effects);
    for (auto it = state.piece_effects.begin(); it != state.piece_effects.end();) {
      erase(it->second);
      if (it->second.empty()) it = state.piece_effects.erase(it);
      else ++it;
    }
    if (removed) RemoveTimerBinding(state, id);
    Validate(state);
    return removed;
  }

  static void BindTimer(Schema& state, Timer timer) {
    if (!FindEffect(state, timer.effect_id)) throw std::invalid_argument("timer must reference an existing effect");
    if (state.timed_effects.size() >= kMaxTimedEffects) throw std::invalid_argument("timed effect capacity exceeded");
    if (std::any_of(state.timed_effects.begin(), state.timed_effects.end(), [&](const Timer& item) {
          return item.effect_id == timer.effect_id;
        })) throw std::invalid_argument("effect already has a timer binding");
    if (timer.remaining < 1 ||
        (timer.unit != "HALF_TURN" && timer.unit != "OWN_TURN" && timer.unit != "OPPONENT_TURN" &&
         timer.unit != "MOVE" && timer.unit != "SERVER_MS") ||
        (timer.tick_color && !IsColor(*timer.tick_color))) throw std::invalid_argument("invalid timer binding");
    state.timed_effects.push_back(std::move(timer));
    Validate(state);
  }

  // The source schema defines timer units, but the uploaded V19 source has no
  // single generic timer-decrement function. We therefore expose timer lookup
  // and binding/removal only; expiry must be emitted by a concrete rule handler.
  static void RemoveTimerBinding(Schema& state, const std::string& effect_id) {
    state.timed_effects.erase(std::remove_if(state.timed_effects.begin(), state.timed_effects.end(),
      [&](const Timer& timer) { return timer.effect_id == effect_id; }), state.timed_effects.end());
  }

  static void QueueTrigger(Schema& state, Trigger trigger) {
    if (state.pending_triggers.size() >= kMaxPendingTriggers) throw std::invalid_argument("pending trigger capacity exceeded");
    if (std::any_of(state.pending_triggers.begin(), state.pending_triggers.end(), [&](const Trigger& item) {
          return item.trigger_id == trigger.trigger_id;
        })) throw std::invalid_argument("triggerId already exists");
    if (!HasOpaqueId(trigger.trigger_id, "tr1_") || !IsToken(trigger.kind) ||
        (trigger.actor && !IsColor(*trigger.actor)) ||
        (trigger.source_card_instance_id && !HasOpaqueId(*trigger.source_card_instance_id, "ci1_")) ||
        !trigger.payload.is_object()) throw std::invalid_argument("invalid trigger insertion");
    state.pending_triggers.push_back(std::move(trigger));
    Validate(state);
  }

  static bool RemoveTrigger(Schema& state, const std::string& trigger_id) {
    const auto before = state.pending_triggers.size();
    state.pending_triggers.erase(std::remove_if(state.pending_triggers.begin(), state.pending_triggers.end(),
      [&](const Trigger& trigger) { return trigger.trigger_id == trigger_id; }), state.pending_triggers.end());
    Validate(state);
    return state.pending_triggers.size() != before;
  }

  // Mirrors the ordering in V19 v12AdvanceTurnEffects: due triggers are first
  // grouped by the explicit source order premove -> rule-ticket -> trolley,
  // preserving original insertion order within each kind. The caller must
  // register a real rule handler before consuming any returned trigger.
  static std::vector<Trigger> DueTriggersByPriority(const Schema& state,
                                                    const std::string& actor,
                                                    std::uint64_t current_ply,
                                                    const std::vector<std::string>& priority) {
    if (!IsColor(actor)) throw std::invalid_argument("invalid trigger actor");
    std::set<std::string> unique_kinds;
    for (const auto& kind : priority) {
      if (!IsToken(kind) || !unique_kinds.insert(kind).second)
        throw std::invalid_argument("invalid or duplicate trigger phase priority");
    }
    std::vector<Trigger> due;
    for (const auto& kind : priority) {
      for (const auto& trigger : state.pending_triggers) {
        if (trigger.kind != kind || !trigger.actor || *trigger.actor != actor) continue;
        auto it = trigger.payload.find("duePly");
        if (it == trigger.payload.end() || !it->is_number_integer()) continue;
        if (it->is_number_unsigned()) {
          if (it->get<std::uint64_t>() <= current_ply) due.push_back(trigger);
        } else {
          const auto due_ply = it->get<std::int64_t>();
          if (due_ply >= 0 && static_cast<std::uint64_t>(due_ply) <= current_ply) due.push_back(trigger);
        }
      }
    }
    return due;
  }

  static std::vector<Trigger> DueV12TurnStartTriggers(const Schema& state,
                                                       const std::string& actor,
                                                       std::uint64_t current_ply) {
    // Exact kind order in V19 v12AdvanceTurnEffects.
    return DueTriggersByPriority(state, actor, current_ply,
                                 {"premove", "rule-ticket", "trolley"});
  }

  static void ConsumeTriggers(Schema& state, const std::vector<std::string>& trigger_ids) {
    std::set<std::string> ids(trigger_ids.begin(), trigger_ids.end());
    if (ids.size() != trigger_ids.size()) throw std::invalid_argument("duplicate trigger consumption id");
    for (const auto& id : ids) {
      if (std::none_of(state.pending_triggers.begin(), state.pending_triggers.end(), [&](const Trigger& t) { return t.trigger_id == id; }))
        throw std::invalid_argument("cannot consume missing trigger");
    }
    state.pending_triggers.erase(std::remove_if(state.pending_triggers.begin(), state.pending_triggers.end(),
      [&](const Trigger& trigger) { return ids.count(trigger.trigger_id) != 0; }), state.pending_triggers.end());
    Validate(state);
  }

  // V19 replaces an existing window with the same ID, then appends the new
  // window. This order is important because window vector order is observable.
  static void OpenActionWindow(Schema& state, Window window) {
    if (!HasOpaqueId(window.window_id, "aw1_") || !IsToken(window.kind) || window.version < 0 ||
        window.status != "OPEN" || window.eligible_actors.empty() || window.eligible_actors.size() > 2 ||
        (window.source_card_instance_id && !HasOpaqueId(*window.source_card_instance_id, "ci1_")) ||
        !window.payload.is_object()) throw std::invalid_argument("invalid action window open");
    std::set<std::string> actors(window.eligible_actors.begin(), window.eligible_actors.end());
    if (actors.size() != window.eligible_actors.size() ||
        std::any_of(actors.begin(), actors.end(), [](const std::string& actor) { return !IsColor(actor); }))
      throw std::invalid_argument("invalid action window actors");
    std::sort(window.eligible_actors.begin(), window.eligible_actors.end());
    auto& windows = state.action_windows;
    windows.erase(std::remove_if(windows.begin(), windows.end(), [&](const Window& current) {
      return current.window_id == window.window_id;
    }), windows.end());
    if (windows.size() >= kMaxActionWindows) throw std::invalid_argument("action window capacity exceeded");
    windows.push_back(std::move(window));
    Validate(state);
  }

  static Window* FindWindow(Schema& state, const std::string& id) {
    auto it = std::find_if(state.action_windows.begin(), state.action_windows.end(),
      [&](const Window& window) { return window.window_id == id; });
    return it == state.action_windows.end() ? nullptr : &*it;
  }
  static const Window* FindWindow(const Schema& state, const std::string& id) {
    auto it = std::find_if(state.action_windows.begin(), state.action_windows.end(),
      [&](const Window& window) { return window.window_id == id; });
    return it == state.action_windows.end() ? nullptr : &*it;
  }

  static ResponseValidation ValidateResponseEnvelope(const Schema& state,
                                                       const std::string& actor,
                                                       const std::string& window_id,
                                                       int window_version,
                                                       const std::string& choice,
                                                       const std::optional<std::string>& expected_kind = std::nullopt) {
    const Window* window = FindWindow(state, window_id);
    if (!window || (expected_kind && window->kind != *expected_kind)) return {false, "CARD_RESPONSE_NOT_FOUND"};
    if (window->status != "OPEN") return {false, "CARD_RESPONSE_CLOSED"};
    if (window->version != window_version) return {false, "STALE_CARD_RESPONSE"};
    if (std::find(window->eligible_actors.begin(), window->eligible_actors.end(), actor) == window->eligible_actors.end())
      return {false, "CARD_RESPONSE_NOT_ELIGIBLE"};
    if (!IsChoiceToken(choice)) return {false, "CARD_RESPONSE_INVALID_CHOICE"};
    return {true, "OK"};
  }

  static bool IsChoiceToken(const std::string& choice) {
    if (choice.empty() || choice.size() > 64 || choice[0] < 'a' || choice[0] > 'z') return false;
    for (char c : choice) if (!((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_')) return false;
    return true;
  }

  static void MarkWindowResolving(Schema& state, const std::string& window_id, int version) {
    Window* window = FindWindow(state, window_id);
    if (!window || window->status != "OPEN" || window->version != version)
      throw std::invalid_argument("cannot transition action window to RESOLVING");
    window->status = "RESOLVING";
    Validate(state);
  }

  static bool CloseActionWindow(Schema& state, const std::string& window_id) {
    const auto before = state.action_windows.size();
    state.action_windows.erase(std::remove_if(state.action_windows.begin(), state.action_windows.end(),
      [&](const Window& window) { return window.window_id == window_id; }), state.action_windows.end());
    Validate(state);
    return state.action_windows.size() != before;
  }
};

// Handler registry separates shared scheduling/validation from rule-specific
// consequences. A missing handler is an explicit unsupported-rule error; it
// never silently consumes the trigger/window.
template <typename Context>
class TriggerHandlerRegistry {
 public:
  using Handler = std::function<void(Context&, Schema&, const Trigger&)>;
  // The V19 turn-start path performs profile/state-specific cleanup and one
  // early-return guard before consuming due triggers. Those predicates depend
  // on game rules outside this generic lifecycle layer, so the caller supplies
  // a hook. Return false to commit only the hook's cleanup and defer all due
  // triggers without consuming them.
  using PreDispatchHook = std::function<bool(Context&, Schema&, const std::string&,
                                             std::uint64_t)>;
  void Register(const std::string& kind, Handler handler) {
    if (!IsToken(kind) || !handler || handlers_.count(kind)) throw std::invalid_argument("invalid/duplicate trigger handler");
    handlers_.emplace(kind, std::move(handler));
  }

  void Dispatch(Schema& schema, Context& context, const std::string& actor,
                std::uint64_t current_ply,
                const std::vector<std::string>& phase_priority,
                const PreDispatchHook& pre_dispatch = {}) const {
    Schema working = schema;
    Context working_context = context;
    if (pre_dispatch && !pre_dispatch(working_context, working, actor, current_ply)) {
      // Mirrors the V19 turn-start early return: pre-trigger cleanup is kept,
      // but the due trigger batch remains pending.
      NativeLifecycleV1::Validate(working);
      schema = std::move(working);
      context = std::move(working_context);
      return;
    }
    const auto due = NativeLifecycleV1::DueTriggersByPriority(working, actor, current_ply, phase_priority);
    if (due.empty()) {
      NativeLifecycleV1::Validate(working);
      schema = std::move(working);
      context = std::move(working_context);
      return;
    }
    for (const auto& trigger : due) {
      if (!handlers_.count(trigger.kind))
        throw std::runtime_error("UNSUPPORTED_NATIVE_TRIGGER: " + trigger.kind);
    }
    // V19 removes the complete due batch before resolving its members. Apply
    // the same order to transaction-local copies: callbacks can add follow-up
    // triggers without those being accidentally consumed by this batch.
    std::vector<std::string> consumed;
    consumed.reserve(due.size());
    for (const auto& trigger : due) consumed.push_back(trigger.trigger_id);
    NativeLifecycleV1::ConsumeTriggers(working, consumed);
    for (const auto& trigger : due) {
      handlers_.at(trigger.kind)(working_context, working, trigger);
    }
    schema = std::move(working);
    context = std::move(working_context);
  }

  void DispatchV12TurnStart(Schema& schema, Context& context,
                            const std::string& actor, std::uint64_t current_ply,
                            const PreDispatchHook& pre_dispatch = {}) const {
    Dispatch(schema, context, actor, current_ply,
             {"premove", "rule-ticket", "trolley"}, pre_dispatch);
  }

 private:
  std::map<std::string, Handler> handlers_;
};

template <typename Context>
class ResponseHandlerRegistry {
 public:
  using Handler = std::function<void(Context&, Schema&, const Window&, const std::string&)>;
  void Register(const std::string& kind, Handler handler) {
    if (!IsToken(kind) || !handler || handlers_.count(kind)) throw std::invalid_argument("invalid/duplicate response handler");
    handlers_.emplace(kind, std::move(handler));
  }

  void Resolve(Context& context, Schema& schema, const std::string& actor,
               const std::string& window_id, int version, const std::string& choice) const {
    const Window* found = NativeLifecycleV1::FindWindow(schema, window_id);
    if (!found) throw std::runtime_error("CARD_RESPONSE_NOT_FOUND");
    const auto validation = NativeLifecycleV1::ValidateResponseEnvelope(
        schema, actor, window_id, version, choice, found->kind);
    if (!validation.ok) throw std::runtime_error(validation.code);
    auto handler = handlers_.find(found->kind);
    if (handler == handlers_.end()) throw std::runtime_error("UNSUPPORTED_NATIVE_RESPONSE: " + found->kind);
    const Window snapshot = *found;
    Schema working = schema;
    Context working_context = context;
    handler->second(working_context, working, snapshot, choice);
    NativeLifecycleV1::CloseActionWindow(working, window_id);
    schema = std::move(working);
    context = std::move(working_context);
  }

 private:
  std::map<std::string, Handler> handlers_;
};

}  // namespace open_spiel::augment_chess_v19_native_lifecycle

#endif  // AUGMENT_CHESS_NATIVE_LIFECYCLE_V1_H_
