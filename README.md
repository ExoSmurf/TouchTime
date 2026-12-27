# TouchTime

Measures how long the ball is touched in a volleyball video. Usually it is less than a blink.

![Height of the ball over 12 seconds. Ten touches are marked and timed, together they take 0.4 seconds](docs/rally_time.svg)

You need one video, a camera that does not move and a yellow ball.

```
uv sync
uv run touchtime match.mp4
```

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
| `range 28-52` | the real time is probably somewhere in here |
| `unknown (ball hidden)` | there was a touch, but somebody stood in front of the ball |
| `150+ ms` | longer than the program can measure, maybe somebody caught the ball |

At the end:

```
touches: 3, measured: 2, hidden: 1
measured: 58 ms, average: 29 ms
with hidden: 87 ms +/- 42 ms
ignored: 2, probably the floor, a shoe or dribbling
```

The third line counts every hidden touch as an average one. That is a guess, so the `+/-` gets bigger.

<details>
<summary>Why do bars 2 and 3 stand still at first?</summary>

The bars show how much of the video went through each step. The video is cut into pieces of about a minute,
and a piece has to finish step 1 before it moves on. So bars 2 and 3 stand at zero for the first few minutes, then jump.

</details>

Stopped halfway? Run the same command again and it continues. Progress lives next to the video, in `match.touchtime.json`.

| Option | |
|---|---|
| `--start 423 --end 434` | only this part, in seconds |
| `-o touches.tsv` | also save a table, hidden touches have `null` instead of a duration |
| `--fresh` | measure this part again, even if it is saved |

## How it works

![The same 12 seconds as the camera saw them: the ball flies, every touch shows how long it was, together 0.39 s](docs/rally.gif)

1. Find yellow blobs that move in front of the empty court.
2. Join them into flights and keep those that fall like a ball.
3. Where one flight turns into another, the ball was touched.
4. The rounder that turn, the longer the touch.
5. A tiny neural network finds the players around the ball.
6. A small random forest decides if it was a player or just the floor, a shoe or dribbling.

### Is it the ball?

Skin and shoes can be yellow enough too. But a volleyball is 21 cm wide, so its size in the picture works like a ruler:
we know how many pixels make a meter, and so how fast a real ball should fall. A hand has other plans:

![Path of the ball follows the curve of gravity, path of a hand stays flat](docs/gravity.svg)

The allowed range is wide, because a ball that flies towards the camera seems to fall at a different speed.
Some shoes get lucky and fit in, and that is one of the reasons for step 6.

### How long was the touch?

This is the main trick. The floor gives the ball back at once, so its path has a sharp corner. Hands hold it
for a moment, so the corner is round:

![Path of the ball near a floor bounce with a sharp corner, and near a set with a round one](docs/corner.svg)

During this set the camera caught the ball four times, so you can really see it turn around in the hands.

<details>
<summary>And where does the number come from?</summary>

We draw the path for every duration from 0 to 150 ms and keep the one that is the closest to what the camera saw.
The range is every duration that fits almost as well.

It assumes that hands push with the same force for the whole touch. Real hands do not, so treat it as a simplification.

</details>

### Was it a player?

People play the ball with their arms, and the floor is next to their shoes. So the forest gets one very useful number:
how high the ball was on the closest player, where 0 is the shoes and 1 is the top of the head. Half of the real touches
were above 0.92, half of the mistakes below 0.07.

It also knows how big the ball was and how it flew before and after. It does not know where in the picture it happened,
because that would only teach it where one camera stood.

## Does it make sense?

"Set" or "floor" is not something the program decides. We watched the clips and labelled them by hand, the program
only measured the time. Sets still came out clearly the longest:

![Durations of 252 touches by kind, the median is 44 ms for sets and 12 to 31 ms for everything else](docs/durations.svg)

The hollow ones are real touches, just shorter than 60 frames per second can show. That is why most medians are
a range. Sets win either way, the order of the rest is too close to call.

One touch alone does not tell you much. 11 of 61 floor bounces were measured at 40 ms or more, so there is no magic
number that says "this was a set".

## How sure are we?

- **Is it a real touch?** We labelled 436 touches from two matches by hand. The forest learned on one match and was
  tested on the other, which has a different camera, and then the other way round. It was right 95% of the time. It lost
  7 of 229 real touches and let through 16 of 207 mistakes. We picked what the forest looks at after seeing these results,
  so a third match may go a bit worse. The one in the program learned on both.
- **Does a round corner mean a longer touch?** We simulated 100 bounces that take no time at all, with the same noise as in
  the video. The longest came out at 32 ms, so a 70 ms set is not just noise.
- **Are the milliseconds right?** We do not know yet. Nobody has compared them with a slow-motion camera. Comparing
  touches with each other is safer than trusting a single number.

## Limits

- The camera must not move and the ball must be yellow. 60 fps or more is best.
- Durations are likely too short for now, so trust the range more than the number.
- Bounces off the floor and dribbling before a serve are ignored, but some of them still slip through.
- The program sees players, but does not know yet who touched the ball or for which team they play.

## Thanks

Players are found by [YOLOX-nano](https://github.com/Megvii-BaseDetection/YOLOX) from Megvii, used under the Apache 2.0
license. A copy of it is [next to the weights](src/touchtime/network/yolox_LICENSE.txt).
