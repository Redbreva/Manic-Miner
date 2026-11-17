//! Embedded ZX Spectrum Manic Miner binary data (from Original_Source/ManicMiner.bin).

pub static MEM: &[u8; 65536] = include_bytes!("../../Original_Source/ManicMiner.bin");

pub fn willy_sprite(idx: usize) -> &'static [u8] {
    let base = 0x8200 + (idx & 7) * 32;
    &MEM[base..base + 32]
}

pub fn title_screen_tune() -> Vec<(u8, u8, u8)> {
    let mut out = Vec::new();
    let mut i = 0x846E;
    while i + 2 < MEM.len() && MEM[i] != 0xFF {
        out.push((MEM[i], MEM[i + 1], MEM[i + 2]));
        i += 3;
    }
    out
}

pub fn in_game_tune() -> &'static [u8] {
    &MEM[0x858C..0x85CC]
}

pub fn title_screen_banner() -> &'static [u8] {
    &MEM[0x9D00..0x9E00]
}

pub fn bottom_attributes() -> &'static [u8] {
    &MEM[0x9E00..0xA000]
}

pub fn title_screen_top() -> &'static [u8] {
    &MEM[0xA000..0xB000]
}

pub fn swordfish_sprite() -> &'static [u8] {
    &MEM[0xB2E0..0xB300]
}

pub fn plinth_sprite() -> &'static [u8] {
    &MEM[0xB6E0..0xB700]
}

pub fn boot_sprite() -> &'static [u8] {
    &MEM[0xBAE0..0xBB00]
}

pub fn cavern(idx: usize) -> &'static [u8] {
    let base = 0xB000 + (idx % 20) * 0x400;
    &MEM[base..base + 0x400]
}
