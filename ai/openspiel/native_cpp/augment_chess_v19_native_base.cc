// Native OpenSpiel implementation of the V19 base-board ruleset.
// Source contract: src/engine-v19-source.js, AUGMENT_BASE_RULESET_VERSION
// "augment-base-no-cards-v2". This is deliberately NOT the full card/effect
// game. Unsupported card/effect state is outside this game's contract.

#include <algorithm>
#include <array>
#include <cmath>
#include <cctype>
#include <cstdint>
#include <cstdlib>
#include <limits>
#include <memory>
#include <sstream>
#include <stdexcept>
#include <string>
#include <tuple>
#include <utility>
#include <vector>

#include "open_spiel/game_parameters.h"
#include "open_spiel/spiel.h"
#include "open_spiel/spiel_utils.h"
#include "open_spiel/abseil-cpp/absl/types/span.h"

namespace open_spiel::augment_chess_v19_native_base {
namespace {

constexpr int kPlayers = 2;
constexpr int kActionCap = 2000;
constexpr int kBoardFeatureSize = 64 * 12;
constexpr int kMetaOffset = kBoardFeatureSize;
constexpr int kCandidateCountFeature = kMetaOffset + 78;
constexpr int kCandidateFeatureOffset = kCandidateCountFeature + 1;
constexpr int kCandidateFeatureSize = 6;
constexpr int kTensorSize = kCandidateFeatureOffset + kActionCap * kCandidateFeatureSize;
constexpr char kDefaultFen[] = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";

const GameType kGameType{
    /*short_name=*/"augment_chess_v19_native_base_dev",
    /*long_name=*/"Augment Chess V19 Native Base Rules (Development Subgame)",
    GameType::Dynamics::kSequential,
    GameType::ChanceMode::kDeterministic,
    GameType::Information::kPerfectInformation,
    GameType::Utility::kZeroSum,
    GameType::RewardModel::kTerminal,
    /*max_num_players=*/2,
    /*min_num_players=*/2,
    /*provides_information_state_string=*/true,
    /*provides_information_state_tensor=*/true,
    /*provides_observation_string=*/true,
    /*provides_observation_tensor=*/true,
    /*parameter_specification=*/{{"fen", GameParameter(std::string(kDefaultFen))}}};

struct Move {
  int from = 0;  // a8=0 ... h1=63
  int to = 0;
  char promotion = 0;  // q/r/b/n, otherwise 0
  bool en_passant = false;
  bool castle = false;
  char captured = 0;
  char moving = 0;

