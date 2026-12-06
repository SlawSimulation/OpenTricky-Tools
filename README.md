<img width="902" height="226" alt="Community Modding Tools" src="https://github.com/user-attachments/assets/428264b2-c914-46af-952e-f54e959aa7a1" />

Standalone tools for [OpenTricky](https://github.com/GiZcesi/OpenTricky), the SSX Tricky PC port. Each tool is its own folder and its own download.

| Tool | What it does | Download |
|---|---|---|
| [Map Converter](Custom-Maps-Converter) | Turns a map made in [Slopesmith](https://github.com/swax/OpenSlope) into a custom map OpenTricky can race (`mods\maps`). | [Releases](../../releases) (`OpenTricky-Custom-Maps-Converter-<version>.zip`) |
| [Texture Tool](Custom-Texture-Tool) | Unpacks the game's .xsh textures to edit, repacks your pictures into texture packages (`mods\skins`, `mods\boards`, `mods\ui`, `mods\packs`), with a 3D viewer of the riders and boards. | [Releases](../../releases) (`OpenTricky-Custom-Texture-Tool-<version>.zip`) |

Both read your own SSX Tricky (USA) Xbox disc image and never change it. No game files are included. Each tool's folder has its README with the full guide.

## Texture Tool previews

<table>
  <tr>
    <td width="50%" align="center" valign="top">
      <a href="https://github.com/user-attachments/assets/2669909c-309e-4177-8ff0-51a6ffe3d55d"><img width="100%" alt="Riders in 3D" src="https://github.com/user-attachments/assets/2669909c-309e-4177-8ff0-51a6ffe3d55d" /></a>
      <br><b>Riders in 3D</b><br>Suit, normal map and gloss, front and back
    </td>
    <td width="50%" align="center" valign="top">
      <a href="https://github.com/user-attachments/assets/755caa7e-418b-48ef-b027-c2748d000084"><img width="100%" alt="Boards in 3D" src="https://github.com/user-attachments/assets/755caa7e-418b-48ef-b027-c2748d000084" /></a>
      <br><b>Boards in 3D</b><br>Deck and base side by side
    </td>
  </tr>
  <tr>
    <td width="50%" align="center" valign="top">
      <a href="https://github.com/user-attachments/assets/ee07d8ba-231b-45a9-b6ce-3f515ea7a0a9"><img width="100%" alt="Wireframe" src="https://github.com/user-attachments/assets/ee07d8ba-231b-45a9-b6ce-3f515ea7a0a9" /></a>
      <br><b>Wireframe</b><br>The model's triangles drawn over it
    </td>
    <td width="50%" align="center" valign="top">
      <a href="https://github.com/user-attachments/assets/29bc26f9-4e1b-4d82-b32e-974547f18f34"><img width="100%" alt="Split View" src="https://github.com/user-attachments/assets/29bc26f9-4e1b-4d82-b32e-974547f18f34" /></a>
      <br><b>Split View</b><br>Two views of the same board
    </td>
  </tr>
  <tr>
    <td colspan="2" align="center" valign="top">
      <a href="https://github.com/user-attachments/assets/7510d13d-22c1-4691-9411-32bbb970a7b2"><img width="70%" alt="UI textures" src="https://github.com/user-attachments/assets/7510d13d-22c1-4691-9411-32bbb970a7b2" /></a>
      <br><b>UI textures</b><br>Menus, HUD and loading pictures in 2D
    </td>
  </tr>
</table>

## Releases

Each tool is released on its own: push a tag `map-converter-v<version>` or `texture-tool-v<version>` (for example `texture-tool-v1.0`), or run the tool's release workflow from the **Actions** tab. The zip is built and published as a GitHub release.
