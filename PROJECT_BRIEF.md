# COC Bot Project Brief
*Paste this at the start of any new chat along with cc.py, troops.json, threshold.json, coordination.ini to resume work.*

---

## What This Is
A Python bot for Clash of Clans running on LDPlayer emulator (1600x900, 240dpi) via ADB. It automatically finds and attacks bases, deploys troops/heroes/spells, handles post-battle flow, and loops continuously.

---

## Tech Stack
- Python 3.14, Windows
- ADB (127.0.0.1:5555) for device control
- EasyOCR for reading gold/elixir numbers
- OpenCV template matching for UI detection
- pywin32 for LDPlayer window focus

---

## File Structure
```
project folder/
├── cc.py                  # Main bot script
├── troops.json            # Attack mode, troop counts, hero ability delays, spell counts/delays
├── threshold.json         # Loot thresholds, match mode, surrender config
├── coordination.ini       # All pixel coordinates (troop slots, deploy points, spell points)
├── coord_picker.py        # Tool to capture coordinates by clicking on screenshots
├── test.py                # Misc testing script
└── templates/             # All PNG template images for button/icon detection
```

---

## Bot Flow (Stage by Stage)

### Stage 1 — Startup
- Load OCR model (EasyOCR)
- Connect ADB (retry every 3s if fail)
- Focus LDPlayer window (win32gui)

### Stage 2 — Village Confirmation
- Take screenshot, template match `attack_button.png` (v1-v5 variants supported)
- If not found: retry every 3s until confirmed

### Stage 3 — Scan Village Resources
- OCR reads Gold and Elixir from home base (top-right resource bars)
- Coordinates: `GOLD_BOX`, `ELIXIR_BOX` in cc.py
- Prints a boxed display in terminal

### Stage 4 — Find Loot (find_loot)
- Tap `attack_button.png` → tap `find_a_match.png` → tap `attack_final.png`
- If `find_a_match.png` not found: return to village confirmation and retry
- Tap delays: 0.3-0.6s (TWEAK PENDING)

### Stage 5 — Scan Enemy Loot
- Wait 2-3s after find_loot
- OCR reads Available Loot (gold/elixir/dark elixir) from top-left of attack screen
- Coordinates: `LOOT_GOLD_BOX`, `LOOT_ELIXIR_BOX`, `LOOT_DARK_ELIXIR_BOX`
- Dark elixir=0 is acceptable (lower TH bases may not have it)
- Retries every 3s if gold or elixir reads 0 (up to 10 retries)

### Stage 6 — Decide Attack or Skip
- Reads `threshold.json`: `loot_requirements` (min_gold, min_elixir, min_dark_elixir)
- `match_mode`: "any" (attack if ANY threshold met) or "all" (ALL must be met)
- `active_thresholds`: gold/elixir/dark_elixir can be toggled true/false
- If loot not met: tap `next.png` to skip, rescan, repeat until a base qualifies

### Stage 7 — Attack Stage
**Camera:**
- Randomly pick direction (up/down) and side (left/right) → zone = top_left/top_right/bottom_left/bottom_right
- `center_screen(direction)`: diagonal swipe (45° for up, 225° for down), fixed 300ms duration

**Troop Deployment (`deploy_troops`):**
- Reads `troops.json` → `troops` section: troop_1 to troop_10, each with `count` and `enabled`
- Loops troop_1→10, skips if count=0 or enabled=false
- Reads troop icon coords from `coordination.ini` → `[troop_select]`
- Deploy points from `[deploy_points]` → zone key (15 points per zone, cycles through them)
- Attack modes: `tap` (burst tap), `hold` (hold at point), `drag` (swipe start→end)
- Set in `troops.json` → `attack_mode`

**Extras Deployment (`deploy_extras`):**
- Single screenshot scan for all heroes, siege machine, and spells
- **Heroes**: 6 heroes (king, queen, warden, champion, minion_prince, dragon_duke)
  - Template matched from `templates/king.png` etc.
  - If found: tap icon, deploy at mid-range zone point (index 6-8 of the 15 deploy points)
  - Randomly shuffled deploy order
  - Schedules ability tap at `ability_delay` seconds after deploy
- **Siege Machine**: templates `siege_machine_v1.png` to `_v5.png` (any match counts)
  - If found: tap icon, deploy at same mid-range zone point as heroes
- **Spells**: clone, rage, freeze, totem, jump
  - Configured in `troops.json` → `spells`: each has `count` (0=skip) and `deploy_delay`
  - Template matched from `templates/clone.png` etc.
  - Deploy coords from `coordination.ini` → `[spell_points_{zone}]` (supports multiple points per spell, cycles through them)
  - Scheduled at `deploy_delay` seconds after attack start

