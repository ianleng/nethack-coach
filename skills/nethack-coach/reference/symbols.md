# Map and status-line legend

The game's own help is canonical: press `?`, or `/` then a symbol to ask what
it is. This sheet only covers what a beginner sees most often.

## You and the dungeon

| Symbol | Meaning |
| ------ | ------- |
| `@` | you |
| `d` | dog / little dog / war dog (your pet) |
| `f` | cat / kitten / housecat (your pet) |
| `h j k l` | west, south, north, east (vi keys) |
| `y u b n` | northwest, northeast, southwest, southeast |
| `#` | corridor |
| `.` | room floor |
| `|` `-` | walls |
| `+` | closed door |
| `>` | stairs down |
| `<` | stairs up |
| `_` | altar |
| `{` | fountain |
| `^` | trap |
| `~` | water / moat |

## Items

| Symbol | Meaning |
| ------ | ------- |
| `)` | weapon |
| `(` | tool |
| `[` | armor |
| `!` | potion |
| `?` | scroll |
| `=` | ring |
| `"` | amulet |
| `/` | wand |
| `+` | spellbook |
| `%` | food |
| `$` | gold |
| `*` | gem |

## Common monster letters

`a` ant, `d` dog, `f` cat, `g` gnome, `k` kobold, `o` orc, `r` rodent,
`s` spider, `S` snake, `T` troll, `z` zombie, `D` dragon, `L` lich,
`n` nymph, `N` naga, `&` demon, `@` human.

Letters are reused by many monsters. Do not assume a `d` is friendly just
because your pet is a `d`; look at the message line and the situation.

## Status line

A typical line:

```text
Valkyrie  St:16 Dx:14 Co:16 In:8 Wi:7 Ch:8  Neutral  Dlvl:1 $:0 HP:12(18) Pw:3(3) AC:7  Xp:2/15 T:42
```

- `HP:12(18)` current / maximum hit points.
- `Pw:3(3)` current / maximum power (spell energy).
- `AC:7` armor class; lower is better.
- `Dlvl:1` dungeon depth. In NetHack 5.0's tutorial this is `Tutorial:1`.
- `$:0` gold.
- `Xp:2/15` experience level / points to next level.
- `T:42` turn counter.
- `St Dx Co In Wi Ch` strength, dexterity, constitution, intelligence,
  wisdom, charisma.

## Reading tips

- The line above the status line is the latest message. Read it first.
- `--More--` means the game is waiting for Space or Enter.
- If something is unidentified, describe it by glyph and inventory letter,
  not by its guessed name.
- Color is not available through `get-text`; ask the player to open `i` when
  blessed/cursed status matters.
