# Redis leaderboard lab · Arena Season 12

[Animated course and command practice](dist/leaderboards/index.html) · [Design notes](01_README.md)

Work through one 15-player leaderboard. Load it, predict a few replies, and then make a match result change Ana’s position. The last slide has an in-browser simulator. To run the commands below, open `redis-cli` against a Redis **6.2+** instance you use for practice. Use an unused `arena:s12:global` key so the initial counts match the exercise.

| Step | What you will use |
| --- | --- |
| [1. Load the scoreboard](#1-load-the-scoreboard) | `ZADD`, `ZSCORE`, `ZCARD` |
| [2. Read from either end](#2-read-from-either-end) | `ZRANK`, `ZREVRANK` |
| [3. Read players around a rank](#3-read-players-around-a-rank) | `ZRANGE … REV WITHSCORES`, `ZCOUNT` |
| [4. Apply one match award](#4-apply-one-match-award) | `ZINCRBY` |
| [5. Change the tie rule](#5-change-the-tie-rule) | `ZADD` with a composite score |

## 1. Load the scoreboard

```redis
ZADD arena:s12:global 10120 kai 9940 mira 9850 ben 9800 jo 9750 ana 9700 len 9670 bea 9610 nia 9550 ivo 9515 sam 9490 rei 9450 dev 9400 lux 9320 zoe 9300 max
ZSCORE arena:s12:global ana
ZCARD arena:s12:global
```

The replies are **15**, **9750**, and **15**. `ZADD` takes pairs of `score member`, and Redis orders the members by score. Its default integer reply is the number of *new* members. Applying the same load again replaces the listed scores and returns **0** because all 15 members already exist. `ZSCORE` returns nil for an unknown member. [ZADD](https://redis.io/docs/latest/commands/zadd/), [ZSCORE](https://redis.io/docs/latest/commands/zscore/), [ZCARD](https://redis.io/docs/latest/commands/zcard/).

| Rank | Player ID | Points | Region |
| ---: | --- | ---: | --- |
| 1 | kai | 10,120 | NA |
| 2 | mira | 9,940 | EU |
| 3 | ben | 9,850 | EU |
| 4 | jo | 9,800 | EU |
| 5 | ana | 9,750 | EU |
| 6 | len | 9,700 | NA |
| 7 | bea | 9,670 | APAC |
| 8 | nia | 9,610 | EU |
| 9 | ivo | 9,550 | NA |
| 10 | sam | 9,515 | EU |
| 11 | rei | 9,490 | APAC |
| 12 | dev | 9,450 | EU |
| 13 | lux | 9,400 | NA |
| 14 | zoe | 9,320 | APAC |
| 15 | max | 9,300 | EU |

Redis stores each member ID and score. Region is shown here to explain how the game projects the same awards into separate boards.

## 2. Read from either end

```redis
ZRANK arena:s12:global ana
ZREVRANK arena:s12:global ana
```

`ZRANK` returns **10** from the low-score end. `ZREVRANK` returns **4** from the high-score end. Add **1** to the latter to show **#5** on the page. Both return nil for an unranked member. [ZRANK](https://redis.io/docs/latest/commands/zrank/), [ZREVRANK](https://redis.io/docs/latest/commands/zrevrank/).

**Try it.** Predict both indices for Kai. Since Kai leads the board, the answers are **14** and **0**.

## 3. Read players around a rank

```redis
ZRANGE arena:s12:global 0 2 REV WITHSCORES
ZREVRANK arena:s12:global nia
ZRANGE arena:s12:global 2 12 REV WITHSCORES
ZCOUNT arena:s12:global 9800 10000
```

- The podium contains `kai 10120`, `mira 9940`, and `ben 9850`. Use **0..99** for a top 100 request.
- Nia’s reverse index is **7**. The window **2..12** starts at Ben and ends at Lux. It contains **11** entries because both ends are inclusive and Nia is included.
- The inclusive score band **9,800..10,000** contains **3** players before Ana’s match. `ZCOUNT` counts by score, whereas the default `ZRANGE` used here slices by rank.

For any player with reverse index `r`, use `max(0, r - 5)` through `r + 5`. Redis clips the tail automatically. A negative index counts from the end of the sorted set. [ZRANGE](https://redis.io/docs/latest/commands/zrange/), [ZCOUNT](https://redis.io/docs/latest/commands/zcount/).

## 4. Apply one match award

Predict what happens to Ana’s score, reverse index, and the number of players in the score band.

```redis
ZINCRBY arena:s12:global 100 ana
ZSCORE arena:s12:global ana
ZREVRANK arena:s12:global ana
ZCOUNT arena:s12:global 9800 10000
```

The expected replies are **9850**, **9850**, **3**, and **4**. Ana passes Jo and matches Ben’s total. Redis breaks an equal raw score lexicographically by member ID. For a descending read, `ben` comes before `ana` in this example.

Every `ZINCRBY` call increments the number again, so add the points just once here. In the production design, save and deduplicate match `m-482`, then project the versioned total to the regional and global boards. [ZINCRBY](https://redis.io/docs/latest/commands/zincrby/).

## 5. Change the tie rule

Use a separate two-player key. First observe the default tie. Then run an alternate match history where Ana reached **9,850** at tick **120,000** and Ben reached it at **138,000**. The earlier tick gets the larger low digits. The `ZADD` reply after overwriting both members is **0** because both members already exist.

```redis
ZADD arena:s12:tie 9850 ana 9850 ben
ZRANGE arena:s12:tie 0 1 REV WITHSCORES
ZADD arena:s12:tie 98509999879999 ana 98509999861999 ben
ZRANGE arena:s12:tie 0 1 REV WITHSCORES
```

| Read | Order |
| --- | --- |
| Plain scores | Ben, Ana |
| Packed scores with Ana’s earlier tick | Ana, Ben |

Use a new absolute packed score per confirmed award. Decode the visible points with integer floor division by **10,000,000,000**. That keeps the public score at **9,850** for both players. [Packing formula and precision limit](01_README.md#7-break-ties-by-time).