  std::string Uci() const {
    auto sq = [](int x) {
      std::string s;
      s.push_back(static_cast<char>('a' + x % 8));
      s.push_back(static_cast<char>('8' - x / 8));
      return s;
    };
    std::string out = sq(from) + sq(to);
    if (promotion) out.push_back(static_cast<char>(std::tolower(promotion)));
    return out;
  }
};

struct Position {
  std::array<char, 64> board{};  // uppercase white, lowercase black, '.' empty
  int turn = 0;                  // 0 white, 1 black
  bool wk = true, wq = true, bk = true, bq = true;
  int ep = -1;
  int halfmove = 0;
  int fullmove = 1;
  bool terminal = false;
  int winner = -1;               // -1 draw/none, 0 white, 1 black
  std::string termination;
};

bool OnBoard(int r, int c) { return r >= 0 && r < 8 && c >= 0 && c < 8; }
int Side(char p) {
  if (p == '.' || p == 0) return -1;
  return std::isupper(static_cast<unsigned char>(p)) ? 0 : 1;
}
char Lower(char p) { return static_cast<char>(std::tolower(static_cast<unsigned char>(p))); }
std::string Square(int idx) {
  std::string s;
  s.push_back(static_cast<char>('a' + idx % 8));
  s.push_back(static_cast<char>('8' - idx / 8));
  return s;
}
int ParseSquare(const std::string& s) {
  if (s.size() != 2 || s[0] < 'a' || s[0] > 'h' || s[1] < '1' || s[1] > '8') return -1;
  return (8 - (s[1] - '0')) * 8 + (s[0] - 'a');
}

std::vector<std::string> Split(const std::string& s) {
  std::istringstream in(s);
  std::vector<std::string> v;
  for (std::string x; in >> x;) v.push_back(x);
  return v;
}

Position ParseFen(const std::string& fen) {
  auto f = Split(fen);
  if (f.size() != 6) throw std::invalid_argument("FEN must have six fields");
  Position p;
  p.board.fill('.');
  auto ranks = [&]() {
    std::vector<std::string> v;
    std::stringstream ss(f[0]);
    for (std::string x; std::getline(ss, x, '/');) v.push_back(x);
    return v;
  }();
  if (ranks.size() != 8) throw std::invalid_argument("FEN must have eight ranks");
  for (int r = 0; r < 8; ++r) {
    int c = 0;
    for (char x : ranks[r]) {
      if (x >= '1' && x <= '8') c += x - '0';
      else if (std::string("prnbqkPRNBQK").find(x) != std::string::npos) {
        if (c >= 8) throw std::invalid_argument("FEN rank overflow");
        p.board[r * 8 + c++] = x;
      } else throw std::invalid_argument("Unsupported FEN piece");
    }
    if (c != 8) throw std::invalid_argument("FEN rank has wrong width");
  }
  if (f[1] != "w" && f[1] != "b") throw std::invalid_argument("Invalid FEN turn");
  p.turn = f[1] == "w" ? 0 : 1;
  if (f[2] != "-") {
    for (char c : f[2]) {
      if (c == 'K') p.wk = true;
      else if (c == 'Q') p.wq = true;
      else if (c == 'k') p.bk = true;
      else if (c == 'q') p.bq = true;
      else throw std::invalid_argument("Invalid FEN castling rights");
    }
  } else p.wk = p.wq = p.bk = p.bq = false;
  p.ep = f[3] == "-" ? -1 : ParseSquare(f[3]);
  if (f[3] != "-" && p.ep < 0) throw std::invalid_argument("Invalid FEN en-passant square");
  try {
    p.halfmove = std::stoi(f[4]);
    p.fullmove = std::stoi(f[5]);
  } catch (...) { throw std::invalid_argument("Invalid FEN counters"); }
  if (p.halfmove < 0 || p.fullmove < 1) throw std::invalid_argument("Invalid FEN counters");
  int white_king = 0, black_king = 0;
  for (char c : p.board) { white_king += c == 'K'; black_king += c == 'k'; }
  if (white_king != 1 || black_king != 1)
    throw std::invalid_argument("Non-terminal base positions require exactly one king per player");
  return p;
}

std::string ToFen(const Position& p) {
  std::ostringstream out;
  for (int r = 0; r < 8; ++r) {
    int empty = 0;
    for (int c = 0; c < 8; ++c) {
      char x = p.board[r * 8 + c];
      if (x == '.') ++empty;
      else { if (empty) out << empty; empty = 0; out << x; }
    }
    if (empty) out << empty;
    if (r != 7) out << '/';
  }
  out << (p.turn == 0 ? " w " : " b ");
  std::string rights;
  if (p.wk) rights += 'K'; if (p.wq) rights += 'Q';
  if (p.bk) rights += 'k'; if (p.bq) rights += 'q';
  out << (rights.empty() ? "-" : rights) << ' ';
  out << (p.ep < 0 ? "-" : Square(p.ep)) << ' ' << p.halfmove << ' ' << p.fullmove;
  return out.str();
}

bool PathClear(const Position& p, int from, int to) {
  int fr = from / 8, fc = from % 8, tr = to / 8, tc = to % 8;
  int dr = (tr > fr) - (tr < fr), dc = (tc > fc) - (tc < fc);
  int r = fr + dr, c = fc + dc;
  while (r != tr || c != tc) {
    if (p.board[r * 8 + c] != '.') return false;
    r += dr; c += dc;
  }
  return true;
}

// Mirrors isSquareAttacked$1 (source lines ~31532-31591), used only by castling.
bool SquareAttacked(const Position& p, int target, int by) {
  const int tr = target / 8, tc = target % 8;
  const char pawn = by == 0 ? 'P' : 'p';
  const int source_r = tr - (by == 0 ? -1 : 1);
  for (int dc : {-1, 1}) {
    int sc = tc + dc;
    if (OnBoard(source_r, sc) && p.board[source_r * 8 + sc] == pawn) return true;
  }
  constexpr int knight[8][2] = {{-2,-1},{-2,1},{-1,-2},{-1,2},{1,-2},{1,2},{2,-1},{2,1}};
  for (auto& d : knight) {
    int r = tr + d[0], c = tc + d[1];
    if (OnBoard(r,c) && p.board[r*8+c] == (by == 0 ? 'N' : 'n')) return true;
  }
  for (int dr = -1; dr <= 1; ++dr) for (int dc = -1; dc <= 1; ++dc) {
    if (!dr && !dc) continue;
    int r = tr + dr, c = tc + dc;
    if (OnBoard(r,c) && p.board[r*8+c] == (by == 0 ? 'K' : 'k')) return true;
  }
  constexpr int orth[4][2] = {{-1,0},{1,0},{0,-1},{0,1}};
  constexpr int diag[4][2] = {{-1,-1},{-1,1},{1,-1},{1,1}};
  auto ray = [&](const int dirs[4][2], bool diagonal) {
    for (int i = 0; i < 4; ++i) {
      int r = tr + dirs[i][0], c = tc + dirs[i][1];
      while (OnBoard(r,c)) {
        char x = p.board[r*8+c];
        if (x != '.') {
          if (Side(x) == by) {
            char q = Lower(x);
            if (q == 'q' || (diagonal && q == 'b') || (!diagonal && q == 'r')) return true;
          }
          break;
        }
        r += dirs[i][0]; c += dirs[i][1];
      }
    }
    return false;
  };
  return ray(orth, false) || ray(diag, true);
}

bool CastleAllowed(const Position& p, int actor, int from, int to, bool* king_side) {
  int home = actor == 0 ? 7 : 0;
  if (from != home * 8 + 4 || to / 8 != home) return false;
  bool ks = to % 8 == 6, qs = to % 8 == 2;
  if (!ks && !qs) return false;
  bool right = actor == 0 ? (ks ? p.wk : p.wq) : (ks ? p.bk : p.bq);
  if (!right) return false;
  int rook_col = ks ? 7 : 0;
  char rook = actor == 0 ? 'R' : 'r';
  if (p.board[home*8+rook_col] != rook) return false;
  if (ks) {
    if (p.board[home*8+5] != '.' || p.board[home*8+6] != '.') return false;
    if (SquareAttacked(p, home*8+4, 1-actor) || SquareAttacked(p, home*8+5, 1-actor) || SquareAttacked(p, home*8+6, 1-actor)) return false;
  } else {
    if (p.board[home*8+1] != '.' || p.board[home*8+2] != '.' || p.board[home*8+3] != '.') return false;
    if (SquareAttacked(p, home*8+4, 1-actor) || SquareAttacked(p, home*8+3, 1-actor) || SquareAttacked(p, home*8+2, 1-actor)) return false;
  }
  *king_side = ks;
  return true;
}

// Mirrors validatePromotion / castleDetails / pseudoLegalMove /
// planAugmentBaseMove in src/engine-v19-source.js (~31583-31684).
bool GeometricallyLegal(const Position& p, int actor, int from, int to,
                        char promotion, Move* result) {
  if (from < 0 || from >= 64 || to < 0 || to >= 64 || from == to) return false;
  char piece = p.board[from], target = p.board[to];
  if (piece == '.' || Side(piece) != actor || (target != '.' && Side(target) == actor)) return false;
  int fr=from/8, fc=from%8, tr=to/8, tc=to%8;
  int dr=tr-fr, dc=tc-fc, adr=std::abs(dr), adc=std::abs(dc);
  char type=Lower(piece);
  bool ep=false, castle=false, ks=false;
  if (type == 'p') {
    int dir = actor == 0 ? -1 : 1;
    int start = actor == 0 ? 6 : 1;
    bool valid=false;
    if (dc==0 && dr==dir && target=='.') valid=true;
    if (dc==0 && dr==2*dir && fr==start && target=='.' && p.board[(fr+dir)*8+fc]=='.') valid=true;
    if (adc==1 && dr==dir && target!='.') valid=true;
    if (adc==1 && dr==dir && target=='.' && p.ep==to && p.board[fr*8+tc]==(actor==0?'p':'P')) { valid=true; ep=true; }
    if (!valid) return false;
    bool reaches_last = tr == (actor==0?0:7);
    bool captures_king = target != '.' && Lower(target)=='k';
    if (reaches_last && !captures_king) {
      if (promotion!='q' && promotion!='r' && promotion!='b' && promotion!='n') return false;
    } else if (promotion != 0) return false;
  } else if (type=='n') {
    if (!((adr==2&&adc==1)||(adr==1&&adc==2)) || promotion) return false;
  } else if (type=='b') {
    if (adr!=adc || !PathClear(p,from,to) || promotion) return false;
  } else if (type=='r') {
    if (!((dr==0)||(dc==0)) || !PathClear(p,from,to) || promotion) return false;
  } else if (type=='q') {
    if (!(dr==0 || dc==0 || adr==adc) || !PathClear(p,from,to) || promotion) return false;
  } else if (type=='k') {
    if (std::max(adr,adc)<=1) { if (promotion) return false; }
    else if (dr==0 && adc==2 && target=='.' && CastleAllowed(p,actor,from,to,&ks)) { castle=true; if (promotion) return false; }
    else return false;
  } else return false;
  result->from=from; result->to=to; result->promotion=promotion;
  result->en_passant=ep; result->castle=castle; result->moving=piece;
  result->captured=ep ? p.board[(fr)*8+tc] : target;
  (void)ks;
  return true;
}

// Mirrors tryAugmentBaseMove state construction and castling-right updates
// (~31685-31770); terminal lifecycle is handled after this geometric step.
Position ApplyGeometry(const Position& p, const Move& m, int actor) {
  Position n=p;
  char piece=n.board[m.from];
  int fr=m.from/8, fc=m.from%8, tr=m.to/8, tc=m.to%8;
  char captured=n.board[m.to];
  if (m.en_passant) { captured=n.board[fr*8+tc]; n.board[fr*8+tc]='.'; }
  n.board[m.from]='.';
  n.board[m.to]=m.promotion ? (actor==0?static_cast<char>(std::toupper(m.promotion)):static_cast<char>(std::tolower(m.promotion))) : piece;
  if (m.castle) {
    int rook_from=tc==6?fr*8+7:fr*8;
    int rook_to=tc==6?fr*8+5:fr*8+3;
    n.board[rook_to]=n.board[rook_from]; n.board[rook_from]='.';
  }
  if (piece=='K') n.wk=n.wq=false;
  if (piece=='k') n.bk=n.bq=false;
  if (piece=='R') { if (fr==7&&fc==0)n.wq=false; if(fr==7&&fc==7)n.wk=false; }
  if (piece=='r') { if (fr==0&&fc==0)n.bq=false; if(fr==0&&fc==7)n.bk=false; }
  int capture_square = m.en_passant ? fr*8+tc : m.to;
  if (captured=='R') { if(capture_square/8==7&&capture_square%8==0)n.wq=false; if(capture_square/8==7&&capture_square%8==7)n.wk=false; }
  if (captured=='r') { if(capture_square/8==0&&capture_square%8==0)n.bq=false; if(capture_square/8==0&&capture_square%8==7)n.bk=false; }
  bool pawn=Lower(piece)=='p';
  n.ep = pawn && std::abs(tr-fr)==2 ? ((fr+tr)/2)*8+fc : -1;
  n.halfmove = pawn || captured!='.' ? 0 : p.halfmove+1;
  bool captured_king = Lower(captured)=='k';
  n.turn = captured_king ? actor : 1-actor;
  n.fullmove = p.fullmove + ((!captured_king && actor==1) ? 1 : 0);
  n.terminal=false; n.winner=-1; n.termination.clear();
  if (captured_king) { n.terminal=true; n.winner=actor; n.termination="king_capture"; }
  return n;
}

std::vector<Move> EnumerateGeometry(const Position& p, int actor) {
  std::vector<Move> moves;
  if (p.terminal) return moves;
  for (int from=0; from<64; ++from) {
    char piece=p.board[from];
    if (piece=='.' || Side(piece)!=actor) continue;
    for (int to=0; to<64; ++to) {
      char target=p.board[to];
      bool reaches_last = Lower(piece)=='p' && to/8==(actor==0?0:7);
      bool captures_king = target!='.' && Lower(target)=='k';
      std::vector<char> promotions;
      if (reaches_last && !captures_king) promotions={'q','r','b','n'};
      else promotions={0};
      for (char promo : promotions) {
        Move m;
        if (GeometricallyLegal(p,actor,from,to,promo,&m)) moves.push_back(m);
      }
    }
  }
  std::sort(moves.begin(), moves.end(), [](const Move& a,const Move& b){return a.Uci()<b.Uci();});
  return moves;
}

std::vector<Move> LegalMoves(const Position& p) {
  return p.terminal ? std::vector<Move>{} : EnumerateGeometry(p,p.turn);
}

int PieceChannel(char p) {
  const std::string pieces="PNBRQKpnbrqk";
  auto pos=pieces.find(p);
  return pos==std::string::npos ? -1 : static_cast<int>(pos);
}

class NativeState final : public State {
 public:
  NativeState(std::shared_ptr<const Game> game, Position p)
      : State(game), pos_(std::move(p)) { RefreshMoves(); }
  NativeState(const NativeState&) = default;

