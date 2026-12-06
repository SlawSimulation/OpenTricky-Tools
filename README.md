# OpenTricky-Tools

Standalone tools for [OpenTricky](https://github.com/GiZcesi/OpenTricky), the SSX Tricky PC port. Each tool is its own folder and its own download.

| Tool | What it does | Download |
|---|---|---|
| [Map Converter](Custom-Maps-Converter) | Turns a map made in [Slopesmith](https://github.com/swax/OpenSlope) into a custom map OpenTricky can race (`mods\maps`). | [Releases](../../releases) (`OpenTricky-Custom-Maps-Converter-<version>.zip`) |
| [Texture Tool](Custom-Texture-Tool) | Unpacks the game's .xsh textures to edit, repacks your pictures into texture packages (`mods\skins`, `mods\boards`, `mods\ui`, `mods\packs`), with a 3D viewer of the riders and boards. | [Releases](../../releases) (`OpenTricky-Custom-Texture-Tool-<version>.zip`) |

Both read your own SSX Tricky (USA) Xbox disc image and never change it. No game files are included. Each tool's folder has its README with the full guide.

## Releases

Each tool is released on its own: push a tag `map-converter-v<version>` or `texture-tool-v<version>` (for example `texture-tool-v1.0`), or run the tool's release workflow from the **Actions** tab. The zip is built and published as a GitHub release.
