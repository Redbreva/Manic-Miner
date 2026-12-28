# Manic Miner on the web

The Mac game, running in a browser: both pictures and sound sets, all twenty caverns, the demo, and keys or controller. The rules,
screens, drawing and sound are the Mac game's own source, compiled to WebAssembly and drawn on a 2D canvas. The download is about
5 MB, most of it the Hi-Res artwork.

```zsh
./web.sh build                      # puts the site in ~/Developer/Builds/Manic-Miner-Web/site
./web.sh serve                      # plays it on this Mac
./web.sh test <pictures folder>     # plays it in a hidden, silent copy of Chrome
```

The tools and the page are shared by all the games and are in [BBCGameKit](https://github.com/Redbreva/BBCGameKit/tree/main/Web),
which must be cloned to `~/Developer/BBCGameKit` first. Its README says what else is needed, how to put the site on a web server, and
how the web version differs from the Mac's.

| File | What |
|---|---|
| `game.sh` | The game's name, files, lettering and port, for the shared tools, and which parts of `main.swift` to use |
| `look.js` | How the sound is played |
| `Join.swift` | Joins the game to the page: what `main.swift`'s window does on the Mac, and what the tests ask |
| `test.mjs` | What the shared test needs to know about the game |

Two things are different here. The game pauses when the page loses the keyboard. And the number keys are the game's own while you play,
as they are on the Mac, but `F1` to `F10` at any other time, for keyboards and browsers that keep those for themselves.

`Join.swift` can also run the key scripts in `Tests/TraceScripts` in the browser (`test_trace` and `test_script`). Every frame's
state, drawing and pictures come out the same as on the Mac. So does the sound, but for the odd sample that differs by one step in 32,768.
