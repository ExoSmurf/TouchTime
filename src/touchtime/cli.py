"""The part you actually type. Video in, touches out, a TSV table if you ask nicely with -o.

Lowkey still WIP, it will change the most
"""

import argparse
import csv
from pathlib import Path

from touchtime.detection.touches import Touch
from touchtime.network.judge import Judge
from touchtime.recording import touches_in_recording
from touchtime.save import SaveFile
from touchtime.terminal.bars import Bars
from touchtime.terminal.summary import summary
from touchtime.video import duration

COLUMNS = ("time_s", "duration_ms", "low_ms", "high_ms", "x", "y")


def main() -> None:
    args = parse_arguments()
    save = SaveFile(args.video)
    if args.fresh:
        save.forget(args.start, args.end)

    touches: list[Touch] = []
    mistakes: list[Touch] = []
    try:
        watch(args, touches, mistakes, save)
    except KeyboardInterrupt:
        print("stopped early, run the same command again to continue")

    print(summary(touches))
    print(f"ignored: {len(mistakes)}, probably the floor, a shoe or dribbling")

    if args.output:
        write_tsv(touches, args.output)
        print(f"saved to {args.output}")


def watch(
    args: argparse.Namespace, touches: list[Touch], mistakes: list[Touch], save: SaveFile
) -> None:
    # Adds to both lists as it goes, so ctrl + c does not throw away what we already found
    judge = Judge()
    bars = Bars(args.end - args.start)
    try:
        for touch in touches_in_recording(
            args.video, args.start, args.end, bars.move, save
        ):
            if judge.is_real(touch):
                touches.append(touch)
                bars.show(describe(touch), touches)
            else:
                mistakes.append(touch)
    finally:
        bars.close()


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description = "Measures ball contact time in a volleyball video."
    )
    parser.add_argument("video", help = "recording from a static camera")
    parser.add_argument("--start", type = float, default = 0.0, help = "start in seconds")
    parser.add_argument(
        "--end", type = float, help = "end in seconds (default: end of the recording)"
    )
    parser.add_argument("-o", "--output", type = Path, help = "save the touches to a TSV file")
    parser.add_argument(
        "--fresh", action = "store_true", help = "measure this part again, even if it is saved"
    )
    args = parser.parse_args()

    # better to complain now than after 40 minutes
    if not Path(args.video).is_file():
        parser.error(f"there is no file {args.video}")
    length = duration(args.video)
    args.end = length if args.end is None else min(args.end, length)
    if not 0 <= args.start < args.end:
        parser.error(f"--start has to be before --end, and the recording has {length:.0f} s")
    if args.output and not args.output.parent.is_dir():
        parser.error(f"there is no folder {args.output.parent}")
    return args


def describe(touch: Touch) -> str:
    # rounded first, otherwise 59.9997 turns into 00:60.000
    minutes, seconds = divmod(round(touch.t, 3), 60)
    moment = f"{minutes:02.0f}:{seconds:06.3f}"

    contact = touch.contact
    if contact is None:
        return f"{moment}  unknown (ball hidden)"

    possible = f"{contact.low_ms:.0f}-{contact.high_ms:.0f}"
    if contact.is_cut:
        return f"{moment}  {contact.duration_ms:3.0f}+ ms  (range {possible})"
    return f"{moment}  {contact.duration_ms:3.0f} ms  (range {possible})"


def write_tsv(touches: list[Touch], output: Path) -> None:
    # hidden touches have no duration, so they get "null" there
    with output.open("w", newline = "") as file:
        writer = csv.DictWriter(file, COLUMNS, restval = "null", delimiter = "\t")
        writer.writeheader()
        for touch in touches:
            row = {"time_s": f"{touch.t:.3f}", "x": round(touch.x), "y": round(touch.y)}
            if touch.contact:
                row["duration_ms"] = round(touch.contact.duration_ms)
                row["low_ms"] = round(touch.contact.low_ms)
                row["high_ms"] = round(touch.contact.high_ms)
            writer.writerow(row)


if __name__ == "__main__":
    main()
