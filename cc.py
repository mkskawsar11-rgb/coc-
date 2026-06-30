
import warnings
warnings.filterwarnings("ignore")

import subprocess
import time
import random
import math
import json
import configparser
import cv2
import numpy as np
import easyocr
import re
import os
import win32gui
import win32con
import keyboard
import uiautomator2 as u2

# Press Backspace anywhere to instantly stop the bot
keyboard.add_hotkey('backspace', lambda: os._exit(0))
print("[BOT] Press Backspace at any time to stop.")

# ===================== CONFIG =====================
ADB_PATH = "adb"
LDPLAYER_ADB = "127.0.0.1:5555"

GOLD_BOX = (1360, 30, 1545, 72)
ELIXIR_BOX = (1360, 122, 1555, 164)

# Enemy base "Available Loot" boxes (top-left area when viewing attack screen)
LOOT_GOLD_BOX = (60, 122, 270, 175)
LOOT_ELIXIR_BOX = (60, 167, 270, 220)
LOOT_DARK_ELIXIR_BOX = (60, 212, 270, 265)

# Minimum loot thresholds to proceed with attack
CONFIG_FILE = "threshold.json"

def load_config():
    with open(CONFIG_FILE, "r") as f:
        return json.load(f)

config = load_config()
MIN_GOLD_LOOT = config["loot_requirements"]["min_gold"]
MIN_ELIXIR_LOOT = config["loot_requirements"]["min_elixir"]
MIN_DARK_ELIXIR_LOOT = config["loot_requirements"]["min_dark_elixir"]

MATCH_MODE = config.get("match_mode", "any")  # "any" = OR, "all" = AND
ACTIVE_THRESHOLDS = config.get("active_thresholds", {
    "gold": True, "elixir": True, "dark_elixir": True
})

SURRENDER_CONFIG = config.get("surrender", {"enabled": False, "surrender_time": 60})
SURRENDER_ENABLED = SURRENDER_CONFIG.get("enabled", False)
SURRENDER_TIME = SURRENDER_CONFIG.get("surrender_time", 60)

# ---- Troops config ----
TROOPS_FILE = "troops.json"

def load_troops_config():
    with open(TROOPS_FILE, "r") as f:
        return json.load(f)

troops_config = load_troops_config()
ATTACK_MODE = troops_config.get("attack_mode", "tap")  # "tap" | "hold" | "drag"
TROOPS = troops_config.get("troops", {})
HEROES = troops_config.get("heroes", {})
SPELLS = troops_config.get("spells", {})

# ---- Coordination config (coordinates) ----
COORDINATION_FILE = "coordination.ini"

def load_coordination():
    parser = configparser.ConfigParser()
    parser.read(COORDINATION_FILE)
    return parser

coordination = load_coordination()


def parse_point(value):
    """Parses 'x,y' string into (x, y) ints."""
    x, y = value.split(",")
    return int(x.strip()), int(y.strip())


def parse_point_list(value):
    """Parses 'x1,y1;x2,y2;...' string into a list of (x, y) tuples."""
    points = []
    for pair in value.split(";"):
        pair = pair.strip()
        if pair:
            points.append(parse_point(pair))
    return points

LOOT_READ_RETRY_DELAY = 3  # seconds between retries if loot can't be read

TEMPLATE_DIR = "templates"
MATCH_THRESHOLD = 0.75

ATTACK_BUTTON_TEMPLATES = [
    f"{TEMPLATE_DIR}/attack_button.png",
    f"{TEMPLATE_DIR}/attack_button_v1.png",
    f"{TEMPLATE_DIR}/attack_button_v2.png",
    f"{TEMPLATE_DIR}/attack_button_v3.png",
    f"{TEMPLATE_DIR}/attack_button_v4.png",
    f"{TEMPLATE_DIR}/attack_button_v5.png",
]

FIND_MATCH_TEMPLATE = f"{TEMPLATE_DIR}/find_a_match.png"
ATTACK_FINAL_TEMPLATE = f"{TEMPLATE_DIR}/attack_final.png"
NEXT_TEMPLATE = f"{TEMPLATE_DIR}/next.png"
SURRENDER_TEMPLATES = [
    f"{TEMPLATE_DIR}/surrender.png",
    f"{TEMPLATE_DIR}/surrender_v1.png",
]
OKAY_TEMPLATES = [
    f"{TEMPLATE_DIR}/okay.png",
    f"{TEMPLATE_DIR}/okay_v1.png",
]
RETURN_HOME_TEMPLATE = f"{TEMPLATE_DIR}/return_home.png"
CLAIM_REWARD_TEMPLATE = f"{TEMPLATE_DIR}/claim_reward_button.png"
CHEST_TEMPLATE = f"{TEMPLATE_DIR}/chest.png"
SKIP_TEMPLATE = f"{TEMPLATE_DIR}/skip.png"
CONTINUE_TEMPLATE = f"{TEMPLATE_DIR}/continue.png"