  Player CurrentPlayer() const override { return pos_.terminal ? kTerminalPlayerId : pos_.turn; }
  std::vector<Action> LegalActions() const override {
    std::vector<Action> out; out.reserve(moves_.size());
    for (int i=0;i<static_cast<int>(moves_.size());++i) out.push_back(i);
    return out;
  }
  std::string ActionToString(Player, Action a) const override {
    if (a<0 || a>=static_cast<Action>(moves_.size())) return "INVALID";
    return moves_[a].Uci();
  }
  std::string ToString() const override { return ToFen(pos_); }
  bool IsTerminal() const override { return pos_.terminal; }
  std::vector<double> Returns() const override {
    if (!pos_.terminal || pos_.winner<0) return {0.0,0.0};
    return pos_.winner==0 ? std::vector<double>{1.0,-1.0} : std::vector<double>{-1.0,1.0};
  }
  std::string InformationStateString(Player player) const override {
    return std::to_string(player)+"|"+ToFen(pos_)+"|terminal="+(pos_.terminal?"1":"0")+"|winner="+std::to_string(pos_.winner)+"|termination="+pos_.termination;
  }
  std::string ObservationString(Player) const override { return ToFen(pos_); }
  void InformationStateTensor(Player player, absl::Span<float> values) const override {
    SPIEL_CHECK_EQ(values.size(), kTensorSize);
    std::fill(values.begin(),values.end(),0.0f);
    for (int sq=0;sq<64;++sq) {
      int ch=PieceChannel(pos_.board[sq]);
      if (ch>=0) values[sq*12+ch]=1.0f;
    }
    values[kMetaOffset+0]=static_cast<float>(pos_.turn);
    values[kMetaOffset+1]=pos_.wk?1.0f:0.0f;
    values[kMetaOffset+2]=pos_.wq?1.0f:0.0f;
    values[kMetaOffset+3]=pos_.bk?1.0f:0.0f;
    values[kMetaOffset+4]=pos_.bq?1.0f:0.0f;
    if (pos_.ep>=0) values[kMetaOffset+5+pos_.ep]=1.0f;
    else values[kMetaOffset+69]=1.0f;
    values[kMetaOffset+70]=std::min(pos_.halfmove,200)/200.0f;
    values[kMetaOffset+71]=std::min(pos_.fullmove,500)/500.0f;
    values[kMetaOffset+72]=static_cast<float>(player);
    values[kMetaOffset+73]=pos_.terminal?1.0f:0.0f;
    values[kMetaOffset+74]=pos_.winner==0?1.0f:0.0f;
    values[kMetaOffset+75]=pos_.winner==1?1.0f:0.0f;
    values[kMetaOffset+76]=pos_.termination=="king_capture"?1.0f:0.0f;
    values[kMetaOffset+77]=pos_.termination=="no_legal_move"?1.0f:0.0f;
    values[kCandidateCountFeature]=static_cast<float>(moves_.size())/kActionCap;
    for (int i=0;i<static_cast<int>(moves_.size());++i) {
      const Move& m=moves_[i];
      int o=kCandidateFeatureOffset+i*kCandidateFeatureSize;
      values[o+0]=m.from/63.0f;
      values[o+1]=m.to/63.0f;
      values[o+2]=m.promotion=='q'?1.0f:m.promotion=='r'?0.75f:m.promotion=='b'?0.5f:m.promotion=='n'?0.25f:0.0f;
      values[o+3]=PieceChannel(m.moving)/11.0f;
      values[o+4]=m.captured=='.'?0.0f:(PieceChannel(m.captured)+1)/12.0f;
      values[o+5]=m.castle?1.0f:m.en_passant?0.5f:0.0f;
    }
  }
  void ObservationTensor(Player player, absl::Span<float> values) const override { InformationStateTensor(player,values); }
  std::unique_ptr<State> Clone() const override { return std::make_unique<NativeState>(*this); }

