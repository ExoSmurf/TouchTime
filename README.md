# TouchTime

Measures how long the ball is touched in a volleyball video from a single static camera.

```
uv sync
uv run touchtime match.mp4
```

| Option | |
|---|---|
| `--start 423 --end 434` | only this part, in seconds |
| `-o touches.tsv` | also save a table, hidden touches have `null` instead of a duration |
| `--fresh` | ignore the save file and start over |

Stopped halfway? Run the same command again and it continues. Progress lives next to the video, in `match.touchtime.json`.

## What you see

While it runs:

```
07:08.838   18 ms  (range 0-30)
07:10.205  unknown (ball hidden)
07:11.578   40 ms  (range 28-52)
1/3 finding the ball    |████        | 14:50 / 39:24, 12:10 left
2/3 tracing its flights |███         | 10:00 / 39:24
3/3 timing the touches  |███         | 10:00 / 39:24  183 touches, avg 27 ms
```

Every line on top is one touch:

| | |
|---|---|
| `07:11.578` | when it happened in the video |
| `40 ms` | how long the ball was touched |
| `range 28-52` | the real time should be somewhere in here, in 95% of cases |
| `unknown (ball hidden)` | there was a touch, but somebody stood in front of the ball |

The bars show how much of the video went through each step. The video is cut into pieces of about a minute,
and a piece has to finish step 1 before it moves on. So bars 2 and 3 stand at zero for the first few minutes, then jump.

At the end:

```
touches: 3, measured: 2, hidden: 1
measured: 58 ms, average: 29 ms
with hidden: 87 ms +/- 42 ms
ignored: 2, probably the floor, a shoe or dribbling
```

The third line counts every hidden touch as an average one. That is a guess, so the `+/-` gets bigger.

## How it works

1. Find yellow blobs that move in front of the empty court.
2. Join them into flights that fall with gravity. Shoes and hands rarely do.
3. Where one flight turns into another, the ball was touched.
4. The rounder that turn, the longer the touch.
5. A small random forest decides if it was a player or just the floor, a shoe or dribbling.

## Limits

- The camera must not move and the ball must be yellow. 60 fps or more is best.
- Durations are likely too short for now, so trust the range more than the number.
- Bounces off the floor and dribbling before a serve are ignored, but some of them still slip through,
  mostly with a camera angle the program has not seen before.
