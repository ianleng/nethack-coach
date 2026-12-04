# Death post-mortem template

Keep it to three bullets. The goal is one lesson the player can use next run.

1. **Direct cause** — what actually reduced HP to zero (monster, trap, hunger,
   poison, drowning, rock, etc.).
2. **Decision that made it likely** — the earlier choice that put the player
   in that position (kept fighting at low HP, opened an unknown door, quaffed
   an unknown potion, carried too much, went downstairs without food).
3. **Next-time check** — one concrete rule to apply in the next run.

Then add a row to `~/.nethack-coach/progress.md`:

| date | character | depth | cause | lesson |
| ---- | --------- | ----- | ----- | ------ |
|      |           |       |       |        |

Do not blame randomness when a decision was available. Do not invent details
that are not on the death screen; if the cause is unclear, say so and list the
two most likely causes.