 protected:
  // Mirrors applyAugmentBaseMove and hasAnyLegalMove$1 (~31730-31802).
  // V19 deliberately does not reject ordinary moves that leave a king attacked.
  void DoApplyAction(Action action) override {
    SPIEL_CHECK_FALSE(pos_.terminal);
    SPIEL_CHECK_GE(action,0);
    SPIEL_CHECK_LT(action,static_cast<Action>(moves_.size()));
    const Move m=moves_[action];
    pos_=ApplyGeometry(pos_,m,pos_.turn);
    if (!pos_.terminal && EnumerateGeometry(pos_,pos_.turn).empty()) {
      pos_.terminal=true; pos_.winner=1-pos_.turn; pos_.termination="no_legal_move";
    }
    RefreshMoves();
  }

 private:
  void RefreshMoves() {
    moves_=LegalMoves(pos_);
    if (moves_.size()>kActionCap) throw std::runtime_error("ACTION_SPACE_OVERFLOW: legal actions exceed 2000");
  }
  Position pos_;
  std::vector<Move> moves_;
};

class NativeGame final : public Game {
 public:
  explicit NativeGame(const GameParameters& params)
      : Game(kGameType,params), fen_(ParameterValue<std::string>("fen")) {
    if (fen_.empty()) fen_=kDefaultFen;
    (void)ParseFen(fen_);
  }
  int NumDistinctActions() const override { return kActionCap; }
  std::unique_ptr<State> NewInitialState() const override {
    return std::make_unique<NativeState>(shared_from_this(),ParseFen(fen_));
  }
  int NumPlayers() const override { return kPlayers; }
  double MinUtility() const override { return -1.0; }
  double MaxUtility() const override { return 1.0; }
  absl::optional<double> UtilitySum() const override { return 0.0; }
  std::vector<int> InformationStateTensorShape() const override { return {kTensorSize}; }
  std::vector<int> ObservationTensorShape() const override { return {kTensorSize}; }
  int MaxGameLength() const override { return std::numeric_limits<int>::max(); }
 private:
  std::string fen_;
};

std::shared_ptr<const Game> Factory(const GameParameters& params) {
  return std::make_shared<const NativeGame>(params);
}
REGISTER_SPIEL_GAME(kGameType,Factory);

}  // namespace
}  // namespace open_spiel::augment_chess_v19_native_base
