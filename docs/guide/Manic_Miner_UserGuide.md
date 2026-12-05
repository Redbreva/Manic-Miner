---
title: Manic Miner
subtitle: "macOS Native Edition, version 2.0: User Guide"
---

A Mac version of Matthew Smith's **Manic Miner**, the 1983 game for the ZX Spectrum.

It is built in Swift with Apple's own AppKit and AVFoundation. No third-party code was used, and nothing is downloaded.

Miner Willy has found a lost mine full of treasure, and twenty caverns to get through. In each one you collect the flashing items before your air runs out, then make for the portal, which only opens once every item has gone. Guardians patrol the caverns, poisonous plants grow in them, floors crumble under your feet and conveyor belts carry you where you may not want to go.

If you want a healthy dose of nostalgia, you can play with the Spectrum's own picture and beeper. However if your taste is for something a little more contemporary, you can switch at any time to a Hi-Res picture with drawn art and softer, modern sounds.

NOTE: The game runs on the original's own data. The caverns, the guardians and the tunes come from the Spectrum game's memory image.

\blank

# Background

## The Original Game

Manic Miner was written by Matthew Smith and published by Bug-Byte in 1983, then by his own company, Software Projects. It was one of the best-known Spectrum games, famous for its in-game music, its odd cavern names and its toilets with legs. A sequel, Jet Set Willy, followed in 1984.

## This Edition

This version was first written in Python and then in Rust, with the original game's data and the help of a disassembly of it by William Humphreys and Simon Brattel. Those versions are on the GitHub page as release 1.0.

Version 2.0 is a native Mac app in Swift. It was checked against the 1.0 Rust version by running both from the same scripts and comparing logs of the game, every drawing call, every picture and every sound: they are identical.

Some features were added that were not in the original: the Hi-Res picture and sounds, the function keys and their strip of buttons, cavern selection, a speed setting and a retry key.

\pagebreak

# Gallery

| ![The title screen, Spectrum picture](../00_spectrum_title.png) | ![The title screen in Hi-Res](../01_hires_title.png) | ![Central Cavern, Spectrum picture](../02_spectrum_central.png) |
|---|---|---|
| ![Central Cavern in Hi-Res](../03_hires_central.png) | ![The Kong Beast, in the demo](../04_hires_kong_demo.png) | ![The Final Barrier](../05_hires_final_barrier.png) |
| ![Skylab Landing Bay](../06_hires_skylab.png) | ![Solar Power Generator](../07_hires_solar.png) | ![Game over](../09_hires_game_over.png) |

# Getting Started

## Installing

1. Download **Manic-Miner-v2.0-macOS-arm64.dmg** (or the .zip) from the GitHub Releases page. The app needs a Mac with Apple silicon and macOS 14 or later.
2. Open the .dmg and drag **Manic Miner** onto Applications.
3. The app is signed but not notarised by Apple. The first time, right-click **Manic Miner** and choose **Open**, then confirm. If macOS still refuses, open **System Settings › Privacy & Security** and click **Open Anyway**.

## The Title Screen

The title screen plays the title tune on its piano keyboard, then scrolls a message along the bottom. Press **Enter** or **Space** to start a game. If you wait, the demo plays, showing each cavern in turn; any key other than a function key brings you back.

The game starts in Hi-Res. Press **F12** to change to the Spectrum picture at any time.

## The High Score

Your best score is shown under each cavern. It lasts until you quit the app.

# Playing

## The Screen

The cavern fills most of the picture, with its name underneath. Below that is the air bar, which shrinks as you use up your air, then the high score and your score. The little Willies at the bottom are your spare lives.

Under the picture is a strip of twelve red function keys. Each shows what it does and its current setting, and clicking it does the same as pressing its key.

## Moving

Walk with **←** and **→**, and jump with **Space** or **↑**. Hold a direction as you jump to jump that way; once you are in the air you cannot steer. On the Spectrum the left keys were **Q E T U O** and the right keys **W R Y I P**, and any key on the bottom row jumped, and those work here too (except **P**, which pauses).

Willy can drop off a ledge safely if it is not too high. A long fall kills him.

## Items and the Portal

Each cavern has a few items that flash. Walk into one to collect it, for 100 points. When the last item has gone, the portal starts flashing; walk into it to finish the cavern. The air you have left is then counted down and added to your score.

## Air

