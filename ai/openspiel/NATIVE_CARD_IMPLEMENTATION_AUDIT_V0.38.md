# Native Card Implementation Audit — v0.38

Date: 2026-11-27  
Pinned source: `src/engine-v19-source.js`  
Source SHA-256: `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`  
Pinned catalog hash: `Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY`


## v0.33 implementation update — Task36 first ACTIVE transformation batch

The following ten enabled ACTIVE cards now have a focused Native implementation closeout against the pinned V19 source: `assassin`, `knightmaster`, `paladin`, `local-conscription`, `wizard`, `octopus`, `reformation`, `windmill`, `chancellor`, and `archbishop`. The closeout includes status-bearing transformation and subsequent movement, Assassin royal-identity attacks, Octopus minor-piece taxonomy and submerge/re-emerge lifecycle, and Wizard Lightning/Shield/Meteor/Time Stop action, mana, protection, turn, and hazard behavior. The batch build and all three focused Native suites pass.

This does **not** change the catalog-wide strict parity count: full-card V19 behavioral parity certification remains `0 / 266`. The 171/171 ACTIVE handler count remains dispatch registration, not complete behavioral certification. Remaining per-card boundaries and other catalog gaps below are still applicable except where the Task36 report expressly closes a focused path. See `native_cpp/NATIVE_TASK36_ACTIVE_TRANSFORMATION_CARDS_REPORT_V0.33.md` and `native_cpp/native_active_transformations_completion_results.json`.

## v0.34 implementation update — Task37 second ACTIVE batch

The following ten enabled ACTIVE cards now have a focused Native implementation closeout against the pinned V19 source: `death-squad`, `amazon`, `basic-training`, `man`, `reaper`, `eagle`, `vip`, `bribe`, `promotion-rush`, and `breakthrough-order`. The closeout covers status-aware transformation candidate handling and identity/metadata preservation; Missionary's Basic Training forward quiet step; Man's obsolete-ability attribute cleanup; Reaper's pre-move origin for its own direct-capture adjacency event; Eagle's source-aware placement exclusions and uniform sequential candidate chance; VIP delayed conversion; Bribe temporary transformation/restoration; Promotion Rush non-capturing Queen-ray movement; and Breakthrough Order forward Pawn capture. The Pawn branch early-return fix also reconnects En Passant Bang's extension, but En Passant Bang has no standalone Task37 fixture.

Task37 adds 10 cards with a 12-group focused smoke, alongside rerun regressions for Death Squad, Amazon, Basic Training, and the Task36 transformations. This brings the recent common-engine focused ACTIVE evidence to **39 cards across Task31–34, Task36 and Task37** (not counting older historical tests or Task35, which adds no card batch). This remains focused implementation evidence, not exhaustive V19 parity. Eagle attack candidate equivalence for all V19 non-orthodox overlays, full environmental/scripted Reaper removals, complete VIP nested timing, and all En Passant Bang cases remain unproven.

This does **not** change the catalog-wide strict parity count: full-card V19 behavioral parity certification remains `0 / 266`. The 171/171 ACTIVE handler count remains dispatch registration, not complete behavioral certification. Remaining per-card boundaries and other catalog gaps below are still applicable except where the Task36/Task37 reports expressly close a focused path. See `native_cpp/NATIVE_TASK37_ACTIVE_CARDS_REPORT_V0.34.md` and `native_cpp/native_active_cards_batch37_results.json`.

## 1. 숫자로 구분한 현재 상태

| 구분 | 개수 | 해석 |
|---|---:|---|
| Catalog 전체 | 281 | enabled + disabled |
| Enabled | 272 | ACTIVE 177 + PASSIVE 95 |
| Disabled | 9 | ACTIVE 5 + PASSIVE 4 |
| Enabled ACTIVE, AI 제외 전 | 177 | six explicit AI exclusions 포함 |
| Enabled ACTIVE, AI eligible | 171 | Native active handler registry 171/171 |
| Enabled PASSIVE | 95 | Native passive whitelist 50개; Task38–40에서 30개 source-path 신규 구현, 기존 20개는 completeness review 필요 |
| AI eligible catalog pool | 266 | ACTIVE 171 + PASSIVE 95; PASSIVE source-path work 65개가 남아 있음 |
| Strict full V19 behavioral parity certified | **0 / 266** | 전체 source differential matrix, trigger ordering, cross-card lifecycle, hidden info/perfect recall를 카드별로 통과한 카드는 아직 없음 |