HERO_TEMPLATES = {
    "king": f"{TEMPLATE_DIR}/king.png",
    "queen": f"{TEMPLATE_DIR}/queen.png",
    "warden": f"{TEMPLATE_DIR}/warden.png",
    "champion": f"{TEMPLATE_DIR}/champion.png",
    "minion_prince": f"{TEMPLATE_DIR}/minion_prince.png",
    "dragon_duke": f"{TEMPLATE_DIR}/dragon_duke.png",
}

SIEGE_MACHINE_TEMPLATES = [
    f"{TEMPLATE_DIR}/siege_machine_v1.png",
    f"{TEMPLATE_DIR}/siege_machine_v2.png",
    f"{TEMPLATE_DIR}/siege_machine_v3.png",
    f"{TEMPLATE_DIR}/siege_machine_v4.png",
    f"{TEMPLATE_DIR}/siege_machine_v5.png",
]

SPELL_TEMPLATES = {
    "clone": f"{TEMPLATE_DIR}/clone.png",
    "rage": f"{TEMPLATE_DIR}/rage.png",
    "freeze": f"{TEMPLATE_DIR}/freeze.png",
    "totem": f"{TEMPLATE_DIR}/totem.png",
    "jump": f"{TEMPLATE_DIR}/jump.png",
}

VILLAGE_RETRY_DELAY = 3  # seconds between village confirmation retries

# Camera centering (diagonal swipe to normalize view before deploying)
SWIPE_UP_ANGLE = 45      # swipe that brings TOP of base into view
SWIPE_DOWN_ANGLE = 225   # swipe that brings BOTTOM of base into view
SWIPE_DISTANCE = 300
SWIPE_DURATION = 300
SCREEN_W = 1600
SCREEN_H = 900


# ===================== STARTUP =====================
def load_ocr():
    print("[INIT] Loading OCR model...")
    reader = easyocr.Reader(['en'], gpu=False, verbose=False)
    print("[INIT] OCR model ready.")
    return reader


# ===================== ADB CONNECTION =====================
def connect_adb(max_retries=10, delay=3):
    attempt = 1
    while attempt <= max_retries:
        result = subprocess.run(
            f'"{ADB_PATH}" connect {LDPLAYER_ADB}',
            shell=True, capture_output=True, text=True
        )
        output = result.stdout.strip() + result.stderr.strip()

        if "connected" in output.lower() or "already connected" in output.lower():
            print("[ADB] Connected.")
            return True

        print(f"[ADB] Connection failed (attempt {attempt}). Retrying in {delay}s...")
        time.sleep(delay)
        attempt += 1

    print("[ADB] Failed to connect after max retries.")
    return False


# ===================== BRING LDPLAYER TO FRONT =====================
def focus_ldplayer():
    hwnd = win32gui.FindWindow(None, "LDPlayer")
    if not hwnd:
        print("[LD] Window not found.")
        return

    win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)

    # Windows blocks SetForegroundWindow if our process doesn't currently
    # have focus permission (common right after launching as a subprocess).
    # Retry a few times with a tiny delay instead of crashing the bot.
    for attempt in range(5):
        try:
            win32gui.SetForegroundWindow(hwnd)
            print("[LD] Window focused.")
            return
        except Exception:
            time.sleep(0.4)

    # Fallback: bring it to top even if we can't fully steal focus —
    # this still lets ADB/taps work since they target the window directly,
    # not the OS focus state.
    try:
        win32gui.BringWindowToTop(hwnd)
        print("[LD] Window brought to top (focus not granted by OS, continuing anyway).")
    except Exception as e:
        print(f"[LD] Could not focus or raise window: {e}. Continuing anyway.")



# ===================== OCR READ NUMBER =====================
def read_number(reader, img, box):
    x1, y1, x2, y2 = box
    crop = img[y1:y2, x1:x2]
    crop = cv2.resize(crop, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)

    results = reader.readtext(crop, allowlist='0123456789')
    results.sort(key=lambda r: r[0][0][0])
    text = "".join([r[1] for r in results])

    digits = re.sub(r'[^0-9]', '', text)
    return int(digits) if digits else 0