**Combined Schedule (`run_extras_schedule`):**
- Hero abilities + spell deployments merged into one timeline
- Sorted by fire time, executed with sleep() between actions
- Surrender fires at exact `surrender_time` regardless — interrupts schedule if needed

### Stage 8 — Surrender (optional)
- Controlled by `threshold.json` → `surrender`: `enabled` (true/false), `surrender_time` (seconds)
- If enabled: wait until surrender_time elapsed since attack start, tap `surrender.png`/`surrender_v1.png`, then `okay.png`/`okay_v1.png`
- If disabled: skip straight to end battle screen polling

### Stage 9 — End Battle Screen
- Polls every 5s (max 40 retries = ~200s) for `return_home.png` OR `claim_reward_button.png`
- If `return_home.png`: tap → straight to post cleanup
- If `claim_reward_button.png`: tap → claim reward flow

### Stage 10 — Claim Reward Flow (if triggered)
- Wait 5s → scan for `chest.png`
- If found: tap → wait 5s → tap `skip.png` → wait 5s → tap `continue.png`
- If not found: skip straight to post cleanup

### Stage 11 — Post Cleanup (TODO)
- Check for `okay.png`/`okay_v1.png` popup, tap if found
- Full post cleanup logic TBD (complex, deferred)

### Loop
- After post cleanup, loops back to Stage 2 (village confirmation) automatically
- Cycle counter printed in terminal for tracking

---

## coordination.ini Structure
```ini
[troop_select]          # 10 troop slot icon coords (already filled)
[deploy_points]         # top_left/top_right/bottom_left/bottom_right (15 pts each, filled)
[drag_points]           # top_left/top_right/bottom_left/bottom_right (TODO)
[spell_points_top_left] # clone/rage/freeze/totem/jump coords (rage filled, others 0,0)
[spell_points_top_right]
[spell_points_bottom_left]
[spell_points_bottom_right]
```

---

## troops.json Structure
```json
{
  "attack_mode": "tap",
  "troops": { "troop_1": {"count": 50, "enabled": true}, ... troop_10 },
  "heroes": {
    "king": {"ability_delay": 20}, "queen": {"ability_delay": 15},
    "warden": {"ability_delay": 25}, "champion": {"ability_delay": 20},
    "minion_prince": {"ability_delay": 15}, "dragon_duke": {"ability_delay": 20}
  },
  "spells": {
    "clone": {"count": 0, "deploy_delay": 30},
    "rage": {"count": 0, "deploy_delay": 15},
    "freeze": {"count": 0, "deploy_delay": 45},
    "totem": {"count": 0, "deploy_delay": 60},
    "jump": {"count": 0, "deploy_delay": 5}
  }
}
```

---

## threshold.json Structure
```json
{
  "loot_requirements": {"min_gold": 200000, "min_elixir": 200000, "min_dark_elixir": 1000},
  "match_mode": "any",
  "active_thresholds": {"gold": true, "elixir": true, "dark_elixir": true},
  "surrender": {"enabled": false, "surrender_time": 60}
}
```

---

## Templates Needed (templates/ folder)
| File | Used for |
|------|----------|
| attack_button.png + v1-v5 | Village attack button (icon changes) |
| find_a_match.png | Find match button |
| attack_final.png | Final attack confirm button |
| next.png | Skip base button |
| king/queen/warden/champion/minion_prince/dragon_duke.png | Hero icons |
| siege_machine_v1-v5.png | Siege machine (any variant) |
| clone/rage/freeze/totem/jump.png | Spell icons |
| surrender.png + surrender_v1.png | Surrender/End Battle button |
| okay.png + okay_v1.png | Okay confirmation popup |
| return_home.png | Return Home button |
| claim_reward_button.png | Claim Reward button |
| chest.png | Reward chest |
| skip.png | Skip reward animation |
| continue.png | Continue after reward |

---

## Pending Tweaks (not yet coded)
1. **Button jitter**: ±90px X, ±17px Y (currently all taps use ±15px both axes)
2. **Icon jitter** (heroes/siege/spells): ±13px X, ±27px Y
3. **Deploy point jitter**: ±40px X, ±40px Y
4. **Find loot tap delay**: reduce to 0.3-0.6s (currently 1.5s)
5. **Screenshot caching**: reuse screenshot if taken within 0.5s (currently always takes fresh)

---

## Known Issues / TODO
- Deploy coords sometimes land in red zone (needs refinement or more testing)
- Post cleanup stage not fully implemented
- drag mode deploy coords not filled in coordination.ini
- Spell coords mostly 0,0 (only rage filled for some zones)
- Session timer / anti-detection pause not implemented yet