**핵심 해석:** “171/171 handler 등록”은 카드 action entry/dispatch 경로가 있다는 의미이지, 171개 카드의 효과가 V19와 완전히 같다는 뜻이 아니다. `replay`는 registry에 있지만 필요한 reversible action/history snapshot이 없어 fail-closed/inert 상태다. 최근 Task31–34, Task36, Task37 focused runtime suite에 포함된 ACTIVE는 39개다 (Task35는 새 카드 배치가 아닌 chance semantics 공통 작업). 나머지 152개가 전혀 테스트되지 않았다는 뜻은 아니다. 이들에는 v0.9–v0.24 시기의 각기 다른 수준의 unit/oracle/native smoke 증거가 일부 존재하지만, 최신 공통 엔진 회귀 집합에 포함되지 않았으며 전체 V19 카드 동등성 증거도 아니다. 최근 집중 스모크와 과거 테스트 이력은 구분해야 한다. PASSIVE 중 Task38–40의 신규 source-path focused suites는 각각 별도로 실행되었고, 이전 20개 hook의 완결성 review는 남아 있다. 따라서 엄격한 의미의 “완전히 구현·동등성 검증된 카드 수”는 현재 0개로 보고하는 것이 정확하다.

## 2. AI pool 제외 정책

다음 6개 ACTIVE는 명시적인 AI 제외이며, 원본 catalog와 일반 gameplay 정의는 유지된다: `cleanup`, `emergency-evacuation`, `hypocrisy`, `pawn-storm`, `portal-gun`, `premove`. `death-squad`은 AI eligible로 유지한다. `cleanup-sacrifice`는 별도 카드이며 제외 목록의 `cleanup`과 혼동하면 안 된다.

Disabled catalog 9개: `blue-jeans` (PASSIVE), `democracy` (PASSIVE), `martyrdom` (PASSIVE), `monochrome-chess` (ACTIVE), `qxe1` (ACTIVE), `royal-shield` (ACTIVE), `underground-bunker` (PASSIVE), `chess-n-pow-30` (ACTIVE), `beacon` (ACTIVE).

## 3. ACTIVE 카드 171개 — batch별 구현 범위와 미완료 이유

아래 ID 목록은 현재 enabled ACTIVE 중 AI 제외 6개를 뺀 정확한 171개다. “미완료”는 반드시 handler가 전혀 없다는 뜻은 아니다. 상당수는 action entry가 있지만 구현이 source contract의 일부에 한정되어 있거나 특수 상태·cross-card·trigger 순서에 대한 증거가 부족하다는 뜻이다.

### v0.9 baseline — 13 cards

`death-squad`, `amazon`, `assassin`, `knightmaster`, `paladin`, `local-conscription`, `wizard`, `octopus`, `reformation`, `windmill`, `chancellor`, `archbishop`, `basic-training`.

초기 piece-transform/action handler 기반이다. Task37에서는 Death Squad/Amazon의 status-bearing identity 보존과 Basic Training의 Missionary forward quiet step을 집중 구현·회귀 확인했다. 다만 모든 promotion, 이동, 복제, capture, card lifecycle 및 cross-card 조합에 대한 전수 검증은 없다. 초기 변형 카드 계열(Amazon/Assassin/Paladin/Wizard/Chancellor/Archbishop 등)의 과거 oracle fixture는 일부 전이만 확인한다. 모든 승격, 이동, 복제, capture, card lifecycle 및 cross-card 조합에 대한 전수 검증은 없다. `death-squad`은 정책상 AI eligible이다.

### v0.11 — 30 cards

`man`, `reaper`, `eagle`, `vip`, `bribe`, `promotion-rush`, `breakthrough-order`, `en-passant-bang`, `disarm`, `last-resistance`, `outpost`, `inertia`, `stake`, `homecoming`, `chain`, `nullification`, `extinction`, `greek-gift`, `bombardment`, `blockade`, `metal`, `bishop-infiltration`, `snipe`, `overtake`, `canceling`, `symmetry`, `relay`, `switcheroo`, `e4`, `charge`.

