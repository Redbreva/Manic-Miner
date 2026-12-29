---
title: Manic Miner
subtitle: macOS Native Edition — Version 2.6
cover: ../03_hires_central.png
cover_alt: Central Cavern in Hi-Res mode
palette: 6B5300 A88400 FFF5CC
---

A native macOS recreation of Matthew Smith’s 1983 ZX Spectrum platform game **Manic Miner**, built in Swift with AppKit and AVFoundation — zero external dependencies, and nothing is downloaded.

Guide Miner Willy through the twenty caverns of a lost mine, collecting every flashing item before your air runs out and making for the portal past guardians, poisonous plants, crumbling floors, and conveyor belts. Play in **Hi-Res** with drawn art and softer modern sounds, or switch at any time (**F12**) to the authentic **1983 ZX Spectrum** picture and beeper.

# Background

## The Original Game

*Manic Miner* was written by **Matthew Smith** and published by **Bug-Byte** in 1983, then by his own company, **Software Projects**. It became one of the most iconic ZX Spectrum games, celebrated for its in-game music, surreal cavern names, and pixel-perfect platforming. A sequel, *Jet Set Willy*, followed in 1984.

## This Edition

This macOS Native Edition runs directly on the original game’s cavern layouts, guardians, and tunes, reconstructed with the help of the disassembly by William Humphreys and Simon Brattel. On top of the authentic 1983 experience, it adds **Hi-Res drawn artwork** (with Willy’s smooth eight-step stride and softer modern audio), a **12-key BBC-style function-key strip**, quick cavern selection (**F5** / **F6**), adjustable speed (**F8**), and a life-free retry key (**F9**).

\pagebreak

# Gallery

| ![The title screen, Spectrum picture](../00_spectrum_title.png) | ![The title screen in Hi-Res](../01_hires_title.png) | ![Central Cavern, Spectrum picture](../02_spectrum_central.png) |
|---|---|---|
| ![Central Cavern in Hi-Res](../03_hires_central.png) | ![The Kong Beast, in the demo](../04_hires_kong_demo.png) | ![The Final Barrier](../05_hires_final_barrier.png) |
| ![Skylab Landing Bay](../06_hires_skylab.png) | ![Solar Power Generator](../07_hires_solar.png) | ![Game over](../09_hires_game_over.png) |

# How to Play

The title screen plays the title tune on its piano keyboard and scrolls a message along the bottom. Press **Enter** or **Space** to start a game. If you wait, the demo plays through each cavern; any key other than a function key returns to the title screen.

- **Goal:** Walk into every flashing item in a cavern (**100 points** each). When the last item is collected, the portal starts flashing — reach it to clear the cavern and add your remaining air to your score.
- **Air:** The air bar drains continuously; running out costs a life. In *Solar Power Generator*, the sun’s beam drains your air much faster whenever it touches you.
- **Lives & Extra Lives:** Start with **2 spare lives** and earn an extra life every **10,000 points**. Clear all 20 caverns (ending with *The Final Barrier*) to see Willy’s reward, then loop from the first cavern with your score intact.
- **Moving:** Walk with **←** and **→** and jump with **Space** or **↑**. Hold a direction as you jump to leap that way — once airborne you cannot steer. Dropping too far kills Willy.

## Hazards

- **Guardians** patrol fixed paths; touching one costs a life.
- **Poisonous plants and spikes** stay put and are fatal on contact.
- **Crumbling floors** collapse a little each moment you stand on them — keep walking!
- **Conveyor belts** pull Willy along; jump to escape them.
- **Switches** in the Kong Beast caverns open a wall and drop the Kong through the floor.
- **Eugene** descends to guard the portal in *Eugene’s Lair* once the items are gone.
- **Skylabs** drop from the ceiling in *Skylab Landing Bay* and shatter on impact.

## Quick Tips

- Watch a guardian complete one or two cycles before moving — every path is completely deterministic.
- Plan the order you collect items before leaping; air is tight in later caverns.
- Use **F9** to restart a tricky cavern without losing a life while practising.

