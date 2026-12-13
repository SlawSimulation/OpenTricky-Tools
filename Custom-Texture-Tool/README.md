# Texture mods for OpenTricky

Part of **OpenTricky Tools**. This is the **texture tool**: it opens the textures of your own SSX Tricky disc, lets you export them to edit, imports your edited pictures and saves them as a **texture package** that OpenTricky reads from `mods\skins`, `mods\boards`, `mods\ui` or `mods\packs`. A package can be one outfit or board, or a **pack** of many (all of a rider's boards, or outfits, boards and UI together) in one folder with one `texture.json`. Nothing on the disc is changed.

Rest the mouse on any button of the tool to see what it does.

## What you get in the game

- **Skins** (`mods\skins`): on the **outfit** screen, a prompt reads **outfit mods** with the **R3** button (right stick pressed) when there is a skin for that rider. **R3** on an outfit opens the list: **Original** and every skin made for that outfit. Moving through the list shows each skin on the rider straight away. **select** keeps it, **previous** or **R3** puts back what was there before.
- **Boards** (`mods\boards`): the same on the **board** screen, with **board mods**.
- Once chosen, the name at the top of the screen (where the game shows "Bamboo Peace" or "Now and Zen") is the package's name for that outfit or board.
- **Packs** (`mods\packs`, or any of the folders): each outfit and board in a pack is offered on its own screen, under the name you gave it.
- **UI** (`mods\ui`): menus, HUD and loading pictures. A UI package is used whenever it is in `mods\ui`; take its folder out to stop using it.
- Your choices are kept in `custom_texture_choices.json`, in the same folder as your saves, and come back the next time you play.
- An HD picture stays HD: a 1024x1024 suit is shown at 1024x1024.

## What you need

| You need | For |
|---|---|
| OpenTricky with custom texture support (for now: built from the [`custom-texture-support`](https://github.com/SlawSimulation/OpenTricky/tree/custom-texture-support) branch) | using the packages |
| [Python 3](https://www.python.org/downloads/) (tick **Add python.exe to PATH**; keep **tcl/tk** ticked) | the tool |
| Your SSX Tricky (USA) **Xbox** disc image (`.iso`), or a folder of its files | the tool reads the textures and models from it |

numpy and Pillow, the Python libraries the tool uses, and PyOpenGL and pyopengltk for the 3D View, are installed the first time if they are missing. If OpenTricky is already set up with your disc image, the tool finds it on its own (from its `settings.ini`, when the tool's folder is inside your OpenTricky folder or the settings are in `Documents\My Games\SSX Tricky`); otherwise it asks once and remembers.

## Making a package

1. Double-click **`texture-tool.cmd`**. The first time, pick your disc image.
2. On the left, open **Skins**, **Boards** or **UI** and pick a texture. The menus' 3D scene (the platforms, speakers and the riders' banners) is under **UI > ssxfe.big > ssxfe.xsh**; its pictures have no names of their own, so they are numbered. For a skin: rider, outfit, then **Suit** or **Boots** (head and helmet are under **Every outfit**). Outfits and boards show the game's names and board types.
3. **Export PNG...** and edit the picture in any editor. Keep it the same size, or make it bigger at the same shape (512x512 can become 1024x1024 or 2048x2048) for an HD version. A picture of another shape is resized to the game's.
4. **Import...** your picture. It shows in place of the game's; tick **Show the game's own picture** to compare. Import as many pictures as you like, for as many outfits, boards and UI files as you like: they all go in one package.
5. **Name in the game**: with a texture of an outfit or board selected, type the name the game should show for it (for example "Element Alpine"). Left empty, the game shows the package's title.
6. **Save As...**: give a title, author, description and version, then pick where to save it. Pick OpenTricky's `mods\skins` (or `mods\boards`, `mods\ui`), next to `SSX Tricky.exe`: the game finds it the next time it starts.

**Open package...** opens a package you saved, to change it and save it again.

### The 3D View

Click **3D View** (top right) to see the rider or board the selected texture belongs to, wearing all its pictures at once: the colour picture, the normal map and the gloss (for a suit: `suit`, `suit normal map` and `suit gloss`, with the boots, head and hair as well; for a board: `board` and `board gloss`). The pictures you imported are the ones it wears, so you see your mod on the model straight away; tick **Show the game's own picture** to compare. **2D View** goes back to the flat picture.

- **Left drag** turns the model, **right (or middle) drag** moves it, the **wheel** zooms. The camera stays where you put it when you pick another outfit or board, so you can compare them from the same place (riders and boards each keep their own).
- The buttons over each model window turn it to a view, fitted to the window: for a rider **Default, Front, Back, Left, Right**; for a board **Default, Top, Bottom** (**Top** is its deck and **Bottom** its base, nose up, the way the picture is painted).
- **Split View** opens a second model window with its own view (for example a board's deck and base); the button then reads **Single View** to go back to one. Next to it, **Vertical** puts the two windows one above the other and then reads **Horizontal** to put them side by side again. Each button names what a click changes to.
- **Wireframe** draws its triangles over it (the selected part in orange).
- **Parts**: the pieces of the model (body suit, boots, face, eyes, goggles, hair, ...). Click a part's box to hide or show it; click its name to select it; double-click to select its picture on the left.
- **Pictures**: every picture the model wears. Click a picture's box to take it off (a colour picture leaves plain grey) and put it back; double-click to select it on the left.
- **Click on the model** to select the part under the mouse and its picture on the left.
- **Save a 3D Screenshot** (under 2D View / 3D View, in the 3D View only) saves what is shown as a PNG with a see-through background, cut to the model; in Split View both windows go in one picture, as they are laid out.

Boards are shown in their own shape (Alpine, BX or Freestyle). Anette and Mallora have no models of their own, so they are shown on the ones their pictures were made for: Anette on Kaori's model, Mallora on Elise's (with Elise's boots, head and hair, as Mallora has only a suit), and both their boards on the Freestyle board.

Every panel can be sized: drag the dividers between the texture list, the picture or model, the model windows and the Parts / Pictures lists. The tool opens the next time as you left it.

The 3D View needs two more Python libraries, PyOpenGL and pyopengltk; `texture-tool.cmd` installs them the first time. Without them, everything else works and the 3D View says how to get them.

### Many at once

1. Select a group on the left (for example **Boards > Brodi**, or one outfit) and click **Export all here...**: every picture under it is saved as a PNG, named like `brodi3_bord_bord.png`.
2. Edit the ones you want. Keep the file names.
3. **Import folder...** and pick that folder: every picture you changed comes in at once; the ones you did not change are skipped.
4. Give each outfit or board its name, then **Save As...** once: one folder, one `texture.json`, one `.xsh` for each game file you changed.

### One picture on every board of a type

**Import to all boards...** puts one picture on every board of a type, for every rider at once:

1. Pick the **board type**: Alpine, Freestyle or BX (the window shows how many boards each has).
2. Pick the **picture**: the board or its gloss.
3. **Choose picture and import...**: your picture goes on that picture of every board of that type.

4. **Name in the game**, then **Name all these boards**: every board of that type gets that name in the game (for example "Element Alpine"). Leave it empty to put the game's own names back.

The window stays open: switch to **Board gloss** and import again, then to the other types. **Undo for these boards** puts the game's own picture back on the chosen picture of every board of the chosen type. The board types are the game's own (from its board list); Anette's, Mallora's and Mix Master Mike's boards have none, so they are left alone.

### Where to save

A package of only skins goes in `mods\skins`, only boards in `mods\boards`, only UI in `mods\ui`, and a pack that mixes them in `mods\packs` (the tool suggests the right one). The game reads all four, and each outfit or board in a package is offered on its own screen.

Head and helmet pictures are the rider's for every outfit, so they are offered on all of that rider's outfits.

Some pictures are the very same picture in several places (board 12, the UBERBOARD, is one picture for every rider; some normal and gloss maps are shared too). The tool says so when you import one: while the package is in use, those places change too.

## Updates

A downloaded copy of the tool looks for a new version once a day when it starts (on GitHub, in the background; nothing is sent). When there is one, a yellow bar says so: **Update now** downloads it and puts it in place of this one (your settings are kept), then starts the tool again; **What's new** opens the release page; **Not now** hides the bar until the next day.

A copy from git (no `version.txt`, which only the released zips have) never checks or updates itself, so work in progress is never overwritten.

## The package

```
mods\boards\ALL Element boards for Brodi\
    texture.json        title, author, description, version, and each board in it
    brodi1_bord.xsh     the game's own texture files with your pictures in them
    brodi2_bord.xsh
    ...
    preview.png         a small picture of it
```

`texture.json` lists each outfit, board or set of UI pictures (`items`): its type, rider, outfit or board number, the name to show, the game's own name and (boards) the board type, and its files: for each, the texture of the game it stands for (`data/char/brodi1_bord.xsh`), its `.xsh` in the folder and the pictures that replace the game's, with the key of each. The `.xsh` files keep the game's format (DXT1 / DXT3, or 32-bit with **Lossless**). The full format is described at the top of `lib/package.py`.

## Command line

```
python texturetool.py list skin                              every skin texture
python texturetool.py list data/char/brodi1_suit.xsh         the pictures in one
python texturetool.py export data/char/brodi1_suit.xsh#suit suit.png
python texturetool.py export data/char/brodi1_suit.xsh out\  every picture of it
python texturetool.py pack --out "C:\OpenTricky\mods\skins" --title "Gold Brodi" --author Me ^
       data/char/brodi1_suit.xsh#suit=gold_suit.png data/char/brodi1_boot.xsh#boot=gold_boots.png
python texturetool.py pack --out "C:\OpenTricky\mods\boards" --title "ALL Element boards for Brodi" ^
       --folder my_boards --name "data/char/brodi1_bord.xsh=Element Alpine"
```

Add `--disc <your disc image>` if the tool has not been opened with it before.

## For developers

- The game side is in [OpenTricky](https://github.com/SlawSimulation/OpenTricky/tree/custom-texture-support): `port/src/customtextures.c` (packages, choices, the R3 lists on the outfit and board screens) with `xboxrecomp/src/nv2a/nv2a_modtex.c` (the swap). The R3 list itself is the custom maps' one (`port/src/custommaps.c`, shared through `port/src/r3menu.h`). The comments in those files explain each hook and address.
- Textures are replaced as they are sent to the GPU, matched by the FNV-1a 64 key of the game's level-0 bytes: the same key as the HD texture packs (`nv2a_hdtex.c`, `port/tools/hdtex_index.py`). After a choice changes, the texture cache is dropped once so the rider on screen picks it up.
- `lib/` holds the format code: `gamedisc.py` (Xbox disc images), `archives.py` (BIGF / c0fb archives, RefPack), `shpx.py` (SHPX banks: every bank of the disc reads and writes back byte for byte), `dds.py`, `catalog.py` (what each texture is), `package.py`, `updates.py` (the update check), `mxf.py` (the game's models: the layout is described at the top of the file) and `models.py` (which model and which texture files go with a skin or a board). The 3D View is `viewer3d.py` (OpenGL).