Task37에서는 Man, Reaper, Eagle, VIP, Bribe, Promotion Rush, Breakthrough Order의 일부 누락을 보완했다. Eagle 후보 생성은 V19의 설치물/점유/예약/지면 관련 placement predicate를 별도 helper로 반영하고 `black-hole`이 후보를 막지 않는 source fixture를 추가했다. 후보 chance는 직접 후보 집합에 대한 균등 `1/n`이다. 그러나 공격 판정은 Native `SquareAttacked`를 사용하므로 V19의 모든 non-orthodox `v6Attacks` overlay와 동일하다고 인증되지 않았다. Reaper의 pre-move origin은 자신의 직접 capture 경로에서 검증했으며, environmental/scripted/simultaneous death의 전체 priority는 미완료다. VIP due-ply, Bribe 복원, Promotion Rush non-capture ray, Breakthrough Order forward capture는 focused fixture가 통과했지만 전체 nested/cross-card differential은 아니다. Stake/Evasion의 표준 capture 경로 이후 특수 캡처·대형 기물 결합은 Task31에서 일부 보강했으나 전수 검증 전이다. Reaper는 scripted/environmental death 전부에서 실행 target priority와 terminal priority가 완결되지 않았다. Exile/Judgment delayed return 및 occupied-origin 재시도, Feudal Contract 선택 순서, Baby Bear 대형 공격자 반응도 남아 있다.

### v0.12 — 30 cards

`alekhine-machine-gun`, `armistice`, `baby-bear`, `black-hole`, `collapse`, `conscription`, `constitutional-monarchy`, `cool-guy`, `prophecy`, `desperado`, `dragon`, `eastern-policy`, `exile`, `feudal-contract`, `frenzy`, `grasshopper`, `highway`, `jester`, `judgment`, `lobster`, `log`, `ordination`, `pegasus`, `standard-bearer`, `taunt`, `castling`, `ice-sheet`, `reverse-pawns`, `saturation`, `severance`.

Baby Bear retaliation은 일반 single-square attacker에 제한된 경로가 있고 대형/특수 공격 조합이 완전하지 않다. Alekhine protection의 cross-effect·동시 조건, Feudal Contract Pawn-family의 모든 변형 및 source ordering은 검증되지 않았다. Exile/Judgment 지연 복귀·점유 원점 재시도, Dragon/Grasshopper/Lobster/Log/Desperado 등 비정형 이동과 일반 카드·설치물 상호작용은 source path가 있어도 전수 differential이 없다.

### v0.15 — 10 cards

`acceleration`, `barricade`, `black-box`, `camouflage-color`, `chess-344200`, `chess-960`, `chimera`, `cleanup-sacrifice`, `conveyor`, `crown`.

Black Box 후보는 등록된 Native active handler의 canonical action에 한정된다. `chess-344200`은 대형 기물을 지원하지 않는다. Chess960은 표준 8x8 multiplicity와 e-file King/a,h-file Rook을 가정하는 castling 전제가 남는다. Chimera는 Native 16종 transformation set으로, V19 전체 type pool은 아니다. Camouflage는 viewer projection을 제공하지만 hidden-state noninterference/attack overlay가 완전 검증되지 않았다. Conveyor는 orthodox 8x8 perimeter, Crown은 inheritance/countdown 중심으로 legacy/regency cleanup이 미완료다.

### v0.16 — 10 cards

`ascension`, `black-magic`, `brainwash`, `campfire`, `capture-the-flag`, `clockwork`, `counterattack`, `diagonal-chess`, `dice`, `disassembly`.

Black Magic은 Native가 인식하는 installation/type/status만 처리한다. v0.32에서 allied Monster 이동 후보 chance는 균등 후보로 보정했지만 candidate support와 모든 installation interaction은 별도 검증이 필요하다. Brainwash는 전체 `pieceCombatValue`/conversion side-effect와 일부 type을 포괄하지 못한다. Campfire는 대형 body가 제외된다. Capture-the-Flag는 일반 lifecycle 외 대형/Portal/promotion/simultaneous resolution이 미확정이다. Clockwork 특수 이동·타이밍, Counterattack 모든 capture window/protection, Diagonal Chess castling/EP/promotion/variant, Dice의 확장 taxonomy/lock 우선순위, Disassembly의 special/large/install interaction이 미완료다.

### v0.17 — 10 cards

`evasion`, `fanatical-ritual`, `football`, `freeze`, `gale`, `hallucination`, `high-ground`, `horse-riding`, `icbm`, `idol`.

Evasion은 Task31에서 ordinary, En passant, Checker Jump, Portal entry/exit, multi-target, large-footprint 일부 경로를 공통 capture event로 연결하고 현재 7-candidate fixture를 통과했다. 그래도 모든 V19 capture contract의 differential은 없다. Fanatical Ritual은 Native가 인식하는 후보 집합만, Football은 hidden/concealed occupancy와 reservations 미흡, Freeze의 자동/중첩 타이밍과 threshold interaction 미검증, Gale/Reaper 등 death-hook 전수 연결 미완료다. Hallucination projection은 history/noninterference 완전성 미입증, High Ground는 각 특수 attack combination이 모두 비교된 것은 아니다. Horse Riding은 King taxonomy 한정, ICBM overlay/removal/explosion incomplete, Idol은 ordinary completed move 외 forced/nested trigger가 미확정이다.