The air bar goes down all the time. If it runs out, you lose a life. In Solar Power Generator the sun's beam drains your air much faster wherever it touches you.

## Hazards

- **Guardians** move along a fixed path, side to side or up and down. Touching one costs a life.
- **Poisonous plants and spiky things**, which stay put, also cost a life.
- **Crumbling floors** fall away a little each moment you stand on them.
- **Conveyor belts** carry Willy along. He cannot walk against one, but he can jump off it.
- **Switches** in the Kong Beast caverns open a wall and drop the Kong through the floor.
- **Eugene** in Eugene's Lair comes down to guard the portal once the items are gone.
- **Skylabs** fall from the top of Skylab Landing Bay and break up when they land.

## Lives

You start with two spare lives. You lose one when Willy touches a guardian or a nasty, falls too far or runs out of air, and the cavern starts again. You win an extra life every 10,000 points. When the last life has gone, a boot comes down and the game is over.

## Winning

Finish all twenty caverns, ending with The Final Barrier, and see what Willy gets as a reward. Then the game goes round again from the first cavern, with your score still going.

## Pause

Press **A**, **S**, **D**, **F**, **G** or **P** (or **F2**) to pause. Press a pause key again, or a move or jump key, to carry on.

\pagebreak

# Controls

## The Keyboard

| Action | Keys |
|---|---|
| Walk left | **←**, **Q**, **E**, **T**, **U**, **O**, **5** |
| Walk right | **→**, **W**, **R**, **Y**, **I**, **8** |
| Jump | **Space**, **↑**, **Shift**, **Z** to **M**, **0**, **7** |
| Pause | **A**, **S**, **D**, **F**, **G**, **P** |
| Music on or off | **H**, **J**, **K**, **L** |
| Back to the title screen | **Esc** or **Shift+Space** |
| Start a game | **Enter** or **Space** on the title screen |

Letters and digits go by their place on the keyboard, as on the Spectrum.

## The Function Keys

| Key | What it does |
|---|---|
| F1 | On the title screen, starts a game; during a game, goes back to the title screen |
| F2 | Pauses or carries on |
| F3 | In-game music on or off |
| F4 | All sound on or off |
| F5 | The previous cavern (starts a game if needed) |
| F6 | The next cavern (starts a game if needed) |
| F7 | The cheat on or off |
| F8 | Game speed: 1.0×, 1.2× or 0.8× |
| F9 | Starts the cavern again, with no life lost |
| F10 | Full screen on or off |
| F11 | Starts the demo |
| F12 | Spectrum or Hi-Res picture and sounds |

On a Mac keyboard you may need to hold **fn** for the function keys, and macOS may use some of them itself (for example, **F11** can show the desktop). The strip's buttons always work.

## The Window

Drag the window to any size: the picture keeps its shape, with a border to fill any space. **F10**, **Ctrl+Cmd+F** or the green button in the title bar change to full screen and back.

\pagebreak

# Extras

## Spectrum or Hi-Res

**F12** switches between the two at any time, even in the middle of a cavern. The Spectrum picture is the original's 256 by 192 screen and its coloured border, with the beeper's sounds. Hi-Res redraws the caverns, Willy, the guardians and the title screen with detailed art, and uses softer, modern sounds for jumping and falling.

## Choosing a Cavern

**F5** and **F6** move to the previous or next cavern straight away, starting a game first if you are on the title screen. **F9** starts the cavern you are in again without losing a life, which is handy for practising a hard one.

## Speed

**F8** changes the game speed from normal (1.0×) to fast (1.2×), to slow (0.8×), and back to normal.

## The Cheat

The original's cheat is here too. Type **6031769** during a game (or press **F7**). Then hold **6** and press one or more of **1** to **5** to jump to another cavern. The keys add up: **1** is 1, **2** is 2, **3** is 4, **4** is 8 and **5** is 16, and the total picks the cavern, counting Central Cavern as 0. For example, **6** with **1** and **3** (1 + 4 = 5) goes to the sixth cavern, Processing Plant.

With the cheat on, finishing The Final Barrier does not show the ending.

# Tips

- Watch a guardian go back and forth once or twice before you move: every one follows the same path every time.
- In each cavern, work out the order for the items before you start. Air is short.
- Crumbling floors give you a moment. Keep walking and you will usually get across.
- If a cavern goes wrong, **F9** starts it again without losing a life.
