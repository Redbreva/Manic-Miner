// manic-miner-trace SCRIPT FRAMES [orig]: prints the proof log (see Trace.swift).
// Run from the repository folder: it reads Original_Source/ManicMiner.bin and assets/.

import Foundation
import ManicMinerCore

let args = CommandLine.arguments
guard args.count >= 3, let frames = Int(args[2]),
      let script = try? String(contentsOfFile: args[1], encoding: .utf8) else {
    FileHandle.standardError.write("usage: manic-miner-trace SCRIPT FRAMES [orig]\n".data(using: .utf8)!)
    exit(2)
}
let cwd = URL(fileURLWithPath: FileManager.default.currentDirectoryPath)
guard let data = GameData(contentsOf: cwd.appendingPathComponent("Original_Source/ManicMiner.bin")) else {
    FileHandle.standardError.write("Original_Source/ManicMiner.bin not found\n".data(using: .utf8)!)
    exit(1)
}
let lines = Trace.run(script: script, frames: frames, hires: args.count < 4 || args[3] != "orig",
                      data: data, assetsDir: cwd.appendingPathComponent("assets"))
var out = ""
for l in lines { out += l; out += "\n" }
FileHandle.standardOutput.write(out.data(using: .utf8)!)