### v0.18 — 10 cards

`insight`, `joker`, `macho-chess`, `missionary`, `mistake`, `mistake-card`, `monster`, `necromancy`, `othello`, `palace`.

Insight는 명시적으로 제거 가능한 Native status만 처리한다. Joker는 등록된 unused ACTIVE 카드만 회수하며 Joker/Blood Card/RULE 계열을 완전 지원하지 않는다. Macho Chess 특수 geometry, Missionary의 own orthodox Bishop 이외 변형, spawn/capture behavior가 제한된다. Mistake/Mistake Card는 Task31 공통 capture event에서 ordinary/EP/Jump/Portal/large contact 일부가 확장됐지만 Democracy survival 등 source priority 미확정. Monster의 center-first placement, neutral movement, Reaper-soul/pending spawn이 완전하지 않다. v0.32에서 neutral Monster installation 이동 후보는 uniform chance로 수정했지만 해당 경로의 dedicated runtime fixture는 아직 없다. Necromancy는 지원 variant family와 cap 64 제한, Berolina 및 Colossus link 누락. Othello는 한 칸 bracket capture, Palace는 first King-role identity/clipped 3x3 제한이다.

### v0.19 — 10 cards

`panic`, `periodic-collapse`, `poisoned-pawn`, `portal`, `quantum-mechanics`, `random-roulette`, `recycling`, `reposition`, `revelation`, `royal-command`.

Panic은 Native ordinary geometry 대상이며 royal/large 및 모든 special/Portal 이동은 지원하지 않는다. v0.32에서는 64 raw `% n`을 제거하고 현재 유효 destination set을 직접 chance support로 사용한다. Periodic Collapse는 generic removal path이나 모든 V19 death accounting/terminal side effect 미확정. Poisoned Pawn의 stun은 지원 capture route에 한정된다. Portal은 orthodox rook/bishop/queen ray와 c3/f6 구성에 제한된다. Quantum은 Task34에서 identity/alternate branch를 도입했지만 V19 특수 후보 생성은 미완료. Random Roulette는 지원 Native variant 집합, Recycling은 direct capture history 및 Q/R/B/N 승격 subset, Reposition/Royal Command는 ordinary single-cell 중심, Revelation은 Native material taxonomy를 사용한다.

### v0.20 — 10 cards

`rule-bombs`, `rule-ticket`, `sacrifice`, `scarecrow`, `schrodinger-pawns`, `socialism`, `spy`, `stealth`, `submerge`, `substitution`.

Rule Ticket은 고정 4개 offer subset으로 full dynamic V19 filtering이 없다. Rule Bombs는 ordinary move landing 중심으로 special/automatic/large swept path가 미완료다. Sacrifice는 Native material values가 `pieceCombatValue` 전체와 같다고 보장되지 않는다. Scarecrow는 board installation 표현이지 V19 full piece identity가 아니다. Schrodinger Pawn은 Task34에서 original identity + alternate branch를 지원하지만 모든 uncertain branch/interaction은 아니다. Socialism은 ordinary single cell 중심, Spy는 standard Pawn promotion, Stealth/Submerge는 viewer-scoped projection의 noninterference/attack-map 보장 부족, Substitution은 same effective type ordinary nonroyal에 한정된다.

### v0.21 — 10 cards

`suicide-bomber`, `traitor`, `transcendence`, `trojan-horse`, `trolley`, `twins`, `ultimatum`, `vanish`, `vortex`, `winter-kingdom`.

Traitor는 Native material table을 사용하며 royal fallback이 없다. Trolley는 우선 pair/최대 3개 ordinary bundle로 근사해 V19 score-gap/bundle search가 아니다. Trojan Horse/Suicide Bomber/Transcendence는 Task31에서 여러 capture routes를 공유하게 됐지만 scripted/automatic/large swept death side effect는 모두 검증되지 않았다. Twins는 ordinary geometry, Ultimatum은 Native classifier, Vanish는 identity candidates but installation exceptions, Vortex는 ordinary enemy non-Pawn, Winter Kingdom은 Native ordinary candidates 중심이다.

