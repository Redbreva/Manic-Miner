# What BBCGameKit/Web/web.sh needs to know about this game.
NAME='Manic Miner'     # the game's title; without the space, the start of its module names
KIND=painted           # it paints its picture with Core Graphics
APP_FILES=(CGPainter Audio)
FILES=(Original_Source/ManicMiner.bin assets/sprites_hires assets/sprites_lores)
FONTS=(Menlo-Regular MonospacedSystem-Bold)
PORT=8140              # where ./web.sh serve puts it on this Mac
# The parts of main.swift that are not tied to a Mac window: the names of the keys, and the frame loop.
take() {
  { echo 'import AppleShims'; web "$FROM/main.swift" | sed -n '/^enum Keys {/,/^}/p'; } > "$APP/Keys.swift"
  { echo 'import AppleShims'; echo 'import BBCController'; echo 'import ManicMinerCore'; echo 'final class AppDelegate: Player {'
    web "$FROM/main.swift" | sed -n '/^    \/\/\/ The size the picture and key strip are laid out at/,/^}/p'; } > "$APP/Drawing.swift"
}
