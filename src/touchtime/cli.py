"""The part you actually type. Video in, touches out, CSV if you ask nicely with -o.

Lowkey still WIP, it will change the most
"""

import argparse
import csv
from pathlib import Path

from touchtime.recording import touches_in_recording
from touchtime.summary import summary
from touchtime.touches import Touch
from touchtime.video import duration

COLUMNS = ("time_s", "duration_ms", "low_ms", "high_ms", "x", "y")


def main() -> None:
    args = parse_arguments()
    end = duration(args.video) if args.end is None else args.end

    touches = []
    for touch in touches_in_recording(args.video, args.start, end):
        print(describe(touch), flush = True)
        touches.append(touch)
    print(summary(touches))

    if args.output:
        write_csv(touches, args.output)
        print(f"CSV -> {args.output}")


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description = "Measures ball contact time in a volleyball video.")
    parser.add_argument("video", help = "recording from a static camera")
    parser.add_argument("--start", type = float, default = 0.0, help = "start in seconds")
    parser.add_argument("--end", type = float, help = "end in seconds (default: end of the recording)")
    parser.add_argument("-o", "--output", type = Path, help = "save the touches to a CSV file")
    return parser.parse_args()


def describe(touch: Touch) -> str:
    minutes, seconds = divmod(touch.t, 60)
    moment = f"{minutes:02.0f}:{seconds:06.3f}"
    contact = touch.contact
    if contact is None:
        return f"{moment}  unknown (ball hidden)"
    return f"{moment}  {contact.duration_ms:3.0f} ms  (range {contact.low_ms:.0f}-{contact.high_ms:.0f})"


def write_csv(touches: list[Touch], output: Path) -> None:
    with output.open("w", newline = "") as file:
        writer = csv.DictWriter(file, COLUMNS)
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