### v0.22 — 10 cards

`witch-trial`, `zugzwang`, `loyalist`, `parry`, `fleeting-dream`, `empty-lunchbox`, `platform`, `siege-ram`, `suspicious-potion`, `magic-girl`.

Parry는 Task32에서 10개 equiprobable outcomes (4 success/6 failure)와 representative En passant 경로를 연결했다. Counterattack/Reaper 등과의 모든 response nesting은 미검증이다. Platform은 empty-cell 후보 및 ordering, Suspicious Potion은 5개 결과의 duration/stacking, Witch Trial/Empty Lunchbox/Loyalist는 ordinary hook에 제한된다. Zugzwang은 King에게 valid action이 없을 때 fallback이 없다. Fleeting Dream은 base_type Pawn 조건, Siege Ram/Magic Girl은 geometry/effect alias와 cross-card behavior가 미완료다.

### v0.23 — 10 cards

`replay`, `slime`, `trickster`, `recurrence`, `reversal`, `miracle`, `parrot`, `solidarity`, `grappler`, `revolving-door`.

Replay는 reversible full move/action snapshot 부재로 inert/fail-closed다. Slime은 3-square orthogonal jump이나 collision/terrain differential이 없다. Trickster는 Task32에서 59-type pool + reroll, 다만 source pool/stateful effects/cross-card가 완전하지 않다. Recurrence는 Task33/35에서 current profile target player choice + identity restore + uniform home return, 그러나 Colossus-core/alternate profile/environmental chain remains. Reversal은 one-turn Rook/Bishop swap, Miracle은 supported geometric targets/timing, Parrot은 dynamic movement memory, Solidarity는 Knight/Bishop pair, Grappler는 pull, Revolving Door는 on-board 8-neighbor에 제한된다.

### v0.24 — 8 cards

`don-quixote`, `taboo`, `medium`, `roller`, `file-conveyor`, `ice-king`, `seal`, `transmission-tower`.

Don Quixote는 Task32에서 no-Windmill random legal destination 및 Windmill route를 연결했으나 모든 state-dependent 조건을 비교하지 않았다. Taboo는 Native Monster installation approximation, Medium은 movement type string만 보존, Roller는 ordinary orthogonal Rook movement, File Conveyor는 single-cell chain(large identity 제외), Ice King은 정확히 2 King-role IDs, Seal은 ordinary allied move의 bound/release timing, Transmission Tower는 large/Pawn-family 및 special terrain/multiple tower 경로가 제외된다.

## 4. 최근 공통 엔진 작업으로 집중 재검증한 ACTIVE 19개

| Task | 카드 | 통과한 focused 범위 | 남은 한계 |
|---|---|---|---|
| Task31 | `mistake`, `poisoned-pawn`, `suicide-bomber`, `transcendence`, `trojan-horse`, `high-ground`, `evasion`, `counterattack`, `gale`, `periodic-collapse` | ordinary capture pipeline, En passant, Checker Jump, Portal entry/exit, multi-target contact, large footprint/identity removal, explosion/automatic removal의 공유 event 경로; Evasion 7 destination fixture | V19의 모든 scripted/environmental removal, Reaper/Democracy/terminal priority 및 reaction ordering 전수 검증 아님 |
| Task32 | `trickster`, `parrot`, `don-quixote`, `grappler`, `parry` | Trickster 59 outcome, Parrot movement memory update, Don Quixote no-Windmill choice와 대표 Windmill route, Grappler pull, Parry 10 equiprobable outcomes(4 success/6 failure) | ability pool 모든 profile, all nested/rampage contexts, multi-target/cross-card responses 전수 비교 아님 |
| Task33 | `recurrence`, `recycling` | Recurrence identity/metadata/variant/large-footprint restoration 및 first valid row placement; Recycling direct capture history와 대표 variant promotion | 모든 capture source/automatic removal, full variant taxonomy, Colossus-core/environmental removal 등 미완료 |
| Task34 | `quantum-mechanics`, `schrodinger-pawns` | one alternate branch per identity, identity-preserving move/collapse, opponent projection, sequential no-replacement Pawn selection; Omega 3x3 *piece representation* | Quantum V19 candidate helpers/attack geometry/Portal/Siege Ram/synthetic capabilities/large footprints incomplete; Omega card passive hook 자체 미구현 |
| Task36 | `assassin`, `knightmaster`, `paladin`, `local-conscription`, `wizard`, `octopus`, `reformation`, `windmill`, `chancellor`, `archbishop` | status-bearing transformations and follow-up moves; Assassin royal identity; Octopus full minor taxonomy and submerge lifecycle; Wizard spells/mana/Shield/Time Stop/delayed hazard/large-cell damage/Omega immunity | Meteor standalone end-to-end impact fixture and exhaustive transformation/cross-card differential remain open |
| Task37 | `death-squad`, `amazon`, `basic-training`, `man`, `reaper`, `eagle`, `vip`, `bribe`, `promotion-rush`, `breakthrough-order` | status/identity-preserving transformations; Missionary Basic Training quiet step; Reaper pre-move origin in own direct capture; Eagle placement/chance; VIP delay; Bribe restore; Promotion Rush no-capture Queen ray; Breakthrough Order forward capture | Eagle V19 non-orthodox attack-overlay equality, environmental Reaper removals, complete VIP nested timing, standalone En Passant Bang fixture and cross-card differential remain open |