# The Screen & Function Keys

The cavern fills most of the picture, with its name, shrinking **air bar**, high score, current score, and spare Willies underneath. Below the picture sits a strip of **twelve red function keys** showing what each does and its current setting; clicking any key does the same as pressing it.

## Function Keys

| Key | What It Does |
|---|---|
| F1 | Start a game from the title screen; return to title during play |
| F2 | Pause or resume |
| F3 | In-game music on / off |
| F4 | All sound on / off |
| F5 | Previous cavern (starts a game if needed) |
| F6 | Next cavern (starts a game if needed) |
| F7 | Cheat mode on / off |
| F8 | Game speed: 1.0×, 1.2×, or 0.8× |
| F9 | Restart current cavern with no life lost |
| F10 | Full screen on / off |
| F11 | Start the demo |
| F12 | Spectrum or Hi-Res picture and sounds |

On a Mac keyboard you may need to hold **fn** for function keys (or macOS may reserve **F11**); clicking the strip’s buttons always works.

# Controls & Game Controllers

*Manic Miner* is played on the keyboard, with a game controller, or by clicking the function-key strip. Letters and digits follow their classic ZX Spectrum layout.

| Action | Keys |
|---|---|
| Walk left | **←**, **Q**, **E**, **T**, **U**, **O**, **5** |
| Walk right | **→**, **W**, **R**, **Y**, **I**, **8** |
| Jump | **Space**, **↑**, **Shift**, **Z**–**M**, **0**, **7** |
| Pause | **A**, **S**, **D**, **F**, **G**, **P** (or **F2**) |
| Music on / off | **H**, **J**, **K**, **L** |
| Back to title screen | **Esc** or **Shift+Space** |
| Start a game | **Enter** or **Space** on the title screen |

## Xbox and PlayStation Controllers

Connect a DualSense or Xbox controller by Bluetooth or USB before or during play; the game uses it as soon as it connects, and the keyboard still works. If the controller disconnects mid-game, the game pauses; press **Space** to carry on with the keyboard, or reconnect the controller first. A message warns you when its battery is low.

| Control | Does |
|---|---|
| Left stick or D-pad | Walk left and right |
| A / Cross, X / Square, RB / R1 or RT / R2 | Jump, start a game, or carry on after a pause |
| Menu / Options | Pause or resume |

The controller rumbles, if it can, when a floor crumbles under you, when you land after a long fall, when the Kong Beast falls and when he lands, when you lose a life and when the boot comes down at the end of the game. It does so only while you play with the controller.

## The Original Cheat Code

Type **6031769** during a game (or press **F7**). Then hold **6** and press any combination of **1**–**5** (binary values `1`, `2`, `4`, `8`, `16`) to warp to that cavern (counting *Central Cavern* as 0; e.g. **6+1+3** jumps to *Processing Plant*). With the cheat on, finishing *The Final Barrier* skips the ending.

# Display, Audio & Saves

- **Spectrum vs. Hi-Res (F12):** Press **F12** at any time — even mid-cavern — to switch between the authentic **256 × 192 ZX Spectrum** display with coloured border and beeper audio, and the **Hi-Res** drawn caverns, smooth eight-step Willy animation, and softer modern sounds. The first time you play, the game starts in the Spectrum picture; after that it starts in whichever you used last.
- **Speed (F8):** Cycle between normal (**1.0×**), fast (**1.2×**), and slow (**0.8×**).
- **Window & Full Screen:** Drag the window to any size (the aspect ratio is locked), or press **F10**, **⌃⌘F**, or the green button for full screen.
- **High Score:** Your best score is shown beneath each cavern and kept for the current session.

# Credits

- **Original game:** *Manic Miner* (1983) by **Matthew Smith**, published by **Bug-Byte** / **Software Projects**.
- **Reference / Disassembly:** Disassembly by **William Humphreys** and **Simon Brattel**.
- **macOS Edition:** Native Swift, AppKit, AVFoundation, and GameController build with zero external dependencies.
