import warnings
warnings.filterwarnings("ignore")
import subprocess
import time
import os
import cv2
import numpy as np
import easyocr

# ===================== CONFIGURATION =====================
ADB_PATH = r"C:\platform-tools\adb.exe"
TEMPLATE_DIR = r"C:\Users\kawsar\Desktop\project 1\templates"
BUILDER_TEMPLATE = os.path.join(TEMPLATE_DIR, "builder.png")
LDPLAYER_ADB = "127.0.0.1:5555"

# Swipe & Scan Settings
SWIPE_X = 817
START_Y = 650
END_Y = 250
MENU_CROP = [222, 721, 621, 766] # [y_min, y_max, x_min, x_max]

# Second Click Coordinates (Center of 757,754,667,782)
UPGRADE_BTN_X = 712
UPGRADE_BTN_Y = 768

# ===================== CORE FUNCTIONS =====================
def connect_adb():
    subprocess.run(f'"{ADB_PATH}" connect {LDPLAYER_ADB}', shell=True, capture_output=True)

def get_screenshot():
    cmd = f'"{ADB_PATH}" -s {LDPLAYER_ADB} exec-out screencap -p'
    result = subprocess.run(cmd, shell=True, capture_output=True)
    if result.returncode != 0 or not result.stdout:
        return None
    return cv2.imdecode(np.frombuffer(result.stdout, dtype=np.uint8), cv2.IMREAD_COLOR)

def find_template(img, template_path, threshold=0.70):
    if not os.path.exists(template_path): return None
    template = cv2.imread(template_path)
    result = cv2.matchTemplate(img, template, cv2.TM_CCOEFF_NORMED)
    _, max_val, _, max_loc = cv2.minMaxLoc(result)
    if max_val >= threshold:
        return (max_loc[0] + template.shape[1]//2, max_loc[1] + template.shape[0]//2)
    return None

def human_tap(x, y, label="tap"):
    subprocess.run(f'"{ADB_PATH}" -s {LDPLAYER_ADB} shell input swipe {x} {y} {x} {y} 100', shell=True)
    print(f"[ACTION] Tapped {label} at {x}, {y}")

def scroll_menu():
    print("[FLOW] Swiping...")
    cmd = f'"{ADB_PATH}" -s {LDPLAYER_ADB} shell input swipe {SWIPE_X} {START_Y} {SWIPE_X} {END_Y} 1500'
    subprocess.run(cmd, shell=True)
    time.sleep(2.0) 

# ===================== MAIN FLOW =====================
def upgrade_walls_flow(reader):
    print("[FLOW] Starting Upgrade Wall Flow...")
    
    img = get_screenshot()
    if img is None: return
    
    builder = find_template(img, BUILDER_TEMPLATE)
    if not builder:
        print("[FAIL] Builder icon not found.")
        return
    
    human_tap(builder[0], builder[1], "builder")
    time.sleep(2)

    for i in range(10):
        print(f"[FLOW] Scanning attempt {i+1}/10...")
        img = get_screenshot()
        if img is None: break
        
        menu_crop = img[MENU_CROP[0]:MENU_CROP[1], MENU_CROP[2]:MENU_CROP[3]]
        results = reader.readtext(menu_crop)
        
        found = False
        for (bbox, text, prob) in results:
            if "wall" in text.lower():
                (tl, tr, br, bl) = bbox
                x_tap = int((tl[0] + br[0]) / 2 + MENU_CROP[2])
                y_tap = int((tl[1] + br[1]) / 2 + MENU_CROP[0])
                
                print(f"[SUCCESS] Found '{text}' at {x_tap}, {y_tap}")
                
                # Action 1: Click the wall
                human_tap(x_tap, y_tap, "wall")
                
                # Action 2: Wait then click the upgrade button
                print(f"[FLOW] Waiting 1.75s to confirm upgrade...")
                time.sleep(1.75)
                human_tap(UPGRADE_BTN_X, UPGRADE_BTN_Y, "upgrade_button")
                
                found = True
                break
        
        if found: 
            print("[SUCCESS] Wall upgraded. Exiting.")
            return
        
        scroll_menu()

def main():
    connect_adb()
    print("[INIT] Loading OCR...")
    reader = easyocr.Reader(['en'], gpu=False, verbose=False)
    upgrade_walls_flow(reader)
    print("=== TEST COMPLETE ===")

if __name__ == "__main__":
    main()