Task35는 새 ACTIVE ID를 추가하지 않고 위 기능과 여러 기존 chance path의 chance support/probability semantics를 공통 수정한다.

## 5. PASSIVE coverage — 50 implemented hooks, 65 cards still open

The pinned catalog contains **95 enabled PASSIVE cards**. The Native implemented-passive whitelist now has 50 IDs: 20 older PASSIVE hooks plus the 10 Task38 cards, 10 Task39 cards, and 10 Task40 cards. The older 20 hooks still require full source-path completeness review; a whitelist entry alone is not proof that every V19 branch has been ported.

### Focused Native implementation batches completed

**Task38 / Batch 01:** `antichess`, `apprentice-knights`, `assembly`, `backward-knight`, `barrier`, `berserker`, `big-bishop`, `big-rook`, `bina-mate`, `brutus`. Native owns the direct ON_ACQUIRE transformations and target selection from pre-acquisition board + APPLIED inventory, including Squire creation, Rook chance selection and Big-piece creation.

**Task39 / Batch 02:** `calling-card`, `chameleon-mutation`, `checker`, `citadel`, `clone`, `conversion`, `corner-kick`, `coronation`, `d4`, `dutch`. Native owns initial random target selection, Checker summons, Citadel/Conversion/Dutch transforms, color effects, and Clone virtual grants. Clone routes eligible copied APPLIED opponent passives through the same Native acquisition queue; it records paired successful grants, attempted cards and skipped cards in the Clone ledger.

Both batches use only pre-acquisition board state and APPLIED inventory for Native-owned acquisition. Draft selection remains outside the AI action space. Re-import-safe per-card resolution markers prevent replaying one-shot acquisition effects. The chance policy uses uniform 1/n probability; identical V19 PRNG seed/word-stream reproduction is not required.

### Remaining PASSIVE work

**65 of 95 enabled PASSIVE cards remain open**:
- 20 previously hooked PASSIVE cards still need full source-path completeness review.
- 45 previously hookless PASSIVE cards remain to implement in subsequent batches.

The next 10 from the pinned catalog sequence after Task40 are `hedgehog`, `herald`, `holdout`, `hook`, `horde`, `imperial-studies`, `infiltration`, `initiative`, `injury`, and `iqp`.

Task39 new focused suite: 16/16 PASS. Task38 direct-acquisition suite: 12/12 PASS. Task38 behavior suite: 13/13 groups PASS. Task38 compatibility suite: 7/7 groups PASS. No V19-vs-Native differential was run, and no full-card behavioral parity certification is claimed.

## 6. Chance/RNG 정책 변경 (v0.32)

사용자 정책에 따라 **V19에서 RNG로 후보 하나를 선택하는 사건은 유효 후보 수가 n이면 각 후보의 OpenSpiel chance probability를 정확히 1/n으로 둔다.** V19 JavaScript의 fixed-width raw integer가 `floor(raw*n/2^32)` 또는 `raw % n`로 변환될 때 생기는 1-raw-value 차이 및 modulo bias를 Native에 복제하지 않는다. 같은 V19 seed/PRNG word stream을 재현하지 않는다는 정책은 그대로다.

일반 candidate chance node는 `PendingChance::outcome_probabilities`를 비워 두며, `ChanceOutcomes()`가 `1.0 / outcomes.size()`를 적용한다. 후보 집합 자체를 직접 chance outcomes로 전달한다.

