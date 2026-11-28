#ifndef AUGMENT_CHESS_NATIVE_STATE_SCHEMA_V1_H_
#define AUGMENT_CHESS_NATIVE_STATE_SCHEMA_V1_H_

// Typed native counterpart of the V19 card-authority state primitives.
// The JSON extension fields intentionally preserve source-defined attributes
// without interpreting rules that have not yet been ported.

#include <array>
#include <map>
#include <optional>
#include <string>
#include <vector>

#include "open_spiel/json/include/nlohmann/json.hpp"

namespace open_spiel::augment_chess_v19_native_schema {
using Json = nlohmann::json;

struct PieceInstance {
  std::string instance_id;
  std::string color;          // "white" or "black"
  std::string base_type;      // normalized Native movement type
  std::string source_base_type;  // exact V19 spelling, preserved for replay snapshots
  std::optional<std::string> type_override;
  std::optional<std::string> source_type_override;  // exact V19 spelling
  std::vector<std::string> statuses;
  Json attributes = Json::object();
};

struct CardInstance {
  std::string card_id;
  std::string card_instance_id;
  std::string status;         // AVAILABLE/APPLIED/CONSUMED/LOCKED/PENDING
  std::optional<int> uses_remaining;
  std::string acquired_phase;
  Json attributes = Json::object();
};

struct BoardInstallation {
  std::string installation_id;
  std::string kind;
  std::optional<std::string> owner;
  std::optional<std::string> source_card_instance_id;
  std::vector<std::string> statuses;
  Json attributes = Json::object();
  int row = 0;
  int col = 0;
};

struct TerrainCell {
  std::string kind;
  std::optional<std::string> owner;
  std::optional<std::string> source_card_instance_id;
  std::vector<std::string> statuses;
  Json attributes = Json::object();
  int row = 0;
  int col = 0;
};

struct EffectInstance {
  std::string effect_id;
  std::string kind;
  std::optional<std::string> source_card_instance_id;
  int stacks = 1;
  Json attributes = Json::object();
};

struct TimedEffect {
  std::string effect_id;
  std::string unit;
  int remaining = 1;
  std::optional<std::string> tick_color;
};

struct PendingTrigger {
  std::string trigger_id;
  std::string kind;
  std::optional<std::string> actor;
  std::optional<std::string> source_card_instance_id;
  Json payload = Json::object();
};

struct ActionWindow {
  std::string window_id;
  std::string kind;
  int version = 0;
  std::string status;
  std::vector<std::string> eligible_actors;
  std::optional<std::string> source_card_instance_id;
  Json payload = Json::object();
};

struct DraftState {
  int schema_version = 2;
  int version = 0;
  std::string phase = "COMPLETE";
  std::string status = "COMPLETE";
  int pick_index = 0;
  std::optional<std::string> picking_color;
  Json offer = nullptr;
};

struct RngState {
  int schema_version = 1;
  std::string algorithm;
  std::string game_id;
  std::string ruleset_version;
  std::string catalog_version;
  std::string commitment;
  std::uint64_t word_cursor = 0;
};

struct NativeStateSchemaV1 {
  // V19 identity and profile metadata.
  int schema_version = 1;
  std::string game_id;
  std::string engine_version;
  std::string catalog_version;
  std::string ruleset_version;
  std::string catalog_hash;

  // Stable board-square -> PieceInstance identity mapping.
  std::array<std::string, 64> piece_ids{};
  std::map<std::string, PieceInstance> pieces;

  // Inventory/draft. The Native action registry contains a growing set of
  // source-pinned ACTIVE-card handlers. Draft selection remains outside the
  // AI action space; any unregistered card or unsupported catalog contract
  // is rejected by the Native state boundary.
  std::array<std::vector<CardInstance>, 2> inventories;
  DraftState draft;

  // Board objects and all effect scopes.
  std::array<std::vector<BoardInstallation>, 64> installations;
  std::array<std::optional<TerrainCell>, 64> terrain;
  std::vector<EffectInstance> global_effects;
  std::array<std::vector<EffectInstance>, 2> color_effects;
  std::map<std::string, std::vector<EffectInstance>> piece_effects;
  std::vector<TimedEffect> timed_effects;

  // Trigger/response sequencing and source RNG cursor.
  std::vector<PendingTrigger> pending_triggers;
  std::vector<ActionWindow> action_windows;
  RngState rng;
  std::uint64_t visibility_salt = 0;
  std::uint64_t endgame_salt = 0;
};

}  // namespace open_spiel::augment_chess_v19_native_schema

#endif  // AUGMENT_CHESS_NATIVE_STATE_SCHEMA_V1_H_
