import warnings
warnings.filterwarnings("ignore")

import subprocess
import cv2
import numpy as np

ADB_PATH = "adb"
LDPLAYER_ADB = "127.0.0.1:5555"
OUTPUT_FILE = "picked_coords.txt"


def get_screenshot():
    result = subprocess.run(
        f'"{ADB_PATH}" -s {LDPLAYER_ADB} exec-out screencap -p',
        shell=True, capture_output=True
    )
    img_bytes = result.stdout
    img_array = np.frombuffer(img_bytes, dtype=np.uint8)
    img = cv2.imdecode(img_array, cv2.IMREAD_COLOR)
    return img


picked = []
display_img = None
counter = [1]


def on_mouse(event, x, y, flags, param):
    global display_img
    if event == cv2.EVENT_LBUTTONDOWN:
        picked.append((counter[0], x, y))
        print(f"{counter[0]}: ({x}, {y})")

        # Draw marker + number on the image
        cv2.circle(display_img, (x, y), 5, (0, 0, 255), -1)
        cv2.putText(display_img, str(counter[0]), (x + 8, y - 8),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)

        counter[0] += 1


def main():
    global display_img

    print("Taking screenshot...")
    img = get_screenshot()
    if img is None:
        print("Failed to capture screenshot.")
        return

    print(f"Screenshot size: {img.shape}")
    display_img = img.copy()

    cv2.namedWindow("Click points (ESC to save & quit)", cv2.WINDOW_NORMAL)
    cv2.setMouseCallback("Click points (ESC to save & quit)", on_mouse)

    print("Click points in order (1, 2, 3, ...). Press ESC when done.")

    while True:
        cv2.imshow("Click points (ESC to save & quit)", display_img)
        key = cv2.waitKey(20) & 0xFF
        if key == 27:  # ESC
            break

    cv2.destroyAllWindows()

    cv2.imwrite("picked_coords_preview.png", display_img)

    with open(OUTPUT_FILE, "w") as f:
        for num, x, y in picked:
            line = f"{num}: {x},{y}"
            f.write(line + "\n")

        # Also write a ready-to-paste line for coordination.ini
        ini_line = ";".join(f"{x},{y}" for _, x, y in picked)
        f.write("\n--- Paste this into coordination.ini [deploy_points] points = ---\n")
        f.write(ini_line + "\n")

    print(f"\nSaved {len(picked)} points to {OUTPUT_FILE}")
    print("Saved preview image to picked_coords_preview.png")
    print("\nReady-to-paste line for coordination.ini:")
    print(ini_line)


if __name__ == "__main__":
    main()