| 경로 | v0.32 처리 | 검증 범위 |
|---|---|---|
| Mutation twin summon | adjacent eligible cell candidates 직접 노출, 균등 1/n; 3 candidate fixture는 각각 1/3 | runtime PASS |
| Eagle spawn | nearest-safe candidate squares 직접 노출; 기존 64 raw `% n` domain 제거 | source/static + C++ build PASS; dedicated runtime fixture 없음 |
| Black Magic allied Monster move | actual legal adjacent destination squares 직접 노출; 8-way raw `% n` 제거 | source/static + C++ build PASS; dedicated runtime fixture 없음 |
| Neutral Monster installation move | actual legal adjacent squares 직접 노출; 8-way raw `% n` 제거; immobile due monsters iterative skip | source/static + C++ build PASS; dedicated runtime fixture 없음 |
| Panic | valid destination squares 직접 노출; 64 raw `% n` domain 제거 | source/static + C++ build PASS; dedicated runtime fixture 없음 |
| Recurrence return, Evasion, Quantum position, Trickster, Don Quixote, Schrodinger 등 | 현재 Native candidate support에 대해 uniform 1/n | 관련 focused smoke 범위에서 PASS; 각 full V19 support는 아직 partial |

다음은 candidate index 편향이 아닌 **규칙상 의도된 비균등 사건**이므로 그대로 남긴다: Quantum observation의 first forced illusion 이후 70/30 branch, Parry의 10개 equiprobable atomic outcomes 중 4개 success/6개 failure (=40/60).

Uniformity는 후보 확률을 바로잡는 정책이지, 잘못된 candidate support를 자동으로 고쳐주지 않는다. 예를 들어 Panic의 candidate generator가 royal/large/special moves를 지원하지 않으면 균등화해도 그 누락은 남는다. C++ source에서 남은 `Task34QuantumSwapBit`의 `% branches.size()`는 viewer projection을 위한 `visibilitySalt`/piece-id 기반 **결정론적 branch 선택**이며 chance node나 무작위 후보 선택이 아니다. 좌표의 `/8`, `%8` 및 outcome의 보드 좌표 직렬화도 RNG modulo와 무관하다.

## 7. 아직 제대로 구현되지 않은 공통 기능과 이유

1. **Quantum exact support:** V19 `v11QuantumCandidateDestinations`, `v11QuantumBranchFits`, `v11QuantumCandidateImmediatelyAttacked`를 완전히 Native로 옮기지 않았다. Portal, Siege Ram, synthetic capabilities, special move generators, large footprint, pending spawn, attack overlays의 지원·거부 조건이 일치하지 않아 candidate set parity를 주장할 수 없다.
2. **Global chance callsite inventory:** 구현된 PendingChance 목록은 많지만 V19 source의 모든 conditional RNG request callsite를 체계적으로 분류·대조한 결과가 없다. 일부 event는 candidate set 자체가 Native geometry/type approximation이다.
3. **Cross-card/environmental removals:** Reaper, Democracy, Wizard mana, Magic Girl, Vigilance, Recycling capture history, periodic/automatic removal 등의 order와 terminal precedence를 모든 scripted/environmental route에서 보장하지 못한다.
4. **Information State / Perfect Recall:** Camouflage/Hallucination/Stealth/Submerge/Quantum의 viewer projection이 존재해도 모든 hidden state noninterference, legal-action leakage, history/perfect-recall semantics가 검증된 것은 아니다.
5. **Card pool consistency:** AI pool에는 PASSIVE 95개 전체가 남아 있으나 75개는 passive Native hook이 없다. 현재 상태 그대로 Deep CFR를 학습시키면 그 카드가 획득되어도 효과가 발생하지 않거나 fail-closed될 수 있다. 학습 전에 passives를 구현하거나 AI pool을 별도 제한해야 한다. 현재 사용자 exclusions 6개는 바꾸지 않았다.
6. **Replay action reconstruction:** `replay`는 reversible full action/history snapshot이 없어 등록만 되어 있고 행동을 fail-closed한다.
7. **Variants / large pieces:** 일부 카드의 castling/e.p./promotion, non-orthodox attacks, large identity/footprint, Portal, installation/terrain, multiple Kings/King-role taxonomy는 canonical 8x8 ordinary path보다 좁다.
8. **Training and release:** 지금까지 검증한 것은 Clang C++20 `-O0` development shared-library build와 focused Smoke다. Optimized Release build, full JS regression, complete V19 differential, performance acceptance, actual Deep CFR end-to-end training은 아직 아니다.

## 8. 최신 실제 runtime evidence

