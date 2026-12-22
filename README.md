# TouchTime

Measures how long the ball is touched in a volleyball video from a single static camera.

```
uv sync
uv run touchtime match.mp4
```

```
07:08.838   18 ms  (range 0-30)
07:10.205  unknown (ball hidden)
07:11.578   40 ms  (range 28-52)
touches: 3, measured: 2, hidden: 1
measured: 58 ms, average: 29 ms
with hidden: 87 ms +/- 42 ms
```

| Option | |
|---|---|
| `--start 423 --end 434` | only this part, in seconds |
| `-o touches.csv` | also save to CSV |

## How it works

1. Find yellow blobs that move in front of the empty court.
2. Join them into flights that fall with gravity. Shoes and hands rarely do.
3. Where one flight turns into another, the ball was touched.
4. The rounder that turn, the longer the touch.

Hidden touches count as average ones in the last line, which is what makes its `+/-` bigger.

## Limits

- The camera must not move and the ball must be yellow. 60 fps or more is best.
- Durations are likely too short for now, so trust the range more than the number.
- Bounces off the floor and the net are counted as touches too.
