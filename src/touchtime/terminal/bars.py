"""Three progress bars, one per step, so you can see that it did not freeze.

A minute of video has to pass all three. Finding the ball is the slow part, the other two just
wait for it, so do not worry when they stand at zero for a while.
"""

from tqdm import tqdm

from touchtime.recording import STEPS, Step
from touchtime.terminal.summary import live_stats
from touchtime.detection.touches import Touch

LABELS: dict[Step, str] = {
    "ball": "finding the ball",
    "flights": "tracing its flights",
    "touches": "timing the touches",
}

# So that all three bars start in the same column
LABEL_WIDTH = max(len(label) for label in LABELS.values())
BAR_WIDTH = 12

INTRO = """Looking for ball touches in {length} of video, the first ones need a few minutes.
Every line is one touch: when it happened, how long it lasted, and the range
that should hold the real time in 95% of cases.
"""


class Bars:
    # 1/3 finding the ball    |████        | 12:30 / 39:24, 18:45 left
    # 2/3 tracing its flights |███         | 10:00 / 39:24
    # 3/3 timing the touches  |███         | 10:00 / 39:24  123 touches, avg 31 ms
    def __init__(self, length: float) -> None:
        self.length = length
        self.stats = ""
        self.bars = {}
        print(INTRO.format(length = clock(length)))

        for i, step in enumerate(STEPS):
            label = f"{i + 1}/{len(STEPS)} {LABELS[step]:<{LABEL_WIDTH}}"
            time_left = ", {remaining} left" if i == 0 else ""

            # tqdm fills in whatever is still in {} here
            looks = f"{label} |{{bar:{BAR_WIDTH}}}| {{desc}}{time_left}"

            self.bars[step] = tqdm(
                desc = f"{clock(0)} / {clock(length)}",
                total = length,
                position = i,
                bar_format = looks,
                leave = False,
                # None hides the bar when nobody is looking, for example in a pipe
                disable = None,
            )

    def move(self, step: Step, seconds: float) -> None:
        bar = self.bars[step]
        text = f"{clock(bar.n + seconds)} / {clock(self.length)}"
        if step == "touches":
            text += self.stats
        bar.set_description_str(text, refresh = False)
        bar.update(seconds)

    def show(self, line: str, touches: list[Touch]) -> None:
        # prints above the bars
        tqdm.write(line)
        self.stats = f"  {live_stats(touches)}"
        self.move("touches", 0)

    def close(self) -> None:
        # from the bottom up, otherwise they jump into each other's place
        for bar in reversed(self.bars.values()):
            bar.close()


def clock(seconds: float) -> str:
    minutes, seconds = divmod(round(seconds), 60)
    return f"{minutes:02d}:{seconds:02d}"