| Evidence | Result |
|---|---|
| Clang C++20 `-O0` Native shared library | PASS (2 pre-existing Task27 dangling-else warnings) |
| Uniform chance static audit | PASS |
| Task31 Evasion | PASS |
| Task32 Dynamic Movement | PASS |
| Task33 Resurrection/Promotion | PASS |
| Task34 Multi-position | 8/8 PASS |
| Task35 Chance semantics | PASS |
| Source hash | unchanged / PASS |
| Full V19 differential / all-card certification | NOT RUN / NOT CLAIMED |

## 9. 다음 순서

Task40 implements the next ten enabled PASSIVE cards: `elephant-escape`, `encouragement`, `exhaustion`, `false-start`, `fianchetto`, `file-surge`, `frontline-response`, `ghost`, `grudge`, and `guard`. The earlier 20 hooked PASSIVE cards must also receive a full source-path completeness pass. ACTIVE work remains paused until all 95 enabled PASSIVE cards are completely implemented.

## v0.37 Task39 — Native PASSIVE Batch 02

Task39 implements the next ten enabled PASSIVE cards from the pinned V19 catalog. The critical architecture change is that Native owns direct ON_ACQUIRE effects from a pre-acquisition board and APPLIED inventory; post-acquisition V19 snapshots are not used to supply transformed pieces or resolved random outcomes. Clone copies eligible already-APPLIED opponent PASSIVE cards into a Native virtual acquisition path rather than adding fake inventory entries or draft actions.

The batch includes Calling Card's deferred non-turn-owner chance follow-up; Chameleon Mutation's up-to-three no-replacement random allied marks and capture-time mutation; Checker summon/placement and fresh no-capture lock; Citadel, Conversion and Dutch transforms; Corner Kick geometry; Coronation promotion protection and expiry; D4 landing restrictions across ordinary/large/Portal/Castling/supported exchange destinations; and Clone's successful/attempted/skipped ledger semantics. A persistent Native acquisition-resolution marker prevents one-shot effects from replaying after state re-import. The conversion-with-no-eligible-Knight case is a resolved no-op.

Build and smoke: Clang C++20 `-O0` PASS, zero errors, two pre-existing Task27 `dangling-else` warnings. Task39 focused suite 16/16 PASS; Task38 acquisition regression 12/12; Task38 behavior 13/13 groups; Task38 compatibility 7/7; Task36 11/11; Task37 12/12; grouped-piece and Knight-transform regressions PASS. See `native_cpp/NATIVE_TASK39_PASSIVE_BATCH02_REPORT_V0.37.md` and `native_cpp/TASK39_NATIVE_PASSIVE_BATCH02_BUILD_AND_SMOKE_V0.37.txt`.

No full V19-vs-Native differential or RNG stream parity run was performed. Thirty of the 55 formerly hookless PASSIVE cards now have focused implementation batches; 65 of 95 remain open (20 old hooks to completeness-review + 45 no-hook cards to implement).

## v0.38 Task40 — PASSIVE Batch 03

Task40 adds Native-owned acquisition and persistent gameplay for `elephant-escape, encouragement, exhaustion, false-start, fianchetto, file-surge, frontline-response, ghost, grudge, guard`. Native uses only the pre-acquisition board and APPLIED inventory; the AI draft action space is unchanged. Random Grudge target selection uses a uniform OpenSpiel chance transition. Elephant Escape summons are constructed natively; False Start preserves atomic large-footprint displacement; Encouragement, Exhaustion, Fianchetto, File Surge, Frontline Response, Ghost and Grudge are connected to shared movement/capture/turn/chance resolution paths; Guard performs its King-role-file transformations. Re-import-safe acquisition markers are used.

Task40 focused suite: 19/19 PASS. Task38–40 combined acquisition suites: 47/47 PASS. Task38 compatibility, Knight-transform, grouped-piece, Task36, and Task37 regressions PASS. Clang C++20 `-O0` build PASS with zero errors and two pre-existing Task27 dangling-else warnings. See `native_cpp/NATIVE_TASK40_PASSIVE_BATCH03_REPORT_V0.38.md` and `native_cpp/TASK40_NATIVE_PASSIVE_BATCH03_BUILD_AND_SMOKE_V0.38.txt`.

After Task40, 30 of 55 formerly hookless enabled PASSIVE cards have new focused implementation batches; 45 formerly hookless cards remain. The 20 earlier hooks still require full source-path completeness review. Thus 65 of 95 enabled PASSIVE cards remain open. Full V19 differential validation and exact PRNG word-stream replay remain out of scope. ACTIVE work remains paused.