# ===================== SCAN VILLAGE RESOURCES =====================
def scan_village_resources(reader, img=None):
    if img is None:
        img = get_screenshot()
    if img is None:
        print("[SCAN] Failed to capture screenshot.")
        return None, None

    gold = read_number(reader, img, GOLD_BOX)
    elixir = read_number(reader, img, ELIXIR_BOX)

    print("┌──────────────────────────┐")
    print(f"│ 🪙  Gold   : {gold:>12,} │")
    print(f"│ 💧  Elixir : {elixir:>12,} │")
    print("└──────────────────────────┘")

    return gold, elixir


# ===================== SCAN ENEMY LOOT =====================
def scan_enemy_loot(reader, max_retries=10, retry_delay=LOOT_READ_RETRY_DELAY):
    """Reads enemy 'Available Loot' values. Retries if any value reads as 0."""
    for attempt in range(1, max_retries + 1):
        img = get_screenshot()
        if img is None:
            print(f"[ENEMY] Screenshot failed (attempt {attempt}). Retrying in {retry_delay}s...")
            time.sleep(retry_delay)
            continue

        gold = read_number(reader, img, LOOT_GOLD_BOX)
        elixir = read_number(reader, img, LOOT_ELIXIR_BOX)
        dark_elixir = read_number(reader, img, LOOT_DARK_ELIXIR_BOX)

        if gold == 0 or elixir == 0:
            print(f"[ENEMY] Loot read incomplete (attempt {attempt}). Retrying in {retry_delay}s...")
            time.sleep(retry_delay)
            continue

        print("┌──────────────────────────────────┐")
        print(f"│ Enemy Loot Available               │")
        print(f"│ 🪙  Gold        : {gold:>10,} │")
        print(f"│ 💧  Elixir      : {elixir:>10,} │")
        print(f"│ 🌑  Dark Elixir : {dark_elixir:>10,} │")
        print("└──────────────────────────────────┘")

        return gold, elixir, dark_elixir

    print("[ENEMY] Failed to read loot after max retries.")
    return None, None, None


# ===================== DECIDE ATTACK OR SKIP =====================
def decide_attack(gold, elixir, dark_elixir):
    """Returns True if loot meets thresholds (proceed to attack), else False (skip/next)."""
    if gold is None:
        return False

    checks = []

    if ACTIVE_THRESHOLDS.get("gold", True):
        checks.append(gold >= MIN_GOLD_LOOT)

    if ACTIVE_THRESHOLDS.get("elixir", True):
        checks.append(elixir >= MIN_ELIXIR_LOOT)

    if ACTIVE_THRESHOLDS.get("dark_elixir", True):
        checks.append(dark_elixir >= MIN_DARK_ELIXIR_LOOT)

    if not checks:
        # No thresholds active - default to not attacking
        meets_threshold = False
    elif MATCH_MODE == "all":
        meets_threshold = all(checks)
    else:  # "any"
        meets_threshold = any(checks)

    if meets_threshold:
        print(f"[DECISION] Loot meets threshold (mode={MATCH_MODE}) -> ATTACK")
    else:
        print(f"[DECISION] Loot below threshold (mode={MATCH_MODE}) -> SKIP (find next)")

    return meets_threshold


# ===================== TAP NEXT (SKIP BASE) =====================
def tap_next(max_retries=5):
    """Finds and taps the 'Next' button to skip this base, with retries."""
    for attempt in range(1, max_retries + 1):
        img = get_screenshot(force=True)
        match = find_template(img, NEXT_TEMPLATE)
        if match:
            x, y, _ = match
            human_tap(x, y, jitter=JITTER_BUTTON, label="next")
            print("[SKIP] Tapped 'Next' button.")
            human_delay()
            return True

        print(f"[SKIP] 'Next' button not found (attempt {attempt}/{max_retries}). Retrying...")
        time.sleep(LOOT_READ_RETRY_DELAY)

    print("[SKIP] Failed to find 'Next' button after max retries.")
    return False


# ===================== SURRENDER =====================
def surrender(max_retries=5):
    """Finds and taps the 'Surrender' button, then confirms with 'Okay'."""
    print("[SURRENDER] Surrendering battle...")

    for attempt in range(1, max_retries + 1):
        img = get_screenshot(force=True)
        match = find_any_template(img, SURRENDER_TEMPLATES)
        if match:
            x, y, _ = match
            human_tap(x, y, jitter=JITTER_BUTTON, label="surrender")
            human_delay()
            break

        print(f"[SURRENDER] Surrender button not found (attempt {attempt}/{max_retries}). Retrying...")
        time.sleep(1)
    else:
        print("[SURRENDER] Failed to find Surrender button.")
        return False

    for attempt in range(1, max_retries + 1):
        img = get_screenshot(force=True)
        match = find_any_template(img, OKAY_TEMPLATES)
        if match:
            x, y, _ = match
            human_tap(x, y, jitter=JITTER_BUTTON, label="okay")
            human_delay()
            print("[SURRENDER] Confirmed.")
            return True

        print(f"[SURRENDER] Okay button not found (attempt {attempt}/{max_retries}). Retrying...")
        time.sleep(1)

    print("[SURRENDER] Failed to find Okay button.")
    return False


