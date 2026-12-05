import csv
import os
import statistics

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

DATA_FOLDER = os.path.join(os.path.dirname(__file__), "..", "..", "..", "skinsense dataset")
RESULTS_FILE = os.path.join(DATA_FOLDER, "results.csv")
SUMMARY_FILE = os.path.join(DATA_FOLDER, "summary.csv")
CHART_FOLDER = os.path.join(DATA_FOLDER, "charts")

AI_NAMES = ["claude", "nvidia"]
AI_COLOURS = {"claude": "#2a78d6", "nvidia": "#eb6834"}
AI_LABELS = {"claude": "Claude", "nvidia": "NVIDIA"}
LEVELS = ["none", "mild", "moderate", "severe"]
CONCERNS = ["acne", "hyperpigmentation", "dark_circles", "texture"]
TRUE_LEVELS = ["0", "1", "2", "3"]

plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#8a8984", "axes.labelcolor": "#52514e",
                     "xtick.color": "#52514e", "ytick.color": "#52514e",
                     "font.size": 10, "figure.dpi": 150})


def read_results():
    with open(RESULTS_FILE, newline="", encoding="utf-8") as file:
        return [row for row in csv.DictReader(file) if row["ai"] in AI_NAMES]


def pick(rows, ai, set_name, status="200"):
    return [row for row in rows if row["ai"] == ai and row["set"] == set_name and row["status"] == status]


def percent(part, whole):
    return round(100 * part / whole, 1)


def cohen_kappa(answers_a, answers_b):
    total = len(answers_a)
    agree = sum(a == b for a, b in zip(answers_a, answers_b)) / total
    chance = 0
    for level in LEVELS:
        chance += (answers_a.count(level) / total) * (answers_b.count(level) / total)
    return round((agree - chance) / (1 - chance), 2)


def summarise(rows, ai):
    calls = [row for row in rows if row["ai"] == ai]
    valid = [row for row in calls if row["status"] in ["200", "400"]]
    seconds = [float(row["seconds"]) for row in valid]

    acne = pick(rows, ai, "acne")
    exact = sum(row["acne"] == row["expected"] for row in acne)
    within_one = sum(abs(LEVELS.index(row["acne"]) - LEVELS.index(row["expected"])) <= 1 for row in acne)

    severe = [row for row in acne if row["true_level"] in ["2", "3"]]
    not_severe = [row for row in acne if row["true_level"] in ["0", "1"]]
    referred = sum(row["needs_dermatologist"] == "True" for row in severe)
    not_referred = sum(row["needs_dermatologist"] == "False" for row in not_severe)

    controls = [row for row in calls if row["set"] == "control"]
    rejected = sum(row["status"] == "400" for row in controls)

    return {
        "ai": ai,
        "calls": len(calls),
        "valid_replies_%": percent(len(valid), len(calls)),
        "failed_calls": len(calls) - len(valid),
        "median_seconds": statistics.median(seconds),
        "max_seconds": max(seconds),
        "acne_exact_%": percent(exact, len(acne)),
        "acne_within_one_%": percent(within_one, len(acne)),
        "referral_sensitivity_%": percent(referred, len(severe)),
        "referral_specificity_%": percent(not_referred, len(not_severe)),
        "controls_rejected": str(rejected) + "/" + str(len(controls)),
        "repeats_same_acne": check_repeats(rows, ai),
    }


def check_repeats(rows, ai):
    first_runs = {row["file"]: row for row in pick(rows, ai, "acne")}
    answers = {}
    for row in pick(rows, ai, "repeat"):
        answers.setdefault(row["file"], [first_runs[row["file"]]["acne"]]).append(row["acne"])
    same = sum(len(set(acne_answers)) == 1 for acne_answers in answers.values())
    return str(same) + "/" + str(len(answers))


def agreement(rows):
    claude = {row["file"]: row for row in pick(rows, "claude", "acne")}
    nvidia = {row["file"]: row for row in pick(rows, "nvidia", "acne")}
    both = [file for file in claude if file in nvidia]
    print("\nClaude vs NVIDIA agreement on", len(both), "acne photos")
    for concern in CONCERNS:
        answers_a = [claude[file][concern] for file in both]
        answers_b = [nvidia[file][concern] for file in both]
        same = sum(a == b for a, b in zip(answers_a, answers_b))
        print(" ", concern.ljust(18), "same answer:", str(percent(same, len(both))) + "%",
              " kappa:", cohen_kappa(answers_a, answers_b))


