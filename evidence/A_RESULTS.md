# A runtime evidence

Command: `uv run pytest -q` — 28 passed.

| Run | Outcome | t (ms) | Blockers | Normalized SHA256 |
| --- | --- | ---: | ---: | --- |
| b00-nearest | completed | 55000 | 3 | `9ad65f1a2f169cc7c1baade217af97a0f64030cb4081da8fc1c8016ff8cd3ec7` |
| b00-emptiest | completed | 67000 | 3 | `99d44af98a4986bd1298327dbf90bb8ae25569aa6d2b6acfd0baf98acf02641b` |
| partial-mid-raise | censored | 3500 | 0 | `ff53b13edacdfbca37e8db6fd5ed90390908085542730a78b9e3ee569c963a4a` |
| infeasible-f2 | infeasible | 29000 | 2 | `1798410cb7378de06d507ab1b04aa1101d16ee3b4d7a5fa7548dbe0ff5622f77` |

## b00-nearest ledger

`{'empty_xy': 7000, 'loaded_xy': 8000, 'empty_vertical': 14000, 'loaded_vertical': 18000, 'grip_release': 8000}`

| seq | t ms | phase | bin | destination | cargo after | WS after |
| ---: | ---: | --- | --- | --- | --- | --- |
| 2 | 1000 | MoveXY | B03 | None | None | None |
| 6 | 2000 | LowerEmptyGripper | B03 | S4 | None | None |
| 8 | 3000 | Grip | B03 | S4 | B03 | None |
| 10 | 4000 | RaiseLoaded | B03 | S4 | B03 | None |
| 12 | 5000 | MoveXY | B03 | S4 | B03 | None |
| 14 | 6000 | MoveXY | B03 | S4 | B03 | None |
| 16 | 7000 | LowerLoaded | B03 | S4 | B03 | None |
| 18 | 8000 | Release | B03 | S4 | None | None |
| 20 | 9000 | RetractEmptyGripper | B03 | S4 | None | None |
| 22 | 10000 | MoveXY | B02 | None | None | None |
| 24 | 11000 | MoveXY | B02 | None | None | None |
| 28 | 13000 | LowerEmptyGripper | B02 | S6 | None | None |
| 30 | 14000 | Grip | B02 | S6 | B02 | None |
| 32 | 16000 | RaiseLoaded | B02 | S6 | B02 | None |
| 34 | 17000 | MoveXY | B02 | S6 | B02 | None |
| 36 | 18000 | MoveXY | B02 | S6 | B02 | None |
| 38 | 20000 | LowerLoaded | B02 | S6 | B02 | None |
| 40 | 21000 | Release | B02 | S6 | None | None |
| 42 | 23000 | RetractEmptyGripper | B02 | S6 | None | None |
| 44 | 24000 | MoveXY | B01 | None | None | None |
| 46 | 25000 | MoveXY | B01 | None | None | None |
| 50 | 28000 | LowerEmptyGripper | B01 | S6 | None | None |
| 52 | 29000 | Grip | B01 | S6 | B01 | None |
| 54 | 32000 | RaiseLoaded | B01 | S6 | B01 | None |
| 56 | 33000 | MoveXY | B01 | S6 | B01 | None |
| 58 | 34000 | MoveXY | B01 | S6 | B01 | None |
| 60 | 35000 | LowerLoaded | B01 | S6 | B01 | None |
| 62 | 36000 | Release | B01 | S6 | None | None |
| 64 | 37000 | RetractEmptyGripper | B01 | S6 | None | None |
| 66 | 38000 | MoveXY | B00 | W0 | None | None |
| 68 | 39000 | MoveXY | B00 | W0 | None | None |
| 71 | 43000 | LowerEmptyGripper | B00 | W0 | None | None |
| 73 | 44000 | Grip | B00 | W0 | B00 | None |
| 75 | 48000 | RaiseLoaded | B00 | W0 | B00 | None |
| 77 | 49000 | MoveXY | B00 | W0 | B00 | None |
| 79 | 50000 | MoveXY | B00 | W0 | B00 | None |
| 81 | 54000 | LowerLoaded | B00 | W0 | B00 | None |
| 83 | 55000 | Release | B00 | W0 | None | B00 |