# ===================== RETURN HOME =====================
def end_battle_screen(max_retries=40, retry_delay=5):
    """Polls for either Return Home or Claim Reward button after battle ends.
    Returns 'return_home', 'claim_reward', or None if neither found in time."""
    print("[END BATTLE] Waiting for Return Home or Claim Reward...")

    for attempt in range(1, max_retries + 1):
        img = get_screenshot(force=True)

        match = find_template(img, RETURN_HOME_TEMPLATE)
        if match:
            x, y, _ = match
            human_tap(x, y, jitter=JITTER_BUTTON, label="return home")
            human_delay()
            print("[END BATTLE] Tapped Return Home.")
            return "return_home"

        match = find_template(img, CLAIM_REWARD_TEMPLATE)
        if match:
            x, y, _ = match
            human_tap(x, y, jitter=JITTER_BUTTON, label="claim reward")
            human_delay()
            print("[END BATTLE] Tapped Claim Reward.")
            return "claim_reward"

        time.sleep(retry_delay)

    print("[END BATTLE] Failed to find Return Home or Claim Reward after max retries.")
    return None


def claim_reward_flow():
    """Handles the claim reward sequence: chest -> skip -> continue."""
    print("[CLAIM REWARD] Checking for chest...")
    time.sleep(5)

    img = get_screenshot(force=True)
    match = find_template(img, CHEST_TEMPLATE)
    if not match:
        print("[CLAIM REWARD] No chest found. Proceeding to post cleanup.")
        return

    x, y, _ = match
    human_tap(x, y, jitter=JITTER_BUTTON, label="chest")
    human_delay()
    print("[CLAIM REWARD] Tapped chest.")

    time.sleep(5)
    img = get_screenshot(force=True)
    match = find_template(img, SKIP_TEMPLATE)
    if match:
        x, y, _ = match
        human_tap(x, y, jitter=JITTER_BUTTON, label="skip")
        human_delay()
        print("[CLAIM REWARD] Tapped skip.")

    time.sleep(5)
    img = get_screenshot(force=True)
    match = find_template(img, CONTINUE_TEMPLATE)
    if match:
        x, y, _ = match
        human_tap(x, y, jitter=JITTER_BUTTON, label="continue")
        human_delay()
        print("[CLAIM REWARD] Tapped continue.")

    print("[CLAIM REWARD] Done. Proceeding to post cleanup.")


# ===================== TEMPLATE MATCHING =====================
def find_template(img, template_path, threshold=MATCH_THRESHOLD):
    if not os.path.exists(template_path):
        return None

    template = cv2.imread(template_path)
    if template is None:
        return None

    result = cv2.matchTemplate(img, template, cv2.TM_CCOEFF_NORMED)
    _, max_val, _, max_loc = cv2.minMaxLoc(result)

    if max_val >= threshold:
        h, w = template.shape[:2]
        center_x = max_loc[0] + w // 2
        center_y = max_loc[1] + h // 2
        return (center_x, center_y, max_val)

    return None


def find_any_template(img, template_paths, threshold=MATCH_THRESHOLD):
    for path in template_paths:
        match = find_template(img, path, threshold)
        if match:
            return match
    return None


# ===================== CAMERA CENTERING =====================
def center_screen(direction):
    """Performs a diagonal swipe to normalize camera position before deploying.
    direction: 'up' (reveals top of base) or 'down' (reveals bottom of base)."""
    cx = SCREEN_W // 2
    cy = SCREEN_H // 2

    angle = SWIPE_UP_ANGLE if direction == "up" else SWIPE_DOWN_ANGLE
    rad = math.radians(angle)
    dx = int(math.cos(rad) * SWIPE_DISTANCE)
    dy = int(math.sin(rad) * SWIPE_DISTANCE)

    _report_swipe(cx, cy, cx + dx, cy + dy)

    subprocess.run(
        f'"{ADB_PATH}" -s {LDPLAYER_ADB} shell input touchscreen swipe '
        f'{cx} {cy} {cx + dx} {cy + dy} {SWIPE_DURATION}',
        shell=True
    )
    time.sleep(0.6)


# ===================== ADB TAP (HUMANIZED) =====================
# Jitter presets: (jitter_x, jitter_y)
JITTER_BUTTON = (90, 17)   # Wide horizontal buttons
JITTER_ICON   = (13, 27)   # Small icons (heroes, troops, spells) - vertically spread
JITTER_DEPLOY = (40, 40)   # Open battlefield deploy points