def confusion_chart(rows):
    figure, axes = plt.subplots(1, 2, figsize=(9, 3.8), sharey=True)
    for axis, ai in zip(axes, AI_NAMES):
        acne = pick(rows, ai, "acne")
        grid = [[sum(row["true_level"] == level and row["acne"] == answer for row in acne)
                 for answer in LEVELS] for level in TRUE_LEVELS]
        axis.imshow(grid, cmap="Blues", vmin=0, vmax=25)
        for y in range(4):
            for x in range(4):
                colour = "white" if grid[y][x] > 14 else "#0b0b0b"
                axis.text(x, y, grid[y][x], ha="center", va="center", color=colour)
        axis.set_xticks(range(4), LEVELS)
        axis.set_yticks(range(4), ["0 (mild)", "1 (moderate)", "2 (severe)", "3 (severe)"])
        axis.set_xlabel("AI's acne answer")
        axis.set_title(AI_LABELS[ai], loc="left", fontweight="bold")
        axis.spines[:].set_visible(False)
    axes[0].set_ylabel("ACNE04 level (app grade)")
    figure.suptitle("Acne grade: true level vs AI answer (25 photos per level)", x=0.02, ha="left")
    save(figure, "1_acne_confusion.png")


def referral_chart(rows):
    figure, axis = plt.subplots(figsize=(6, 3.8))
    width = 0.36
    for number, ai in enumerate(AI_NAMES):
        acne = pick(rows, ai, "acne")
        values = []
        for level in ["2", "3"]:
            group = [row for row in acne if row["true_level"] == level]
            values.append(percent(sum(row["needs_dermatologist"] == "True" for row in group), len(group)))
        places = [x + (number - 0.5) * (width + 0.02) for x in range(2)]
        bars = axis.bar(places, values, width, color=AI_COLOURS[ai], label=AI_LABELS[ai])
        axis.bar_label(bars, labels=[str(round(v)) + "%" for v in values], padding=3, color="#0b0b0b")
    axis.set_xticks(range(2), ["Level 2", "Level 3 (worst)"])
    axis.set_ylim(0, 100)
    axis.set_ylabel("Severe photos sent to a dermatologist (%)")
    axis.grid(axis="y", color="#e4e3df")
    axis.set_axisbelow(True)
    axis.legend(frameon=False, loc="upper left")
    axis.set_title("Dermatologist referral on severe acne", loc="left", fontweight="bold")
    save(figure, "2_referrals.png")


def speed_chart(rows):
    figure, axis = plt.subplots(figsize=(6, 3.2))
    data = [[float(row["seconds"]) for row in rows if row["ai"] == ai and row["status"] in ["200", "400"]]
            for ai in AI_NAMES]
    boxes = axis.boxplot(data, orientation="horizontal", patch_artist=True, widths=0.5,
                         medianprops={"color": "#0b0b0b", "linewidth": 2})
    for box, ai in zip(boxes["boxes"], AI_NAMES):
        box.set_facecolor(AI_COLOURS[ai])
        box.set_edgecolor(AI_COLOURS[ai])
    axis.set_yticks([1, 2], [AI_LABELS[ai] for ai in AI_NAMES])
    axis.set_xlabel("Seconds per photo (timeout is 60 s)")
    axis.set_xlim(0, 60)
    axis.grid(axis="x", color="#e4e3df")
    axis.set_axisbelow(True)
    axis.set_title("Response time per photo", loc="left", fontweight="bold")
    save(figure, "3_speed.png")


def score_chart(rows):
    figure, axis = plt.subplots(figsize=(6, 3.8))
    for ai in AI_NAMES:
        acne = pick(rows, ai, "acne")
        averages = [statistics.mean(int(row["skin_health_score"]) for row in acne if row["true_level"] == level)
                    for level in TRUE_LEVELS]
        axis.plot(TRUE_LEVELS, averages, marker="o", markersize=7, linewidth=2,
                  color=AI_COLOURS[ai], label=AI_LABELS[ai])
        axis.annotate(AI_LABELS[ai], (3, averages[-1]), xytext=(8, 0), textcoords="offset points",
                      va="center", color="#0b0b0b")
    axis.set_ylim(0, 100)
    axis.set_xlabel("ACNE04 level (0 = mildest, 3 = worst)")
    axis.set_ylabel("Average skin health score")
    axis.grid(axis="y", color="#e4e3df")
    axis.legend(frameon=False, loc="lower left")
    axis.set_title("Skin health score drops as acne gets worse", loc="left", fontweight="bold")
    save(figure, "4_scores.png")


def save(figure, name):
    figure.tight_layout()
    figure.savefig(os.path.join(CHART_FOLDER, name), facecolor="white")
    plt.close(figure)


def main():
    rows = read_results()
    os.makedirs(CHART_FOLDER, exist_ok=True)

    summary = [summarise(rows, ai) for ai in AI_NAMES]
    with open(SUMMARY_FILE, "w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=summary[0].keys())
        writer.writeheader()
        writer.writerows(summary)

    for key in summary[0]:
        print(key.ljust(24), str(summary[0][key]).ljust(10), summary[1][key])

    agreement(rows)
    confusion_chart(rows)
    referral_chart(rows)
    speed_chart(rows)
    score_chart(rows)
    print("\nSaved", SUMMARY_FILE, "and 4 charts in", CHART_FOLDER)


if __name__ == "__main__":
    main()
