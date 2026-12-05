import csv
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import HTTPException
from PIL import Image

from services import claude_service, nvidia_service
from services.advice_service import needs_dermatologist
from services.photo_service import prepare_photo

DATA_FOLDER = os.path.join(os.path.dirname(__file__), "..", "..", "..", "skinsense dataset")
SAMPLE_FILE = os.path.join(DATA_FOLDER, "sample.csv")
RESULTS_FILE = os.path.join(DATA_FOLDER, "results.csv")

AI_SERVICES = {"claude": claude_service, "nvidia": nvidia_service}
WAIT_SECONDS = 5

COLUMNS = ["id", "file", "set", "run", "true_level", "expected", "ai", "model", "status", "message",
           "seconds", "face_found", "acne", "hyperpigmentation", "dark_circles", "texture",
           "skin_health_score", "needs_dermatologist", "summary"]


def already_done():
    done = set()
    if os.path.exists(RESULTS_FILE):
        with open(RESULTS_FILE, newline="", encoding="utf-8") as file:
            for row in csv.DictReader(file):
                if row["status"] in ["200", "400"]:
                    done.add((row["id"], row["ai"]))
    return done


def ask_one(ai_name, service, row, image_data):
    output = {"id": row["id"], "file": row["file"], "set": row["set"], "run": row["run"],
              "true_level": row["true_level"], "expected": row["expected"],
              "ai": ai_name, "model": service.MODEL}
    start = time.time()
    try:
        result = service.ask_ai(image_data)
        output.update(result)
        output["status"] = 200
        output["needs_dermatologist"] = needs_dermatologist(result)
    except HTTPException as error:
        output["status"] = error.status_code
        output["message"] = error.detail
    output["seconds"] = round(time.time() - start, 1)
    return output


def main():
    with open(SAMPLE_FILE, newline="") as file:
        sample = list(csv.DictReader(file))

    done = already_done()
    is_new_file = not os.path.exists(RESULTS_FILE)

    with open(RESULTS_FILE, "a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=COLUMNS)
        if is_new_file:
            writer.writeheader()

        for row in sample:
            with Image.open(os.path.join(DATA_FOLDER, row["folder"], row["file"])) as image:
                image_data = prepare_photo(image)

            for ai_name, service in AI_SERVICES.items():
                if (row["id"], ai_name) in done:
                    continue
                output = ask_one(ai_name, service, row, image_data)
                writer.writerow(output)
                file.flush()
                print(row["id"], row["file"], ai_name, output["status"], output.get("acne", ""), output["seconds"], "s")
                time.sleep(WAIT_SECONDS)

    print("Finished. Results are in", RESULTS_FILE)


if __name__ == "__main__":
    main()