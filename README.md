# Specie_ManicMiner
Python and Rust builds of the Spectrum Manic Miner to run under macOS (Tested with 27.2.1)

<img width="350" height="310" alt="LO_RES Title Screen" src="https://github.com/user-attachments/assets/507fe1c9-d94c-4c80-976e-f640b396fd8e" />
<img width="350" height="310" alt="HI_RES Title Screen" src="https://github.com/user-attachments/assets/045cf05e-3eff-4925-becf-f08ab76f972b" />

Both a authentic look and feel Spectrum graphics/Sound version and a Higher Res Graphics and Sound mode available in both language versions

<img width="350" height="310" alt="LO_RES Level 1" src="https://github.com/user-attachments/assets/98b74517-680c-4118-8a9a-92800322d52d" />
<img width="350" height="310" alt="HI_RES Level 1" src="https://github.com/user-attachments/assets/f43bef89-4986-44a7-a9c2-42ccb5e03382" />

## First Launch on macOS (Gatekeeper)

Because the pre-built `.app` downloads on the [Releases](https://github.com/Redbreva/Specie_ManicMiner/releases) page are ad-hoc signed (not notarized with a paid Apple Developer ID), macOS will show *"Apple could not verify ... is free of malware"* the first time you open a downloaded copy.

To allow it (one-time only):
1. Click **Done** on the warning dialog.
2. Open **System Settings → Privacy & Security**, scroll down to **Security**, and click **Open Anyway**.

Alternatively, remove the download quarantine attribute in Terminal:
```bash
xattr -dr com.apple.quarantine "/path/to/Manic Miner.app"
```