# ---- Tap reporting for the visual overlay (Show Taps feature) ----
TAP_REPORT_FILE = "last_tap.json"

def _report_tap(x, y):
    """Writes the most recent tap location for the optional overlay UI to read.
    This does not affect bot behavior — purely informational."""
    try:
        with open(TAP_REPORT_FILE, "w") as f:
            json.dump({"type": "tap", "x": x, "y": y, "t": time.time()}, f)
    except Exception:
        pass  # never let overlay reporting break the bot


def _report_swipe(x1, y1, x2, y2):
    """Same as _report_tap but for swipe/drag/hold gestures — lets the
    overlay draw a line + arrow instead of a single dot."""
    try:
        with open(TAP_REPORT_FILE, "w") as f:
            json.dump({"type": "swipe", "x1": x1, "y1": y1,
                      "x2": x2, "y2": y2, "t": time.time()}, f)
    except Exception:
        pass


def human_tap(x, y, jitter=JITTER_BUTTON, label=None):
    """Tap with separate X/Y jitter and variable press duration to mimic human touch."""
    jx = x + random.randint(-jitter[0], jitter[0])
    jy = y + random.randint(-jitter[1], jitter[1])

    # Slight end-point drift
    ex = jx + random.randint(-3, 3)
    ey = jy + random.randint(-3, 3)

    # Random press duration (ms)
    duration = random.randint(60, 150)

    _report_tap(jx, jy)

    subprocess.run(
        f'"{ADB_PATH}" -s {LDPLAYER_ADB} shell input swipe {jx} {jy} {ex} {ey} {duration}',
        shell=True
    )

    if label:
        print(f"  -> tapped {label} at ({jx}, {jy})")


def human_delay(min_s=0.5, max_s=0.8):
    time.sleep(random.uniform(min_s, max_s))


    # ===================== HUMAN PINCH =====================
def perform_human_pinch(d):
    """Randomized pinch-in to zoom out view."""
    target = d(resourceId="android:id/content")
    
    # Jitter the values for human-like behavior
    percent = 80 + random.randint(-5, 5)
    steps = 15 + random.randint(-3, 3)
    
    print(f"[PINCH] Zooming out (Percent: {percent}, Steps: {steps})...")
    target.pinch_in(percent=percent, steps=steps)
    time.sleep(1) # Short pause after zooming


# ===================== SCREENSHOT CACHE =====================
_last_screenshot = None
_last_screenshot_time = 0
SCREENSHOT_CACHE_TTL = 0.5  # seconds


def get_screenshot(force=False):
    global _last_screenshot, _last_screenshot_time
    now = time.time()
    if not force and _last_screenshot is not None and (now - _last_screenshot_time) < SCREENSHOT_CACHE_TTL:
        return _last_screenshot

    result = subprocess.run(
        f'"{ADB_PATH}" -s {LDPLAYER_ADB} exec-out screencap -p',
        shell=True, capture_output=True
    )
    img_bytes = result.stdout
    img_array = np.frombuffer(img_bytes, dtype=np.uint8)
    img = cv2.imdecode(img_array, cv2.IMREAD_COLOR)

    _last_screenshot = img
    _last_screenshot_time = now
    return img


# ===================== TROOP DEPLOYMENT =====================
def select_troop(troop_name):
    """Taps the troop icon in the deploy bar to select it."""
    point_str = coordination.get("troop_select", troop_name, fallback=None)
    if not point_str:
        print(f"[DEPLOY] No troop_select coordinate for {troop_name}. Skipping.")
        return False

    x, y = parse_point(point_str)
    human_tap(x, y, jitter=JITTER_ICON, label=troop_name)
    return True


def deploy_tap(troop_name, count, zone):
    points_str = coordination.get("deploy_points", zone, fallback=None)
    if not points_str:
        return

    points = parse_point_list(points_str)
    if not points:
        return

    third = len(points) // 3
    left_zone = points[:third]
    middle_zone = points[third:third*2]
    right_zone = points[third*2:]

    # SELECT ONCE
    if not select_troop(troop_name):
        return

    troops_deployed = 0

    while troops_deployed < count:
        for zone_points in [left_zone, middle_zone, right_zone]:

            if troops_deployed >= count:
                break

            x, y = random.choice(zone_points)

            human_tap(
                x,
                y,
                jitter=JITTER_DEPLOY,
                label="troop deploy"
            )

            troops_deployed += 1

            time.sleep(random.uniform(0.01, 0.05))


