# Fonts

Both fonts are licensed under the SIL Open Font License 1.1 (see the `OFL-*.txt` files here),
which allows bundling them unmodified as long as the licence text travels with them.

| File | Used for | Source |
|---|---|---|
| `LilitaOne-Regular.ttf` | headings, buttons, the score | https://github.com/google/fonts/tree/main/ofl/lilitaone |
| `VarelaRound-Regular.ttf` | body text, hints | https://github.com/google/fonts/tree/main/ofl/varelaround |

They are loaded from here (relative to the code) by `snake/ui.py`. They are bundled because
a web build has no system fonts to fall back on.