## b00-emptiest ledger

`{'empty_xy': 10000, 'loaded_xy': 11000, 'empty_vertical': 17000, 'loaded_vertical': 21000, 'grip_release': 8000}`

| seq | t ms | phase | bin | destination | cargo after | WS after |
| ---: | ---: | --- | --- | --- | --- | --- |
| 2 | 1000 | MoveXY | B03 | None | None | None |
| 6 | 2000 | LowerEmptyGripper | B03 | S8 | None | None |
| 8 | 3000 | Grip | B03 | S8 | B03 | None |
| 10 | 4000 | RaiseLoaded | B03 | S8 | B03 | None |
| 12 | 5000 | MoveXY | B03 | S8 | B03 | None |
| 14 | 6000 | MoveXY | B03 | S8 | B03 | None |
| 16 | 7000 | MoveXY | B03 | S8 | B03 | None |
| 18 | 8000 | MoveXY | B03 | S8 | B03 | None |
| 20 | 11000 | LowerLoaded | B03 | S8 | B03 | None |
| 22 | 12000 | Release | B03 | S8 | None | None |
| 24 | 15000 | RetractEmptyGripper | B03 | S8 | None | None |
| 26 | 16000 | MoveXY | B02 | None | None | None |
| 28 | 17000 | MoveXY | B02 | None | None | None |
| 30 | 18000 | MoveXY | B02 | None | None | None |
| 32 | 19000 | MoveXY | B02 | None | None | None |
| 36 | 21000 | LowerEmptyGripper | B02 | S6 | None | None |
| 38 | 22000 | Grip | B02 | S6 | B02 | None |
| 40 | 24000 | RaiseLoaded | B02 | S6 | B02 | None |
| 42 | 25000 | MoveXY | B02 | S6 | B02 | None |
| 44 | 26000 | MoveXY | B02 | S6 | B02 | None |
| 46 | 28000 | LowerLoaded | B02 | S6 | B02 | None |
| 48 | 29000 | Release | B02 | S6 | None | None |
| 50 | 31000 | RetractEmptyGripper | B02 | S6 | None | None |
| 52 | 32000 | MoveXY | B01 | None | None | None |
| 54 | 33000 | MoveXY | B01 | None | None | None |
| 58 | 36000 | LowerEmptyGripper | B01 | S7 | None | None |
| 60 | 37000 | Grip | B01 | S7 | B01 | None |
| 62 | 40000 | RaiseLoaded | B01 | S7 | B01 | None |
| 64 | 41000 | MoveXY | B01 | S7 | B01 | None |
| 66 | 42000 | MoveXY | B01 | S7 | B01 | None |
| 68 | 43000 | MoveXY | B01 | S7 | B01 | None |
| 70 | 45000 | LowerLoaded | B01 | S7 | B01 | None |
| 72 | 46000 | Release | B01 | S7 | None | None |
| 74 | 48000 | RetractEmptyGripper | B01 | S7 | None | None |
| 76 | 49000 | MoveXY | B00 | W0 | None | None |
| 78 | 50000 | MoveXY | B00 | W0 | None | None |
| 80 | 51000 | MoveXY | B00 | W0 | None | None |
| 83 | 55000 | LowerEmptyGripper | B00 | W0 | None | None |
| 85 | 56000 | Grip | B00 | W0 | B00 | None |
| 87 | 60000 | RaiseLoaded | B00 | W0 | B00 | None |
| 89 | 61000 | MoveXY | B00 | W0 | B00 | None |
| 91 | 62000 | MoveXY | B00 | W0 | B00 | None |
| 93 | 66000 | LowerLoaded | B00 | W0 | B00 | None |
| 95 | 67000 | Release | B00 | W0 | None | B00 |