def deploy_hold(troop_name, count, zone):
    """Hold deployment - cycles through zone-specific deploy points, holding for a duration scaled by count."""
    points_str = coordination.get("deploy_points", zone, fallback=None)
    if not points_str:
        print(f"[DEPLOY] No deploy_points configured for zone '{zone}'. Skipping.")
        return

    points = parse_point_list(points_str)
    if not points:
        print(f"[DEPLOY] deploy_points for zone '{zone}' is empty. Skipping.")
        return

    if not select_troop(troop_name):
        return

    # Roughly ~150ms of hold per troop, distributed across hold points
    per_point = max(1, count // len(points))
    remainder = count - (per_point * len(points))

    for idx, (x, y) in enumerate(points):
        troop_amount = per_point + (remainder if idx == len(points) - 1 else 0)
        if troop_amount <= 0:
            continue

        duration_ms = int(troop_amount * random.uniform(120, 180))
        ex = x + random.randint(-3, 3)
        ey = y + random.randint(-3, 3)

        _report_swipe(x, y, ex, ey)

        subprocess.run(
            f'"{ADB_PATH}" -s {LDPLAYER_ADB} shell input swipe {x} {y} {ex} {ey} {duration_ms}',
            shell=True
        )
        time.sleep(random.uniform(0.2, 0.4))


def deploy_drag(troop_name, count, zone):
    """Drag and drop deployment - drags from start to end point, repeated for count."""
    points_str = coordination.get("drag_points", zone, fallback=None)
    if not points_str:
        print(f"[DEPLOY] No drag_points configured for zone '{zone}'. Skipping.")
        return

    pairs = parse_point_list(points_str)
    if len(pairs) < 2:
        print(f"[DEPLOY] drag_points for zone '{zone}' needs a start and end point. Skipping.")
        return

    start = pairs[0]
    end = pairs[1]

    for i in range(count):
        if not select_troop(troop_name):
            return

        sx = start[0] + random.randint(-5, 5)
        sy = start[1] + random.randint(-5, 5)
        ex = end[0] + random.randint(-5, 5)
        ey = end[1] + random.randint(-5, 5)
        duration_ms = random.randint(200, 400)

        _report_swipe(sx, sy, ex, ey)

        subprocess.run(
            f'"{ADB_PATH}" -s {LDPLAYER_ADB} shell input swipe {sx} {sy} {ex} {ey} {duration_ms}',
            shell=True
        )
        time.sleep(random.uniform(0.15, 0.3))


def deploy_troops(zone):
    """Deploys all troops in slot order (troop_1 -> troop_10) based on attack_mode, counts, and target zone."""
    print(f"[DEPLOY] Deploying troops (zone={zone})...")

    for i in range(1, 11):
        troop_name = f"troop_{i}"
        troop_data = TROOPS.get(troop_name, {})
        count = troop_data.get("count", 0)
        enabled = troop_data.get("enabled", True)

        if not enabled or count <= 0:
            continue

        if ATTACK_MODE == "tap":
            deploy_tap(troop_name, count, zone)
        elif ATTACK_MODE == "hold":
            deploy_hold(troop_name, count, zone)
        elif ATTACK_MODE == "drag":
            deploy_drag(troop_name, count, zone)
        else:
            print(f"[DEPLOY] Unknown attack_mode '{ATTACK_MODE}'.")
            continue

        human_delay(0.4, 0.8)

    print("[DEPLOY] Deployment complete.")


# ===================== HEROES, SIEGE MACHINE & SPELLS =====================
def deploy_extras(zone):
    """Single scan for heroes, siege machine, and available spells.
    Deploys heroes + siege machine (random order, mid-range zone point).
    Returns a combined schedule of (kind, name, x, y, fire_time) for
    hero abilities and spell deployments."""

    attack_start = time.time()
    schedule = []  # list of (kind, name, x, y, fire_time)

    # Mid-range deploy point (index 6-8 out of the zone's points) - used for heroes & siege machine
    points_str = coordination.get("deploy_points", zone, fallback=None)
    points = parse_point_list(points_str) if points_str else []

    if not points:
        print(f"[EXTRAS] No deploy_points for zone '{zone}'. Skipping heroes/siege.")
    else:
        mid_index = min(random.randint(6, 8), len(points) - 1)
        deploy_x, deploy_y = points[mid_index]

        # ---- Heroes ----
        hero_names = list(HEROES.keys())
        random.shuffle(hero_names)

        for hero_name in hero_names:
            template_path = HERO_TEMPLATES.get(hero_name)
            img = get_screenshot()
            match = find_template(img, template_path)

            if not match:
                continue  # hero not found, skip

            hx, hy, _ = match
            human_tap(hx, hy, jitter=JITTER_ICON, label="hero icon")  # select hero
            time.sleep(random.uniform(0, 0.05))

            human_tap(deploy_x, deploy_y, jitter=JITTER_DEPLOY, label="hero deploy")  # deploy at mid-range zone point
            print(f"[EXTRAS] Deployed hero: {hero_name}")

            ability_delay = HEROES.get(hero_name, {}).get("ability_delay", 0)
            if ability_delay > 0:
                schedule.append(("ability", hero_name, deploy_x, deploy_y, attack_start + ability_delay))

            time.sleep(random.uniform(0, 0.05))

        # ---- Siege Machine ----
        img = get_screenshot()
        match = find_any_template(img, SIEGE_MACHINE_TEMPLATES)
        if match:
            sx, sy, _ = match
            human_tap(sx, sy, jitter=JITTER_ICON, label="siege machine icon")  # select siege machine
            time.sleep(random.uniform(0, 0.05))

            human_tap(deploy_x, deploy_y, jitter=JITTER_DEPLOY, label="hero deploy")  # deploy at mid-range zone point
            print("[EXTRAS] Deployed siege machine")
            time.sleep(random.uniform(0, 0.05))

    # ---- Spells ----
    for spell_name, spell_data in SPELLS.items():
        count = spell_data.get("count", 0)
        if count <= 0:
            continue

        template_path = SPELL_TEMPLATES.get(spell_name)
        img = get_screenshot()
        match = find_template(img, template_path)

        if not match:
            continue  # spell not available, skip

        point_str = coordination.get(f"spell_points_{zone}", spell_name, fallback=None)
        if not point_str or point_str.strip() == "0,0":
            print(f"[EXTRAS] No spell_points for {spell_name} in zone '{zone}'. Skipping.")
            continue

        points = parse_point_list(point_str)
        if not points:
            continue

        deploy_delay = spell_data.get("deploy_delay", 0)
        fire_time = attack_start + deploy_delay

        for i in range(count):
            sx, sy = points[i % len(points)]
            schedule.append(("spell", spell_name, sx, sy, fire_time))

    return schedule


def run_extras_schedule(schedule):
    """Waits for and executes each scheduled hero ability / spell deployment."""
    if not schedule:
        return

    # Sort by fire time to ensure correct sequencing
    schedule = sorted(schedule, key=lambda item: item[4])
    
    # Track which spells have been selected to avoid re-selecting in the same sequence
    selected_spells = set()

    for kind, name, x, y, fire_time in schedule:
        wait_time = fire_time - time.time()
        if wait_time > 0:
            time.sleep(wait_time)

        if kind == "ability":
            template_path = HERO_TEMPLATES.get(name)
            img = get_screenshot()
            match = find_template(img, template_path)
            if match:
                hx, hy, _ = match
                human_tap(hx, hy, jitter=JITTER_ICON, label=f"{name} ability icon")
                human_delay(0.2, 0.4)
            human_tap(x, y, jitter=JITTER_DEPLOY, label=f"{name} ability deploy")
            print(f"[EXTRAS] Activated ability: {name}")

        elif kind == "spell":
            # Select the spell icon only if it's the first time we are using it
            if name not in selected_spells:
                img = get_screenshot()
                match = find_template(img, SPELL_TEMPLATES.get(name))
                if not match:
                    continue  # Spell not found, skip
                
                spell_x, spell_y, _ = match
                human_tap(spell_x, spell_y, jitter=JITTER_ICON, label=f"select {name}")
                selected_spells.add(name)
                human_delay(0.2, 0.4)
            
            # Deploy the spell at the current coordinate without re-selecting
            human_tap(x, y, jitter=JITTER_DEPLOY, label=f"deploy {name}")
            print(f"[EXTRAS] Deployed {name} at ({x}, {y})")

        human_delay(0.3, 0.6)


# ===================== CONFIRM ON VILLAGE SCREEN =====================
def confirm_on_village_screen(img=None):
    if img is None:
        img = get_screenshot()
    if img is None:
        return False

    match = find_any_template(img, ATTACK_BUTTON_TEMPLATES)
    return match is not None


def wait_until_in_village(retry_delay=VILLAGE_RETRY_DELAY):
    print("[VILLAGE] Checking village screen...")
    while True:
        img = get_screenshot()
        if confirm_on_village_screen(img):
            print("[VILLAGE] Confirmed.")
            return img
        print(f"[VILLAGE] Not detected. Retrying in {retry_delay}s...")
        time.sleep(retry_delay)



# ===================== FIND LOOT =====================
def find_loot():
    print("[LOOT] Starting find loot...")

    # Step 1: Press attack button
    img = get_screenshot(force=True)
    match = find_any_template(img, ATTACK_BUTTON_TEMPLATES)
    if not match:
        print("[LOOT] Attack button not found. Aborting.")
        return False

    x, y, _ = match
    human_tap(x, y, jitter=JITTER_BUTTON, label="attack button")
    print("[LOOT] Tapped Attack button.")
    human_delay(0.3, 0.6)

    # Step 2: Look for find_a_match and click it
    img = get_screenshot(force=True)
    match = find_template(img, FIND_MATCH_TEMPLATE)
    if not match:
        print("[LOOT] 'Find a Match' not found. Returning to village check...")
        return False

    x, y, _ = match
    human_tap(x, y, jitter=JITTER_BUTTON, label="find a match")
    print("[LOOT] Tapped 'Find a Match'.")
    human_delay(0.3, 0.6)

    # Step 3: Look for attack_final and click it
    img = get_screenshot(force=True)
    match = find_template(img, ATTACK_FINAL_TEMPLATE)
    if not match:
        print("[LOOT] 'Attack' final button not found. Aborting.")
        return False

    x, y, _ = match
    human_tap(x, y, jitter=JITTER_BUTTON, label="attack final")
    print("[LOOT] Tapped final Attack button.")
    human_delay(0.3, 0.6)

    print("[LOOT] Done.")
    return True

# ===================== MAIN =====================
def main():
    print("=== Bot starting ===")

    d = u2.connect(LDPLAYER_ADB)
    reader = load_ocr()

    if not connect_adb():
        print("[MAIN] Exiting - ADB connection failed.")
        return

    focus_ldplayer()
    time.sleep(1.5)

    cycle_count = 0
    pinch_counter = 0
    pinch_target = random.randint(4, 6)

    perform_human_pinch(d)

    while True:
        cycle_count += 1
        # --- ONLY PRINT THE CYCLE NUMBER ONCE ---
        print(f"\n========== CYCLE {cycle_count} ==========")
        
        # --- PINCH LOGIC ---
        pinch_counter += 1
        if pinch_counter >= pinch_target:
            perform_human_pinch(d)
            pinch_counter = 0
            pinch_target = random.randint(4, 6)

        img = wait_until_in_village()
        scan_village_resources(reader, img)

        while True:
            success = find_loot()
            if success:
                print("[MAIN] Find loot succeeded. Waiting before reading enemy loot...")
                human_delay(2, 3)

                gold, elixir, dark_elixir = scan_enemy_loot(reader)
                should_attack = decide_attack(gold, elixir, dark_elixir)

                while not should_attack:
                    print("[MAIN] -> Skipping base, tapping Next...")
                    if not tap_next():
                        print("[MAIN] -> Could not skip. Stopping.")
                        break

                    human_delay(2, 3)
                    gold, elixir, dark_elixir = scan_enemy_loot(reader)
                    should_attack = decide_attack(gold, elixir, dark_elixir)

                if should_attack:
                    print("[MAIN] -> Proceeding to attack stage")

                    direction = random.choice(["up", "down"])
                    side = random.choice(["left", "right"])
                    zone = f"{'top' if direction == 'up' else 'bottom'}_{side}"
                    print(f"[MAIN] -> Swiping '{direction}', targeting zone '{zone}'")

                    attack_start_time = time.time()

                    center_screen(direction)
                    deploy_troops(zone)

                    schedule = deploy_extras(zone)
                    run_extras_schedule(schedule)

                    if SURRENDER_ENABLED:
                        elapsed = time.time() - attack_start_time
                        wait_time = SURRENDER_TIME - elapsed
                        if wait_time > 0:
                            time.sleep(wait_time)
                        surrender()
                    else:
                        print("[MAIN] -> Surrender disabled. Waiting for battle to end...")

                    result = end_battle_screen(max_retries=40, retry_delay=5)

                    if result == "claim_reward":
                        claim_reward_flow()
                    elif result == "return_home":
                        pass  # straight to post cleanup

                    # Check for an "Okay" popup before proceeding
                    img = get_screenshot(force=True)
                    match = find_any_template(img, OKAY_TEMPLATES)
                    if match:
                        x, y, _ = match
                        human_tap(x, y, jitter=JITTER_BUTTON, label="okay popup")
                        human_delay()
                        print("[MAIN] Tapped Okay popup.")

                    print("[MAIN] -> Proceeding to post cleanup (TODO)")
                    # TODO: post cleanup stage

                break

            print(f"[MAIN] Retrying in {VILLAGE_RETRY_DELAY}s...")
            time.sleep(VILLAGE_RETRY_DELAY)

            img = wait_until_in_village()
            scan_village_resources(reader, img)


if __name__ == "__main__":
    main()



#