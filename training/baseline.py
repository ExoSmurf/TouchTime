import csv
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import GroupKFold, cross_val_predict

from touchtime.detection.touches import Touch
from touchtime.network.judge import features
from touchtime.save import to_touch

REAL_TOUCHES = ('serve', 'pass', 'set', 'attack', 'block')

TREES = 500
# a leaf with one touch means the tree learned that touch by heart!!
MIN_TOUCHES_IN_LEAF = 2
FOLDS = 5
GROUP_S = 60

def load_touches(path: Path) -> list[Touch]:
    pieces = json.loads(path.read_text())['pieces']

    return [to_touch(row)
            for rows in pieces.values()
            for row in rows]

def load_labels(path: Path) -> list[tuple[float, str]]:
    """ (time, label) for everything we labelled, without the no idea ones """
    with path.open(newline ='') as file:
        rows = list(csv.DictReader(file, delimiter = '\t'))

    return [(float(row['time_s']), row['label'])
            for row in rows
            if row['label'] != 'unsure']

def close_touch(touches: list[Touch], time: float) -> Touch:
    """Returns the touch closest to the given time"""
    return min(touches, key = lambda touch: abs(touch.t - time))

def main() -> None:
    # uv run python training/baseline.py data/match.touchtime.json notes/etykiety/match.tsv
    save, label_file = sys.argv[1:]
    all_touches = load_touches(Path(save))
    labels = load_labels(Path(label_file))

    touches = [close_touch(all_touches, t) for t, _ in labels]
    kinds = np.array([kind for _, kind in labels])

    numbers = np.array([features(touch) for touch in touches])
    is_real = np.isin(kinds, REAL_TOUCHES)

    # touches from the same minute look alike, so they never get split between training and test
    minutes = [int(touch.t // GROUP_S) for touch in touches]

    model = RandomForestClassifier(
        TREES,
        min_samples_leaf = MIN_TOUCHES_IN_LEAF,
        class_weight = 'balanced',
        random_state = 0
    )
    guesses = cross_val_predict(model, numbers, is_real, groups = minutes, cv = GroupKFold(FOLDS))

    print(classification_report(is_real, guesses, target_names = ['mistake', 'real touch']))
    print(confusion_matrix(is_real, guesses, labels = [False, True]))

    print('mistakes we let through: ', Counter(kinds[guesses & ~is_real].tolist()))
    print('real touches we missed: ', Counter(kinds[~guesses & is_real].tolist()))

if __name__ == '__main__':
    main()
