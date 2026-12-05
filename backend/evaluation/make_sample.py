import csv
import os
import random

from PIL import Image

DATA_FOLDER = os.path.join(os.path.dirname(__file__), "..", "..", "..", "skinsense dataset")
PHOTO_FOLDER = os.path.join("Classification", "JPEGImages")
CONTROL_FOLDER = "controls"
SAMPLE_FILE = os.path.join(DATA_FOLDER, "sample.csv")

PHOTOS_PER_LEVEL = 25
REPEAT_PHOTOS = 10
LEVEL_TO_APP = {"0": "mild", "1": "moderate", "2": "severe", "3": "severe"}

random.seed(42)


def read_labels():
    labels = {}
    for name in ["NNEW_test_0.txt", "NNEW_trainval_0.txt"]:
        with open(os.path.join(DATA_FOLDER, "Classification", name)) as file:
            for line in file:
                file_name, level, lesions = line.split()
                labels[file_name] = (level, lesions)
    return labels


def is_usable(file_name, level):
    level_in_name = file_name.split("_")[0].replace("levle", "")
    if level_in_name != level:
        return False
    with Image.open(os.path.join(DATA_FOLDER, PHOTO_FOLDER, file_name)) as image:
        width, height = image.size
    return width >= 512 and height >= 512


def pick_acne_photos(labels):
    rows = []
    for level in ["0", "1", "2", "3"]:
        usable = []
        for file_name in sorted(labels):
            if labels[file_name][0] == level and is_usable(file_name, level):
                usable.append(file_name)
        print("Level", level, "usable photos:", len(usable))
        for file_name in random.sample(usable, PHOTOS_PER_LEVEL):
            rows.append({
                "folder": PHOTO_FOLDER, "file": file_name, "set": "acne", "run": 1,
                "true_level": level, "lesions": labels[file_name][1],
                "expected": LEVEL_TO_APP[level],
            })
    return rows


def make_controls(acne_rows):
    os.makedirs(os.path.join(DATA_FOLDER, CONTROL_FOLDER), exist_ok=True)
    rows = []

    colours = [(128, 128, 128), (255, 255, 255), (20, 20, 20), (224, 172, 140), (180, 40, 40)]
    for number, colour in enumerate(colours):
        rows.append(save_control(Image.new("RGB", (800, 800), colour), "plain_" + str(number) + ".jpg"))

    for number in range(5):
        noise = Image.effect_noise((800, 800), 40 + number * 20).convert("RGB")
        rows.append(save_control(noise, "noise_" + str(number) + ".jpg"))

    for number, row in enumerate(random.sample(acne_rows, 10)):
        with Image.open(os.path.join(DATA_FOLDER, row["folder"], row["file"])) as image:
            width, height = image.size
            patch = image.crop((width // 2 - 300, height // 2 - 300, width // 2 + 300, height // 2 + 300))
            rows.append(save_control(patch, "skin_patch_" + str(number) + ".jpg"))

    return rows


def save_control(image, file_name):
    image.save(os.path.join(DATA_FOLDER, CONTROL_FOLDER, file_name), "JPEG", quality=90)
    return {"folder": CONTROL_FOLDER, "file": file_name, "set": "control", "run": 1,
            "true_level": "", "lesions": "", "expected": "no face"}


def pick_repeats(acne_rows):
    rows = []
    for row in random.sample(acne_rows, REPEAT_PHOTOS):
        for run in [2, 3]:
            repeat = dict(row)
            repeat["set"] = "repeat"
            repeat["run"] = run
            rows.append(repeat)
    return rows


def main():
    labels = read_labels()
    acne_rows = pick_acne_photos(labels)
    rows = acne_rows + make_controls(acne_rows) + pick_repeats(acne_rows)

    for number, row in enumerate(rows, start=1):
        row["id"] = number

    columns = ["id", "folder", "file", "set", "run", "true_level", "lesions", "expected"]
    with open(SAMPLE_FILE, "w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)

    print("Saved", len(rows), "rows to", SAMPLE_FILE)


if __name__ == "__main__":
    main()