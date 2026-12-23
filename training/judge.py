"""Trains the judge on every match with labels and saves its weights into the program.

Label some touches in the GUI, run this from the root of the repo, and the program knows more:
uv run python training/judge.py

The recordings and the labels stay on your disk, only the weights go to the repo.
"""

from pathlib import Path

import joblib
import numpy as np
from baseline import REAL_TOUCHES, close_touch, load_labels, load_touches
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import confusion_matrix
from sklearn.model_selection import LeaveOneGroupOut, cross_val_predict

from touchtime.network.judge import WEIGHTS, features

RECORDINGS = Path("data")
LABELS = Path("notes/etykiety")

TREES = 200
# a leaf with one touch means the tree learned that touch by heart!!
MIN_TOUCHES_IN_LEAF = 2


def main() -> None:
    numbers = []
    is_real = []
    matches = []
    for match, labels in enumerate(sorted(LABELS.glob("*.tsv"))):
        touches = load_touches(RECORDINGS / f"{labels.stem}.touchtime.json")
        for t, kind in load_labels(labels):
            numbers.append(features(close_touch(touches, t)))
            is_real.append(kind in REAL_TOUCHES)
            matches.append(match)

    forest = RandomForestClassifier(
        TREES,
        min_samples_leaf = MIN_TOUCHES_IN_LEAF,
        class_weight = "balanced",
        random_state = 0,
    )

    # how it does on a match it has never seen, rows: mistake / real, columns: what it said
    guesses = cross_val_predict(
        forest, numbers, is_real, groups = matches, cv = LeaveOneGroupOut()
    )
    for match in sorted(set(matches)):
        this_one = np.array(matches) == match
        print(f"match {match + 1}, when it learned only from the others:")
        print(confusion_matrix(np.array(is_real)[this_one], guesses[this_one]))

    # the one in the program learns from everything
    forest.fit(numbers, is_real)
    joblib.dump(forest, WEIGHTS, compress = 9)
    print(f"learned {len(is_real)} touches, {WEIGHTS.stat().st_size / 1000:.0f} kB in {WEIGHTS}")


if __name__ == "__main__":
    main()
