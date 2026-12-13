#!/usr/bin/env python3
"""OpenTricky texture tool: browse the game's textures, export them to edit,
import your edited pictures and save them as a texture package (one outfit or
board, or a pack of many) for mods\\skins, mods\\boards, mods\\ui or
mods\\packs. See README.md in this folder.

    python texturetool.py                      the window
    python texturetool.py --help               the command line (list, export, pack)
"""
import argparse
import json
import os
import sys
import threading
import time
import traceback
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "lib"))

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

from gamedisc import GameDisc, find_disc_from_settings  # noqa: E402
from catalog import Catalog, rider_name, tag_name, item_label, KIND_FOLDERS  # noqa: E402
from dds import write_dds, read_dds  # noqa: E402
from models import ModelLibrary  # noqa: E402
from viewer3d import VIEW_SETS  # noqa: E402
import updates  # noqa: E402
from package import (build_package, write_package, read_package, safe_folder_name,  # noqa: E402
                     default_mods_folder, group_items, package_kind, summary, PackageError)

TOOL_NAME = "OpenTricky Texture Tool"
DEFAULT_LAYOUT = {
    "geometry": "1240x800", "zoomed": False, "mode": "2d", "tree_right": False, "lists_left": False,
    "two_windows": False, "stacked": False, "wireframe": False,
    "views": [{"skin": "Default", "board": "Default"}, {"skin": "Back", "board": "Bottom"}],
    "sashes": {"tree": 0.36, "lists": 0.2, "parts": 0.45, "windows": 0.5},
}
SETTINGS = os.path.join(HERE, "texturetool-settings.json")
PICTURE_EXTS = (".png", ".dds", ".tga", ".bmp", ".jpg", ".jpeg")
IMAGE_TYPES = [("Pictures", "*.png *.dds *.tga *.bmp *.jpg *.jpeg"), ("PNG", "*.png"), ("DDS", "*.dds"),
               ("All files", "*.*")]

# What each control does, shown when the mouse rests on it.
TIPS = {
    "disc": "Choose your SSX Tricky (USA) Xbox disc image (.iso). The tool only reads it: "
            "nothing on it is ever changed.",
    "package": "Open a texture package you saved before (the folder holding texture.json) "
               "to change it and save it again.",
    "tree": "Every texture of the game. Skins: rider, outfit, then suit or boots (head and helmet are under "
            "\"Every outfit\"). Boards: rider and board. UI: menus, HUD and loading pictures. "
            "Changed ones are shown in orange.",
    "png": "Save the selected picture as a PNG, to edit in any paint program. Keep its size, "
           "or make it 2x or 4x bigger for an HD version.",
    "all": "Save every picture of what is selected (a file, an outfit, a rider, or all boards...) "
           "as PNG files in a folder you choose. Edit the ones you want, then bring them back "
           "with \"Import folder...\".",
    "import": "Replace the selected picture with your own (PNG, DDS, TGA, BMP or JPG).",
    "folder": "Bring in every picture of a folder at once. The files must keep the names "
              "\"Export all here...\" gave them (for example brodi1_bord_bord.png). "
              "Pictures you did not change are skipped.",
    "undo": "Put the game's own picture back for the selected texture.",
    "boards": "Put one picture on every board of a type at once: for example the same board picture on "
              "all the Alpine boards of every rider, then the same gloss on all of them.",
    "original": "Compare: show the game's own picture instead of yours.",
    "name": "The name the game shows for this outfit or board when your package is chosen "
            "(in place of the game's own, like \"Bamboo Peace\"). Leave it empty to show the "
            "package's title.",
    "clear": "Undo every imported picture and start again.",
    "save": "Save everything you changed as one package: one folder with one texture.json, "
            "a .xsh file for each game file you changed and a preview picture. Outfits, boards "
            "and UI can all go in one pack.",
    "title": "The package's name. Its folder gets the same name.",
    "author": "Your name: the game shows it under the package in the R3 list.",
    "version": "Your package's version, shown in the R3 list (for example 1.0).",
    "desc": "A line about the package, shown in the R3 list.",
    "view2d": "The picture on its own, flat: what you export, edit and import.",
    "view3d": "The rider or board the selected texture belongs to, in 3D, wearing all its pictures "
              "(colour, normal map and gloss), your imported ones included. Drag with the left mouse "
              "button to turn it, the right (or middle) button to move it, the wheel to zoom. "
              "Click a part to select its texture.",
    "view_default": "Look at the model from its usual angle (a rider from the front and side, "
                    "a board from above and the side), fitted to the window.",
    "view_top": "Look straight down on the model (a board's deck, nose up).",
    "view_bottom": "Look straight up at the model (a board's base, nose up).",
    "windows": "Split View: two model windows, each with its own view (for example a board's deck and "
               "its base). Single View: back to one. The button names what a click changes to.",
    "orient": "With Split View: Vertical puts the two model windows one above the other, Horizontal side "
              "by side. The button names what a click changes to.",
    "view_front": "Look at the rider from the front.",
    "view_back": "Look at the rider from behind.",
    "view_left": "Look at the rider's left side.",
    "view_right": "Look at the rider's right side.",
    "shot": "Save what the 3D View shows as a PNG picture (both model windows in Split View), "
            "with a see-through background: for your package's page, a post or the README.",
    "wire": "Draw the model's triangles over it (the selected part in orange).",
    "parts": "The pieces of the model. Click one to tick or untick it (show or hide it) and highlight it; "
             "double-click to select its picture on the left.",
    "textures3d": "The pictures the model wears. Click one to tick or untick it: the model is drawn "
                  "without that picture (plain grey for a colour picture). Double-click to select it on the left.",
    "lossless": "Keep your pictures exactly as they are (32-bit). Bigger files. Off: the game's own "
                "compression, like the original textures.",
}


# -- shared helpers -----------------------------------------------------------------------

def load_settings():
    try:
        with open(SETTINGS, "r", encoding="utf-8") as h:
            return json.load(h)
    except (OSError, ValueError):
        return {}


def save_settings(s):
    try:
        with open(SETTINGS, "w", encoding="utf-8") as h:
            json.dump(s, h, indent=2)
    except OSError:
        pass


def read_picture(path):
    """(h, w, 4) RGBA uint8 of a PNG, DDS or other picture file."""
    with open(path, "rb") as h:
        data = h.read()
    if data[:4] == b"DDS ":
        return read_dds(data)
    im = Image.open(path)
    im.load()
    return np.array(im.convert("RGBA"))


def is_pow2(n):
    return n > 0 and n & (n - 1) == 0


def fit_picture(rgba, tex):
    """(picture to use, note) for an imported picture replacing `tex`.
    Same size: as it is. Larger or smaller with the same shape and sides that
    are powers of two (an HD version): kept at its own size. Anything else is
    resized to the texture's size."""
    h, w = rgba.shape[:2]
    if (w, h) == (tex.w, tex.h):
        return rgba, ""
    if is_pow2(w) and is_pow2(h) and w * tex.h == h * tex.w and max(w, h) <= 4096:
        return rgba, "kept at %dx%d (the game's is %dx%d)" % (w, h, tex.w, tex.h)
    im = Image.fromarray(rgba, "RGBA").resize((tex.w, tex.h), Image.LANCZOS)
    return np.array(im), "resized from %dx%d to the game's %dx%d" % (w, h, tex.w, tex.h)


def save_picture(rgba, tex, path):
    if path.lower().endswith(".dds"):
        with open(path, "wb") as h:
            h.write(write_dds(tex.fmt, tex.w, tex.h, tex.pixels, rgba))
    else:
        Image.fromarray(rgba, "RGBA").save(path)


def texture_label(ref, tex):
    if ref.kind == "ui":
        uid = getattr(tex, "uid", tex.tag)
        return tex.long_name if tex.long_name != tex.tag else uid
    return tag_name(tex.tag)


def export_name(ref, tex):
    """The file name "Export all here..." gives a picture, and "Import folder..." reads back."""
    return "%s_%s" % (os.path.splitext(ref.file_name)[0], getattr(tex, "uid", tex.tag))


def open_disc(path):
    disc = GameDisc(path)
    if not disc.looks_like_ssx_tricky():
        raise ValueError("%s is not SSX Tricky's Xbox disc (no data/char/texxbx.big)." % path)
    return Catalog(disc)


def match_folder(catalog, folder):
    """[(path, ref, index)] for the pictures of a folder named as the export
    names them, and [path] of the pictures whose name matches no texture."""
    bases = sorted(((os.path.splitext(r.file_name)[0].lower(), r) for r in catalog.refs),
                   key=lambda x: -len(x[0]))
    found, unknown = [], []
    for name in sorted(os.listdir(folder)):
        stem, ext = os.path.splitext(name)
        if ext.lower() not in PICTURE_EXTS:
            continue
        path = os.path.join(folder, name)
        low = stem.lower()
        hit = None
        for base, ref in bases:
            if low.startswith(base + "_"):
                tag = stem[len(base) + 1:]
                try:
                    bank = catalog.bank(ref.target)
                except ValueError:
                    continue
                for i, t in enumerate(bank.textures):
                    if getattr(t, "uid", t.tag).lower() == tag.lower():
                        hit = (path, ref, i)
                        break
                if hit:
                    break
        if hit:
            found.append(hit)
        else:
            unknown.append(path)
    return found, unknown


# -- the window -----------------------------------------------------------------------------

def run_window(initial_disc):
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    from PIL import ImageTk

    class Tip:
        """A note shown when the mouse rests on a control."""

        def __init__(self, widget, text):
            self.widget, self.text, self.win, self.job = widget, text, None, None
            widget.bind("<Enter>", self.enter, add="+")
            widget.bind("<Leave>", self.leave, add="+")
            widget.bind("<ButtonPress>", self.leave, add="+")

        def enter(self, _e=None):
            self.cancel()
            self.job = self.widget.after(450, self.show)

        def cancel(self):
            if self.job:
                self.widget.after_cancel(self.job)
                self.job = None

        def show(self):
            self.job = None
            if self.win:
                return
            x = self.widget.winfo_rootx() + 12
            y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
            self.win = tw = tk.Toplevel(self.widget)
            tw.wm_overrideredirect(True)
            tw.attributes("-topmost", True)
            tk.Label(tw, text=self.text, justify="left", wraplength=360, background="#ffffe8",
                     foreground="#222", relief="solid", borderwidth=1, padx=8, pady=5).pack()
            tw.update_idletasks()
            sw = tw.winfo_screenwidth()
            if x + tw.winfo_width() > sw - 8:
                x = max(8, sw - tw.winfo_width() - 8)
            tw.wm_geometry("+%d+%d" % (x, y))

        def leave(self, _e=None):
            self.cancel()
            if self.win:
                self.win.destroy()
                self.win = None

    def place_dialog(win, master):
        """Puts a small window in the middle of the tool (Windows may otherwise put
        it in a corner of the screen), and lets it be dragged by any part that is
        not a button or a box, as well as by its title bar."""
        win.update_idletasks()
        x = master.winfo_rootx() + (master.winfo_width() - win.winfo_reqwidth()) // 2
        y = master.winfo_rooty() + (master.winfo_height() - win.winfo_reqheight()) // 3
        win.geometry("+%d+%d" % (max(0, x), max(0, y)))
        start = {}

        def press(e):
            if e.widget.winfo_class() in ("Frame", "TFrame", "Label", "TLabel", "Toplevel"):
                start["at"] = (e.x_root - win.winfo_x(), e.y_root - win.winfo_y())
            else:
                start.pop("at", None)

        def drag(e):
            if "at" in start:
                win.geometry("+%d+%d" % (e.x_root - start["at"][0], e.y_root - start["at"][1]))

        win.bind("<ButtonPress-1>", press, add="+")
        win.bind("<B1-Motion>", drag, add="+")

    class SaveDialog(tk.Toplevel):
        def __init__(self, master, meta, what):
            super().__init__(master)
            self.title("Save texture package")
            self.transient(master)
            self.resizable(False, False)
            self.result = None
            pad = {"padx": 8, "pady": 4}
            ttk.Label(self, text=what, wraplength=440).grid(row=0, column=0, columnspan=2, sticky="w", **pad)
            self.vars = {}
            for r, (key, label) in enumerate((("title", "Title"), ("author", "Author"), ("version", "Version")), 1):
                ttk.Label(self, text=label).grid(row=r, column=0, sticky="e", **pad)
                v = tk.StringVar(value=meta.get(key, "" if key != "version" else "1.0"))
                e = ttk.Entry(self, textvariable=v, width=50)
                e.grid(row=r, column=1, sticky="w", **pad)
                Tip(e, TIPS[key])
                self.vars[key] = v
            ttk.Label(self, text="Description").grid(row=4, column=0, sticky="ne", **pad)
            self.desc = tk.Text(self, width=50, height=4, wrap="word")
            self.desc.insert("1.0", meta.get("description", ""))
            self.desc.grid(row=4, column=1, sticky="w", **pad)
            Tip(self.desc, TIPS["desc"])
            self.lossless = tk.BooleanVar(value=bool(meta.get("lossless")))
            c = ttk.Checkbutton(self, text="Lossless (32-bit pictures: exact colours, larger files)",
                                variable=self.lossless)
            c.grid(row=5, column=1, sticky="w", **pad)
            Tip(c, TIPS["lossless"])
            b = ttk.Frame(self)
            b.grid(row=6, column=0, columnspan=2, sticky="e", **pad)
            ttk.Button(b, text="Choose folder and save...", command=self.ok).pack(side="left", padx=4)
            ttk.Button(b, text="Cancel", command=self.destroy).pack(side="left")
            self.bind("<Escape>", lambda e: self.destroy())
            place_dialog(self, master)
            self.grab_set()
            self.wait_window(self)

        def ok(self):
            if not self.vars["title"].get().strip():
                messagebox.showwarning(TOOL_NAME, "Give the package a title.", parent=self)
                return
            self.result = {k: v.get() for k, v in self.vars.items()}
            self.result["description"] = self.desc.get("1.0", "end").strip()
            self.result["lossless"] = self.lossless.get()
            self.destroy()

    class BoardTypeDialog(tk.Toplevel):
        """One picture on every board of a type (all riders): pick the type and
        the picture (the board or its gloss), then the file. The same window
        names every board of the type at once. It stays open, so the gloss and
        the other types can follow."""

        TYPES = ("Alpine", "Freestyle", "BX")
        PICTURES = (("bord", "Board"), ("bd_g", "Board gloss"))

        def __init__(self, master, app):
            super().__init__(master)
            self.app = app
            self.title("Import to all boards")
            self.transient(master)
            self.resizable(False, False)
            pad = {"padx": 10, "pady": 4}
            ttk.Label(self, text="Put one picture on every board of a type, for every rider.",
                      wraplength=420).grid(row=0, column=0, columnspan=2, sticky="w", padx=10, pady=(10, 6))

            ttk.Label(self, text="Board type").grid(row=1, column=0, sticky="nw", **pad)
            types = ttk.Frame(self)
            types.grid(row=1, column=1, sticky="w", **pad)
            self.board_type = tk.StringVar(value=self.TYPES[0])
            for t in self.TYPES:
                count = len(app.boards_of_type(t))
                ttk.Radiobutton(types, text="%s  (%d boards)" % (t, count), value=t, variable=self.board_type,
                                command=self.update_text).pack(anchor="w")

            ttk.Label(self, text="Picture").grid(row=2, column=0, sticky="nw", **pad)
            pics = ttk.Frame(self)
            pics.grid(row=2, column=1, sticky="w", **pad)
            self.tag = tk.StringVar(value="bord")
            for tag, label in self.PICTURES:
                ttk.Radiobutton(pics, text=label, value=tag, variable=self.tag,
                                command=self.update_text).pack(anchor="w")

            ttk.Label(self, text="Name in the game").grid(row=3, column=0, sticky="w", **pad)
            names = ttk.Frame(self)
            names.grid(row=3, column=1, sticky="w", **pad)
            self.name = tk.StringVar()
            e = ttk.Entry(names, textvariable=self.name, width=26)
            e.pack(side="left")
            e.bind("<Return>", lambda _e: self.give_name())
            Tip(e, "The name the game shows for every board of the chosen type once your package is chosen "
                   "(for example \"Element Alpine\"). Empty: the game's own names.")
            b = ttk.Button(names, text="Name all these boards", command=self.give_name)
            b.pack(side="left", padx=(6, 0))
            Tip(b, "Give every board of the chosen type this name (all riders).")

            self.what = ttk.Label(self, text="", foreground="#555", wraplength=420)
            self.what.grid(row=4, column=0, columnspan=2, sticky="w", padx=10, pady=(6, 2))
            self.done = ttk.Label(self, text="", foreground="#b06000", wraplength=420)
            self.done.grid(row=5, column=0, columnspan=2, sticky="w", padx=10, pady=(0, 4))

            buttons = ttk.Frame(self)
            buttons.grid(row=6, column=0, columnspan=2, sticky="e", padx=10, pady=(4, 10))
            b = ttk.Button(buttons, text="Choose picture and import...", command=self.do_import)
            b.pack(side="left", padx=(0, 6))
            Tip(b, "Pick your picture: it goes on the chosen picture of every board of the chosen type.")
            b = ttk.Button(buttons, text="Undo for these boards", command=self.undo)
            b.pack(side="left", padx=(0, 6))
            Tip(b, "Put the game's own picture back on the chosen picture of every board of the chosen type.")
            ttk.Button(buttons, text="Close", command=self.destroy).pack(side="left")
            self.bind("<Escape>", lambda e: self.destroy())
            self.update_text()
            place_dialog(self, master)

        def picture_name(self):
            return dict(self.PICTURES)[self.tag.get()].lower()

        def update_text(self):
            board_type = self.board_type.get()
            self.what.config(text="Replaces the %s of all %d %s boards." % (
                self.picture_name(), len(self.app.boards_of_type(board_type)), board_type))
            # The name these boards share, if they all have the same one.
            given = {self.app.names.get(r.item, "") for r in self.app.boards_of_type(board_type)}
            self.name.set(given.pop() if len(given) == 1 else "")

        def give_name(self):
            board_type, name = self.board_type.get(), self.name.get().strip()
            count = self.app.name_boards(board_type, name)
            if name:
                text = "All %d %s boards are called \"%s\" in the game." % (count, board_type, name)
            else:
                text = "All %d %s boards have the game's own names again." % (count, board_type)
            self.done.config(text=text)

        def do_import(self):
            board_type, name = self.board_type.get(), self.picture_name()
            path = filedialog.askopenfilename(
                parent=self, title="Your picture for the %s of every %s board" % (name, board_type),
                initialdir=self.app.last_dir("import_dir"), filetypes=IMAGE_TYPES)
            if not path:
                return
            self.app.remember("import_dir", os.path.dirname(path))
            try:
                rgba = read_picture(path)
            except Exception as e:
                messagebox.showerror(TOOL_NAME, "%s could not be read:\n%s" % (os.path.basename(path), e),
                                     parent=self)
                return
            count = self.app.put_on_boards(board_type, self.tag.get(), rgba)
            self.done.config(text="%s is now the %s of %d %s boards." % (os.path.basename(path), name, count,
                                                                          board_type))

        def undo(self):
            board_type, name = self.board_type.get(), self.picture_name()
            count = self.app.take_off_boards(board_type, self.tag.get())
            self.done.config(text="The game's own %s is back on %d %s boards." % (name, count, board_type)
                             if count else "None of the %s boards has a %s of yours." % (board_type, name))

    class App:
        def __init__(self, root):
            self.root = root
            self.settings = load_settings()
            self.catalog = None
            self.edits = {}            # target -> {index: rgba}
            self.notes = {}            # (target, index) -> note; ("shared", target, index) -> note
            self.names = {}            # item -> the name the game shows for it
            self.meta = {}
            self.node = {}             # tree item -> ("bank", target) / ("tex", target, index) / ("group", [targets])
            self.bank_items = {}       # target -> tree item
            self.current = None        # (target, index or None) or ("group", targets)
            self.show_original = tk.BooleanVar(value=False)
            self.name_var = tk.StringVar()
            self.name_item = None
            self._photo = None

            self.version = updates.current_version(HERE)     # None: a development copy
            root.title(TOOL_NAME + (" " + self.version if self.version else ""))
            root.geometry("1240x800")
            root.minsize(1040, 640)

            top = self.topbar = ttk.Frame(root, padding=(8, 6))
            top.pack(fill="x")
            # Shown when a newer version is out (check_for_update).
            self.update_bar = tk.Frame(root, background="#fff4d6", padx=8, pady=4)
            self.update_label = tk.Label(self.update_bar, text="", background="#fff4d6")
            self.update_label.pack(side="left")
            for text, command in (("Not now", self.hide_update), ("What's new", self.show_release),
                                  ("Update now", self.install_update)):
                ttk.Button(self.update_bar, text=text, command=command).pack(side="right", padx=(6, 0))
            self.release = None
            b = ttk.Button(top, text="Open game disc...", command=self.ask_disc)
            b.pack(side="left")
            Tip(b, TIPS["disc"])
            b = ttk.Button(top, text="Open package...", command=self.ask_package)
            b.pack(side="left", padx=6)
            Tip(b, TIPS["package"])
            self.disc_label = ttk.Label(top, text="No game disc open", foreground="#555")
            self.disc_label.pack(side="left", padx=8)
            self.tree_right = tk.BooleanVar(value=False)
            self.lists_left = tk.BooleanVar(value=False)
            self.sashes = dict(DEFAULT_LAYOUT["sashes"])
            self._applying = False
            self.placed = {"tree_right": False, "lists_left": False}   # where the panels are now
            # Top right: 2D View / 3D View, and under them (3D View only) the screenshot.
            modes = ttk.Frame(top)
            modes.pack(side="right", anchor="n")
            row = ttk.Frame(modes)
            row.pack(anchor="e")
            self.mode = tk.StringVar(value="2d")
            self.back_to_3d = False         # left the 3D View for a UI picture: back on an outfit or board
            for value, text in (("2d", "2D View"), ("3d", "3D View")):
                b = ttk.Radiobutton(row, text=text, value=value, variable=self.mode, command=self.on_view_mode,
                                    style="Box.TRadiobutton", width=9)
                b.pack(side="left", padx=(4, 0))
                Tip(b, TIPS["view" + value])
            self.b_shot = ttk.Button(modes, text="Save a 3D Screenshot", command=self.save_screenshot)
            Tip(self.b_shot, TIPS["shot"])

            body = self.body = ttk.PanedWindow(root, orient="horizontal")
            body.pack(fill="both", expand=True, padx=8)

            left = self.left = ttk.Frame(body)
            self.tree = ttk.Treeview(left, columns=("size", "format"), selectmode="browse")
            self.tree.heading("#0", text="Texture")
            self.tree.heading("size", text="Size")
            self.tree.heading("format", text="Format")
            self.tree.column("#0", width=300)
            self.tree.column("size", width=80, anchor="center", stretch=False)
            self.tree.column("format", width=100, anchor="center", stretch=False)
            self.tree.tag_configure("changed", foreground="#b06000")
            sb = ttk.Scrollbar(left, orient="vertical", command=self.tree.yview)
            self.tree.configure(yscrollcommand=sb.set)
            self.tree.pack(side="left", fill="both", expand=True)
            sb.pack(side="left", fill="y")
            self.tree.bind("<<TreeviewSelect>>", self.on_select)
            self.tree.bind("<<TreeviewOpen>>", self.on_open)
            Tip(self.tree, TIPS["tree"])
            body.add(left, weight=1)

            right = self.right = ttk.Frame(body, padding=(8, 0))
            viewbar = ttk.Frame(right)
            viewbar.pack(fill="x", pady=(0, 4))
            self.view_title = ttk.Label(viewbar, text="", foreground="#555")
            self.view_title.pack(side="left")
            self.stage = ttk.Frame(right)
            self.stage.pack(fill="both", expand=True)
            self.canvas = tk.Canvas(self.stage, width=512, height=440, background="#2b2b2b", highlightthickness=0)
            self.canvas.pack(fill="both", expand=True)
            self.canvas.bind("<Configure>", lambda e: self.show())
            self.models = None
            self.scene_key = None
            self.scenes = {}
            self.part_rows = {}
            self.tex_rows = {}
            self._orig = {}
            self.build_3d()
            self.info = ttk.Label(right, text="", justify="left", wraplength=560)
            self.info.pack(fill="x", pady=(6, 2))
            self.c_orig = ttk.Checkbutton(right, text="Show the game's own picture", variable=self.show_original,
                                          command=self.on_original)
            self.c_orig.pack(anchor="w")
            Tip(self.c_orig, TIPS["original"])

            namebox = ttk.Frame(right)
            namebox.pack(fill="x", pady=(6, 2))
            self.name_label = ttk.Label(namebox, text="Name in the game:")
            self.name_label.pack(side="left")
            self.name_entry = ttk.Entry(namebox, textvariable=self.name_var, width=34)
            self.name_entry.pack(side="left", padx=6)
            self.name_for = ttk.Label(namebox, text="", foreground="#555")
            self.name_for.pack(side="left")
            self.name_var.trace_add("write", self.on_name)
            Tip(self.name_entry, TIPS["name"])
            Tip(self.name_label, TIPS["name"])

            grid = ttk.Frame(right)            # two rows of three, all the same width, in line
            grid.pack(anchor="w", pady=(6, 4))
            self.b_png = ttk.Button(grid, text="Export PNG...", command=self.export)
            self.b_all = ttk.Button(grid, text="Export all here...", command=self.export_many)
            self.b_rev = ttk.Button(grid, text="Undo import", command=self.revert)
            self.b_imp = ttk.Button(grid, text="Import...", command=self.do_import)
            self.b_dir = ttk.Button(grid, text="Import folder...", command=self.import_folder)
            self.b_brd = ttk.Button(grid, text="Import to all boards...", command=self.import_board_type)
            for n, (b, tip) in enumerate(((self.b_png, "png"), (self.b_all, "all"), (self.b_rev, "undo"),
                                          (self.b_imp, "import"), (self.b_dir, "folder"),
                                          (self.b_brd, "boards"))):
                b.grid(row=n // 3, column=n % 3, sticky="ew", padx=(0, 6), pady=(0, 4))
                Tip(b, TIPS[tip])
            for c in range(3):
                grid.columnconfigure(c, uniform="buttons", minsize=130)
            body.add(right, weight=2)

            bottom = ttk.Frame(root, padding=(8, 6))
            bottom.pack(fill="x", side="bottom", before=body)     # always on show, however small the window
            self.status = ttk.Label(bottom, text="")
            self.status.pack(side="left")
            b = ttk.Button(bottom, text="Save As...", command=self.save_as)
            b.pack(side="right")
            Tip(b, TIPS["save"])
            b = ttk.Button(bottom, text="Clear all changes", command=self.clear_all)
            b.pack(side="right", padx=6)
            Tip(b, TIPS["clear"])

            self.update_buttons()
            self.update_status()
            root.protocol("WM_DELETE_WINDOW", self.on_close)
            self.apply_layout(self.settings.get("layout") or DEFAULT_LAYOUT)
            root.after(1500, self.check_for_update)
            disc = initial_disc or self.settings.get("disc") or find_disc_from_settings(HERE)
            if disc and os.path.exists(disc):
                root.after(100, lambda: self.load_disc(disc))
            else:
                root.after(100, self.ask_disc)

        # ---- disc ------------------------------------------------------------------
        def ask_disc(self):
            path = filedialog.askopenfilename(
                title="Your SSX Tricky (USA) Xbox disc image",
                filetypes=[("Xbox disc image", "*.iso *.xiso"), ("All files", "*.*")])
            if path:
                self.load_disc(path)

        def load_disc(self, path):
            if self.edits and not messagebox.askyesno(TOOL_NAME, "Open another disc? Your unsaved changes are lost."):
                return
            self.disc_label.config(text="Reading %s ..." % os.path.basename(path))
            self.root.config(cursor="watch")
            result = {}

            def work():
                try:
                    result["cat"] = open_disc(path)
                except Exception as e:      # shown to the user
                    result["err"] = str(e)

            th = threading.Thread(target=work, daemon=True)
            th.start()

            def wait():
                if th.is_alive():
                    self.root.after(100, wait)
                    return
                self.root.config(cursor="")
                if "err" in result:
                    self.disc_label.config(text="No game disc open")
                    messagebox.showerror(TOOL_NAME, result["err"])
                    return
                self.catalog = result["cat"]
                self.models = ModelLibrary(self.catalog)
                self.scenes, self.scene_key, self._orig = {}, None, {}
                self.edits, self.notes, self.names, self.meta, self.current = {}, {}, {}, {}, None
                self.settings["disc"] = path
                save_settings(self.settings)
                self.disc_label.config(text=path)
                self.fill_tree()
                self.show()
                self.update_buttons()
                self.update_status()
            wait()

        # ---- tree --------------------------------------------------------------------
        def fill_tree(self):
            t = self.tree
            t.delete(*t.get_children())
            self.node, self.bank_items = {}, {}
            cat = self.catalog
            roots = {k: t.insert("", "end", text=label, open=False)
                     for k, label in (("skin", "Skins"), ("board", "Boards"), ("ui", "UI"))}
            groups = {}
            members = {}               # group item -> [targets]

            def group(key, parent, text):
                if key not in groups:
                    groups[key] = t.insert(parent, "end", text=text)
                    members[groups[key]] = []
                return groups[key]

            for k in roots:
                members[roots[k]] = []
            for r in sorted(cat.refs, key=lambda r: (r.kind, rider_name(r.rider or ""), r.outfit or 99,
                                                    r.part or "", r.target.lower())):
                chain = [roots[r.kind]]
                if r.kind == "ui":
                    parent = roots["ui"]
                    if ":" in r.target:
                        arch = r.target.split(":")[0].split("/")[-1]
                        parent = group(("ui", arch), parent, arch)
                        chain.append(parent)
                    text = r.file_name
                else:
                    parent = group((r.kind, r.rider), roots[r.kind], rider_name(r.rider))
                    chain.append(parent)
                    if r.kind == "skin":
                        parent = group((r.kind, r.rider, r.outfit), parent, r.group_label)
                        chain.append(parent)
                    text = r.label
                item = t.insert(parent, "end", text=text, values=("", ""))
                t.insert(item, "end", text="...")      # filled when opened
                self.node[item] = ("bank", r.target)
                self.bank_items[r.target] = item
                for g in chain:
                    members[g].append(r.target)
            for g, targets in members.items():
                self.node[g] = ("group", targets)

        def on_open(self, _e=None):
            item = self.tree.focus()
            n = self.node.get(item)
            if n and n[0] == "bank":
                self.fill_bank(item, n[1])

        def fill_bank(self, item, target):
            t = self.tree
            kids = t.get_children(item)
            if kids and self.node.get(kids[0]):
                return
            t.delete(*kids)
            ref = self.catalog.ref(target)
            try:
                bank = self.catalog.bank(target)
            except ValueError as e:
                t.insert(item, "end", text="(could not be read: %s)" % e)
                return
            for i, tex in enumerate(bank.textures):
                c = t.insert(item, "end", text=texture_label(ref, tex),
                             values=("%dx%d" % (tex.w, tex.h), tex.format_name))
                self.node[c] = ("tex", target, i)
            self.mark(target)

        def mark(self, target):
            item = self.bank_items.get(target)
            if not item:
                return
            changed = self.edits.get(target, {})
            self.tree.item(item, tags=("changed",) if changed else ())
            for c in self.tree.get_children(item):
                n = self.node.get(c)
                if n and n[0] == "tex":
                    self.tree.item(c, tags=("changed",) if n[2] in changed else ())
            # Every folder above it (outfit, rider, Skins / Boards / UI, an archive)
            # is orange while anything inside it is changed.
            p = self.tree.parent(item)
            while p:
                n = self.node.get(p)
                if n and n[0] == "group":
                    on = any(self.edits.get(t) for t in n[1])
                    self.tree.item(p, tags=("changed",) if on else ())
                p = self.tree.parent(p)

        def on_select(self, _e=None):
            sel = self.tree.selection()
            n = self.node.get(sel[0]) if sel else None
            if n and n[0] == "bank":
                self.fill_bank(sel[0], n[1])
                self.current = (n[1], None)
            elif n and n[0] == "tex":
                self.current = (n[1], n[2])
            elif n and n[0] == "group":
                self.current = ("group", n[1])
            else:
                self.current = None
            self.show_original.set(False)
            self.show()
            self.update_buttons()
            self.update_name()
            # UI pictures have no 3D model: the 2D View comes back on its own, and
            # the 3D View again when an outfit or a board is picked after them.
            ui = self.selection_is_ui()
            if ui and self.mode.get() == "3d":
                self.back_to_3d = True
                self.mode.set("2d")
                self.switch_view()
            elif ui is False and self.back_to_3d and self.mode.get() == "2d":
                self.back_to_3d = False
                self.mode.set("3d")
                self.switch_view()
            elif self.mode.get() == "3d":
                self.update_3d()

        def selection_is_ui(self):
            """True: UI pictures only; False: an outfit's or a board's; None: neither
            (nothing, or a mix such as the top of the list)."""
            if not self.catalog or not self.current:
                return None
            if self.current[0] == "group":
                kinds = {self.catalog.ref(t).kind for t in self.current[1] if self.catalog.ref(t)}
            else:
                ref = self.catalog.ref(self.current[0])
                kinds = {ref.kind} if ref else set()
            if kinds == {"ui"}:
                return True
            return False if kinds and "ui" not in kinds else None

        def on_original(self):
            self.show()
            self.views_changed()

        def selected_ref(self):
            if self.current and self.current[0] != "group":
                return self.catalog.ref(self.current[0])
            return None

        # ---- the name in the game --------------------------------------------------------
        def update_name(self):
            ref = self.selected_ref()
            item = None
            if ref is None and self.current and self.current[0] == "group":
                items = {self.catalog.ref(t).item for t in self.current[1]}
                if len(items) == 1:
                    item = items.pop()
            elif ref is not None:
                item = ref.item
            if item and (item[0] == "ui" or not item[2]):
                item = None                    # UI, heads and helmets: no name of their own
            self.name_item = None
            self.name_var.set(self.names.get(item, "") if item else "")
            self.name_item = item
            if item:
                game, btype = self.catalog.item_game_name(item)
                self.name_entry.state(["!disabled"])
                self.name_for.config(text="for %s%s" % (item_label(item, game), ", " + btype if btype else ""))
            else:
                self.name_entry.state(["disabled"])
                self.name_for.config(text="(pick an outfit or a board)")

        def on_name(self, *_a):
            if self.name_item:
                v = self.name_var.get()
                if v.strip():
                    self.names[self.name_item] = v
                else:
                    self.names.pop(self.name_item, None)

        # ---- preview -------------------------------------------------------------------
        def picture(self):
            """(rgba, tex, ref, changed) of the selected texture, or None."""
            if not self.current or self.current[0] == "group" or self.current[1] is None:
                return None
            target, i = self.current
            tex = self.catalog.bank(target).textures[i]
            new = self.edits.get(target, {}).get(i)
            if new is not None and not self.show_original.get():
                return new, tex, self.catalog.ref(target), True
            return tex.rgba(), tex, self.catalog.ref(target), new is not None

        def show(self):
            c = self.canvas
            c.delete("all")
            cw, ch = max(c.winfo_width(), 64), max(c.winfo_height(), 64)
            p = self.picture() if self.catalog else None
            if not p:
                msg = "Open your SSX Tricky Xbox disc image to start." if not self.catalog else \
                      "Pick a texture on the left."
                if self.current and self.current[0] == "group":
                    n = sum(len(self.edits.get(t, {})) for t in self.current[1])
                    msg = "%d texture files here%s.\n\"Export all here...\" saves all their pictures." % (
                        len(self.current[1]), ", %d pictures changed" % n if n else "")
                elif self.current and self.current[1] is None:
                    ref = self.catalog.ref(self.current[0])
                    msg = "%s\n%d pictures. Open it to see them." % (
                        ref.target, len(self.catalog.bank(ref.target).textures))
                c.create_text(cw // 2, ch // 2, text=msg, fill="#ccc", justify="center")
                self.info.config(text="")
                return
            rgba, tex, ref, changed = p
            h, w = rgba.shape[:2]
            scale = min((cw - 16) / w, (ch - 16) / h, 4.0)
            dw, dh = max(1, int(w * scale)), max(1, int(h * scale))
            im = Image.fromarray(rgba, "RGBA").resize((dw, dh), Image.NEAREST if scale >= 1 else Image.LANCZOS)
            board = Image.new("RGBA", (dw, dh), (200, 200, 200, 255))
            sq = 8
            dark = Image.new("RGBA", (sq, sq), (150, 150, 150, 255))
            for y in range(0, dh, sq):
                for x in range((y // sq) % 2 * sq, dw, 2 * sq):
                    board.paste(dark, (x, y))
            board.alpha_composite(im)
            self._photo = ImageTk.PhotoImage(board)
            c.create_image(cw // 2, ch // 2, image=self._photo)
            lines = ["%s  -  %s" % (ref.target, texture_label(ref, tex)),
                     "Game: %dx%d %s" % (tex.w, tex.h, tex.format_name)]
            if changed:
                i = self.current[1]
                mine = self.edits[ref.target][i]
                note = self.notes.get((ref.target, i))
                lines.append("Changed: your picture, %dx%d%s" % (mine.shape[1], mine.shape[0],
                                                                 "; " + note if note else ""))
                lines.append(self.shared_note(ref.target, i))
            self.info.config(text="\n".join(x for x in lines if x))

        def shared_note(self, target, i):
            key = ("shared", target, i)
            if key not in self.notes:
                shared = self.catalog.shared_with(target, i)
                note = ""
                if shared:
                    names = ", ".join("%s %s" % (r.file_name, self.catalog.bank(r.target).textures[k].tag)
                                      for r, k in shared[:6])
                    more = " and %d more" % (len(shared) - 6) if len(shared) > 6 else ""
                    note = ("The game uses this same picture on %s%s: while this package is used, "
                            "they change too." % (names, more))
                self.notes[key] = note
            return self.notes[key]

        def update_buttons(self):
            tex = bool(self.current and self.current[0] != "group" and self.current[1] is not None)
            many = bool(self.current)
            changed = tex and self.current[1] in self.edits.get(self.current[0], {})
            for b, on in ((self.b_png, tex), (self.b_imp, tex), (self.b_rev, changed),
                          (self.b_all, many), (self.b_dir, bool(self.catalog)), (self.b_brd, bool(self.catalog))):
                b.state(["!disabled"] if on else ["disabled"])
            self.c_orig.state(["!disabled"] if changed else ["disabled"])

        def update_status(self):
            n = sum(len(v) for v in self.edits.values())
            if not n:
                self.status.config(text="No changes")
                return
            files = sum(1 for v in self.edits.values() if v)
            items = group_items(self.catalog, self.edits)
            parts = []
            for kind, word in (("skin", "outfit"), ("board", "board")):
                k = sum(1 for i in items if i[0] == kind)
                if k:
                    parts.append("%d %s%s" % (k, word, "" if k == 1 else "s"))
            if ("ui", "", 0) in items:
                parts.append("UI")
            self.status.config(text="%d picture%s changed in %d file%s: %s" % (
                n, "" if n == 1 else "s", files, "" if files == 1 else "s", ", ".join(parts)))

        def changed_all(self, targets):
            for t in targets:
                self.mark(t)
            self.show()
            self.update_buttons()
            self.update_status()
            self.views_changed()

        # ---- the 3D view --------------------------------------------------------------
        def build_3d(self):
            """The 3D view's frame (shown by switch_view): one or two model windows,
            each with its own Default / Top / Bottom view, and the lists of the
            model's parts and pictures. Every divider can be dragged."""
            f = self.frame3d = ttk.Frame(self.stage)
            bar = ttk.Frame(f)
            bar.pack(fill="x", pady=(0, 4))
            self.two_windows = tk.BooleanVar(value=False)
            self.stacked = tk.BooleanVar(value=False)
            # Two buttons, each naming what a click changes to.
            self.b_split = ttk.Button(bar, width=12, command=lambda: self.flip(self.two_windows, self.on_two_windows))
            self.b_split.pack(side="left", padx=(0, 4))
            Tip(self.b_split, TIPS["windows"])
            self.b_orient = ttk.Button(bar, width=12, command=lambda: self.flip(self.stacked, self.on_stacked))
            self.b_orient.pack(side="left", padx=(0, 4))
            Tip(self.b_orient, TIPS["orient"])
            self.wire = tk.BooleanVar(value=False)
            c = ttk.Checkbutton(bar, text="Wireframe", variable=self.wire, command=self.on_wire)
            c.pack(side="left", padx=(8, 0))
            Tip(c, TIPS["wire"])

            self.split3d = ttk.PanedWindow(f, orient="horizontal")
            self.split3d.pack(fill="both", expand=True)
            self.views_host = ttk.Frame(self.split3d)
            self.views_split = {o: ttk.PanedWindow(self.views_host, orient=o) for o in ("horizontal", "vertical")}
            self.views_split["horizontal"].pack(fill="both", expand=True)
            self.side = ttk.Frame(self.split3d)
            self.side_split = ttk.PanedWindow(self.side, orient="vertical")
            self.side_split.pack(fill="both", expand=True)
            box = ttk.Frame(self.side_split)
            ttk.Label(box, text="Parts").pack(anchor="w")
            self.parts_list = ttk.Treeview(box, show="tree", selectmode="browse", height=8)
            self.parts_list.pack(fill="both", expand=True)
            self.parts_list.bind("<ButtonRelease-1>", self.on_part_click)
            self.parts_list.bind("<Double-1>", self.on_part_double)
            Tip(self.parts_list, TIPS["parts"])
            self.side_split.add(box, weight=1)
            box = ttk.Frame(self.side_split)
            ttk.Label(box, text="Pictures").pack(anchor="w", pady=(4, 0))
            self.tex_list = ttk.Treeview(box, show="tree", selectmode="browse", height=8)
            self.tex_list.pack(fill="both", expand=True)
            self.tex_list.bind("<ButtonRelease-1>", self.on_tex_click)
            self.tex_list.bind("<Double-1>", self.on_tex_double)
            Tip(self.tex_list, TIPS["textures3d"])
            self.side_split.add(box, weight=1)
            self.hidden_textures = set()        # (target, tag) shown off, in every window
            self.panes = [self.make_pane({"skin": "Default", "board": "Default"}),
                          self.make_pane({"skin": "Back", "board": "Bottom"})]
            self.place_3d()

        def make_pane(self, names):
            """One model window: its view buttons over it (a rider's or a board's)."""
            p = types.SimpleNamespace(view=None, scene=None, kind=None, buttons=[], last_kind=None, cams={},
                                      kind_var={})
            p.names = dict(names)               # its view of a rider and of a board
            p.frame = ttk.Frame(self.views_host)
            row = ttk.Frame(p.frame)
            row.pack(fill="x", pady=(0, 3))
            p.head = ttk.Frame(row)
            p.head.pack(side="left")
            p.var = tk.StringVar()
            self.pane_kind(p, "skin")
            p.holder = tk.Frame(p.frame, background="#2a2a2b", width=200, height=160)
            p.holder.pack(fill="both", expand=True)
            p.message = tk.Label(p.holder, text="", background="#2a2a2b", foreground="#ccc",
                                 justify="center", wraplength=380)
            return p

        def pane_kind(self, p, kind):
            """A rider gets Default / Front / Back / Left / Right, a board Default / Top / Bottom."""
            if p.kind == kind:
                return
            if p.kind:
                p.kind_var[p.kind] = p.var.get()     # the lit button (none when turned by hand)
            p.kind = kind
            for b in p.buttons:
                b.destroy()
            p.buttons = []
            # In a grid of equal columns that may shrink: all the buttons stay on show
            # (narrower) when the window is narrow.
            for c in range(6):
                p.head.columnconfigure(c, weight=0, uniform="")
            for c in range(len(VIEW_SETS[kind])):
                p.head.columnconfigure(c, weight=1, uniform="views")
            for n, name in enumerate(VIEW_SETS[kind]):
                b = ttk.Radiobutton(p.head, text=name, value=name, variable=p.var, style="View.TRadiobutton", width=-6,
                                    command=lambda p=p, n=name: self.on_view_button(p, n))
                b.grid(row=0, column=n, sticky="ew", padx=(0, 2))
                Tip(b, TIPS["view_" + name.lower()])
                p.buttons.append(b)
            if p.names.get(kind) not in VIEW_SETS[kind]:
                p.names[kind] = "Default"
            p.var.set(p.names[kind])

        def on_view_button(self, p, name):
            p.names[p.kind] = name
            if p.view is not None:
                p.view.set_view(name)

        def place_3d(self, arrange_only=False):
            """Puts the windows and the lists in place (only what
            moved is taken out and put back, so the dividers stay where they are)."""
            order = [(self.side, 1), (self.views_host, 4)]
            if not self.lists_left.get():
                order.reverse()
            if [str(w) for w in self.split3d.panes()] != [str(w) for w, _ in order]:
                for w in self.split3d.panes():
                    self.split3d.forget(w)
                for w, weight in order:
                    self.split3d.add(w, weight=weight)
            self.placed["lists_left"] = self.lists_left.get()
            if arrange_only:
                return
            orient = "vertical" if self.stacked.get() else "horizontal"
            count = 2 if self.two_windows.get() else 1
            want = [p.frame for p in self.panes[:count]]
            pw = self.views_split[orient]
            if not pw.winfo_ismapped() or [str(w) for w in pw.panes()] != [str(w) for w in want]:
                for other in self.views_split.values():
                    for w in other.panes():
                        other.forget(w)
                    other.pack_forget()
                pw.pack(fill="both", expand=True)
                for w in want:
                    pw.add(w, weight=1)
            self.b_split.config(text="Single View" if count == 2 else "Split View")
            self.b_orient.config(text="Horizontal" if self.stacked.get() else "Vertical")
            self.b_orient.state(["!disabled"] if count == 2 else ["disabled"])   # only with two views
            if self.mode.get() == "3d" and not self._applying:
                self.root.update_idletasks()
                self.update_3d()

        def flip(self, var, then):
            var.set(not var.get())
            then()

        def on_two_windows(self):
            self.remember_sashes()
            self.place_3d()
            self.sashes["windows"] = 0.5
            self.root.after(30, self.apply_sashes)

        def on_stacked(self):
            self.remember_sashes()
            self.place_3d()
            self.sashes["windows"] = 0.5
            self.root.after(30, self.apply_sashes)

        def shown_panes(self):
            return self.panes[:2 if self.two_windows.get() else 1]

        def live_views(self):
            return [p.view for p in self.shown_panes() if p.view is not None and not p.view.error]

        def views_changed(self):
            """The pictures may have changed: every window wears them again."""
            if self.mode.get() == "3d":
                for v in self.live_views():
                    v.pictures_changed()

        def pane_message(self, p, text):
            if p.view is not None:
                p.view.pack_forget()
            p.message.config(text=text)
            p.message.place(relx=0.5, rely=0.5, anchor="center")

        def make_view(self, p):
            """A window's OpenGL view, made the first time it is shown; None (and a
            message) when OpenGL cannot be used here."""
            if p.view is not None:
                return p.view
            import viewer3d
            if viewer3d.GL_ERROR:
                self.pane_message(p, "The 3D view needs PyOpenGL and pyopengltk.\n\n"
                                     "Start the tool with texture-tool.cmd to install them, or run:\n"
                                     "python -m pip install PyOpenGL pyopengltk\n\n(%s)" % viewer3d.GL_ERROR)
                return None
            v = p.view = viewer3d.ModelView(p.holder, on_pick=self.on_pick,
                                            on_error=lambda msg, p=p: self.on_gl_error(p, msg),
                                            width=200, height=120)
            v.hidden_textures = self.hidden_textures
            v.wireframe = self.wire.get()
            v.view_name = p.names[p.kind]
            v.on_turn = lambda p=p: p.var.set("")      # turned by hand: no view button is lit
            return v

        def on_gl_error(self, p, msg):
            self.pane_message(p, "The 3D view cannot be shown on this computer.\n\n%s\n\n"
                                 "Updating the graphics driver usually helps. The 2D view works as before." % msg)

        def on_view_mode(self):
            self.back_to_3d = False         # chosen by hand
            self.switch_view()

        def switch_view(self):
            if self.mode.get() == "3d":
                self.b_shot.pack(anchor="e", padx=(4, 0), pady=(4, 0), fill="x")
                self.canvas.pack_forget()
                self.frame3d.pack(fill="both", expand=True)
                self.root.update_idletasks()
                self.apply_sashes()
                self.update_3d()
            else:
                if not self._applying:
                    self.remember_sashes()
                self.frame3d.pack_forget()
                self.b_shot.pack_forget()
                self.canvas.pack(fill="both", expand=True)
                self.view_title.config(text="")
                self.show()

        def on_wire(self):
            for p in self.panes:
                if p.view is not None:
                    p.view.wireframe = self.wire.get()
                    p.view.refresh()

        def scene_ref(self):
            """The texture bank whose model is shown: the selected one, or the only
            outfit or board of a selected group."""
            ref = self.selected_ref()
            if ref is None and self.current and self.current[0] == "group" and self.catalog:
                refs = [self.catalog.ref(t) for t in self.current[1]]
                items = {r.item for r in refs}
                if len(items) == 1:
                    ref = refs[0]
            return ref

        def picture3d(self, target, tag):
            """The picture a model wears: yours when imported (and not hidden by
            "Show the game's own picture"), else the game's."""
            bank = self.catalog.bank(target)
            for i, t in enumerate(bank.textures):
                if t.tag == tag:
                    mine = self.edits.get(target, {}).get(i)
                    if mine is not None and not self.show_original.get():
                        return mine
                    if (target, i) not in self._orig:
                        self._orig[(target, i)] = t.rgba()
                    return self._orig[(target, i)]
            return None

        def update_3d(self):
            ref = self.scene_ref() if self.catalog else None
            if ref is None or ref.kind == "ui":
                key, scene, why = None, None, ("Open your SSX Tricky Xbox disc image to start." if not self.catalog
                                               else "Pick an outfit's or a board's texture on the left.\n"
                                                    "UI pictures have no 3D model.")
            else:
                key = (ref.kind, ref.rider, ref.outfit if ref.kind == "board" else (ref.outfit or 1))
                if key not in self.scenes:
                    self.root.config(cursor="watch")
                    self.root.update_idletasks()
                    try:
                        self.scenes[key] = self.models.scene_for(ref)
                    except Exception as e:      # an unreadable model: said, never fatal
                        self.scenes[key] = (None, "The model could not be read: %s" % e)
                    finally:
                        self.root.config(cursor="")
                scene, why = self.scenes[key]
            self.view_title.config(text=scene.title if scene else "")
            if self.scene_key != key:
                self.scene_key = key
                self.fill_3d_lists(scene)
            for p in self.shown_panes():
                if scene:
                    self.pane_kind(p, scene.kind)
                for b in p.buttons:
                    b.state(["!disabled"] if scene else ["disabled"])
                view = self.make_view(p)
                if view is None:
                    continue
                if scene is None:
                    p.scene = None
                    self.pane_message(p, why)
                    continue
                if view.error:
                    self.on_gl_error(p, view.error)
                    continue
                p.message.place_forget()
                if not view.winfo_ismapped():
                    view.pack(fill="both", expand=True)
                if p.scene is not scene:
                    # Another outfit or board of the same kind: the camera stays where
                    # it was (turned, zoomed, moved). A rider after a board (or the
                    # other way) starts from the window's own view.
                    # (Each kind's camera is kept for when that kind comes back.)
                    if p.last_kind and p.last_kind != scene.kind:
                        p.cams[p.last_kind] = view.get_camera()
                    keep = p.last_kind == scene.kind
                    back = None if keep else p.cams.get(scene.kind)
                    p.scene, p.last_kind = scene, scene.kind
                    if not keep and not back:
                        p.var.set(p.names[scene.kind])
                        view.view_name = p.names[scene.kind]
                    view.set_scene(scene, self.picture3d, keep_view=keep)
                    if back:
                        view.set_camera(back)
                        p.var.set(p.kind_var.get(scene.kind, ""))
                else:
                    view.pictures_changed()

        def fill_3d_lists(self, scene):
            self.parts_list.delete(*self.parts_list.get_children())
            self.tex_list.delete(*self.tex_list.get_children())
            self.part_rows, self.tex_rows = {}, {}
            if not scene:
                return
            for part in scene.parts:
                row = self.parts_list.insert("", "end", text=("☑ " if part.shown else "☐ ") + part.label)
                self.part_rows[row] = part
            hidden = self.hidden_textures
            for key in scene.texture_keys():
                target, tag = key
                label = "%s  (%s)" % (tag_name(tag), self.catalog.ref(target).file_name)
                row = self.tex_list.insert("", "end", text=("☐ " if key in hidden else "☑ ") + label)
                self.tex_rows[row] = (key, label)

        def on_part_click(self, e):
            row = self.parts_list.identify_row(e.y)
            part = self.part_rows.get(row)
            if not part:
                return
            if e.x < 40:                         # on its box: shown / hidden
                part.shown = not part.shown
                self.parts_list.item(row, text=("☑ " if part.shown else "☐ ") + part.label)
            for v in self.live_views():
                v.selected = part
                v.parts_changed()


        def on_part_double(self, e):
            part = self.part_rows.get(self.parts_list.identify_row(e.y))
            if part and part.textures.get("color"):
                self.select_texture(*part.textures["color"])

        def on_tex_click(self, e):
            row = self.tex_list.identify_row(e.y)
            if row not in self.tex_rows or e.x >= 40:
                return
            key, label = self.tex_rows[row]
            hidden = self.hidden_textures
            if key in hidden:
                hidden.discard(key)
            else:
                hidden.add(key)
            self.tex_list.item(row, text=("\u2610 " if key in hidden else "\u2611 ") + label)
            for v in self.live_views():
                v.refresh()

        def on_tex_double(self, e):
            row = self.tex_list.identify_row(e.y)
            if row in self.tex_rows:
                self.select_texture(*self.tex_rows[row][0])

        def on_pick(self, part):
            """A click on the model: its part is selected in the list (and in every
            window's wireframe) and its picture on the left."""
            for v in self.live_views():
                v.select(part)
            for row, p in self.part_rows.items():
                if p is part:
                    self.parts_list.selection_set(row)
                    self.parts_list.see(row)
            if part is None:
                self.parts_list.selection_remove(*self.parts_list.selection())
            elif part.textures.get("color"):
                self.select_texture(*part.textures["color"])

        def select_texture(self, target, tag):
            """Selects a picture in the list on the left (opening the way to it)."""
            item = self.bank_items.get(target)
            if not item:
                return
            self.fill_bank(item, target)
            p = self.tree.parent(item)
            while p:
                self.tree.item(p, open=True)
                p = self.tree.parent(p)
            self.tree.item(item, open=True)
            for c in self.tree.get_children(item):
                n = self.node.get(c)
                if n and n[0] == "tex" and self.catalog.bank(target).textures[n[2]].tag == tag:
                    self.tree.selection_set(c)
                    self.tree.see(c)
                    return

        # ---- the layout ---------------------------------------------------------------------
        # How the window is laid out (its size, 2D or 3D, the 3D windows and their
        # views, where every divider is) is kept when the tool is closed and is
        # back the next time.
        def fraction(self, pw):
            horizontal = str(pw.cget("orient")) == "horizontal"
            size = pw.winfo_width() if horizontal else pw.winfo_height()
            if size <= 1 or len(pw.panes()) < 2:
                return None
            return max(0.05, min(0.95, pw.sashpos(0) / size))

        def set_fraction(self, pw, frac):
            horizontal = str(pw.cget("orient")) == "horizontal"
            size = pw.winfo_width() if horizontal else pw.winfo_height()
            if size > 1 and len(pw.panes()) >= 2 and frac is not None:
                pw.sashpos(0, int(size * max(0.05, min(0.95, frac))))

        def remember_sashes(self):
            """Where the dividers are now (those on show)."""
            f = self.fraction(self.body)
            if f is not None:
                self.sashes["tree"] = 1 - f if self.placed["tree_right"] else f
            if self.mode.get() == "3d" and self.frame3d.winfo_ismapped():
                f = self.fraction(self.split3d)
                if f is not None:
                    self.sashes["lists"] = f if self.placed["lists_left"] else 1 - f
                f = self.fraction(self.side_split)
                if f is not None:
                    self.sashes["parts"] = f
                if self.two_windows.get():
                    f = self.fraction(self.views_split["vertical" if self.stacked.get() else "horizontal"])
                    if f is not None:
                        self.sashes["windows"] = f

        def apply_sashes(self):
            self.root.update_idletasks()
            s = self.sashes
            if "tree" in s:
                self.set_fraction(self.body, 1 - s["tree"] if self.tree_right.get() else s["tree"])
            if self.mode.get() == "3d":
                if "lists" in s:
                    self.set_fraction(self.split3d, s["lists"] if self.lists_left.get() else 1 - s["lists"])
                if "parts" in s:
                    self.set_fraction(self.side_split, s["parts"])
                if "windows" in s and self.two_windows.get():
                    self.set_fraction(self.views_split["vertical" if self.stacked.get() else "horizontal"],
                                      s["windows"])

        def capture_layout(self):
            self.remember_sashes()
            zoomed = False
            try:
                zoomed = self.root.state() == "zoomed" or bool(self.root.attributes("-zoomed"))
            except tk.TclError:
                pass
            if not zoomed:
                self.normal_geometry = self.root.geometry()
            return {
                "geometry": getattr(self, "normal_geometry", None) or self.root.geometry(),
                "zoomed": zoomed,
                "mode": self.mode.get(),
                "tree_right": self.tree_right.get(),
                "lists_left": self.lists_left.get(),
                "two_windows": self.two_windows.get(),
                "stacked": self.stacked.get(),
                "views": [dict(p.names) for p in self.panes],
                "wireframe": self.wire.get(),
                "sashes": dict(self.sashes),
            }

        def apply_layout(self, layout):
            L = dict(DEFAULT_LAYOUT)
            L.update(layout or {})
            try:
                if sys.platform == "win32":
                    self.root.state("normal")
                else:
                    self.root.attributes("-zoomed", False)
                if L.get("geometry"):
                    self.root.geometry(L["geometry"])
                    self.normal_geometry = L["geometry"]
                if L.get("zoomed"):
                    if sys.platform == "win32":
                        self.root.state("zoomed")
                    else:
                        self.root.attributes("-zoomed", True)
            except tk.TclError:
                pass
            self.tree_right.set(False)          # (the panels' sides are not offered any more)
            self.lists_left.set(False)
            self.two_windows.set(bool(L.get("two_windows")))
            self.stacked.set(bool(L.get("stacked")))
            self.wire.set(bool(L.get("wireframe")))
            for p, names in zip(self.panes, L.get("views") or []):
                if not isinstance(names, dict):    # an older layout: one name for both
                    names = {"skin": names, "board": names}
                for kind in ("skin", "board"):
                    if names.get(kind) in VIEW_SETS[kind]:
                        p.names[kind] = names[kind]
                p.var.set(p.names[p.kind])
                if p.view is not None:
                    p.view.view_name = p.names[p.kind]
                    if p.view.scene:
                        p.view.set_view(p.view.view_name)
            self.on_wire()
            for w in self.body.panes():
                self.body.forget(w)
            order = ((self.left, 1), (self.right, 2))
            for w, weight in (order[::-1] if self.tree_right.get() else order):
                self.body.add(w, weight=weight)
            self.placed["tree_right"] = self.tree_right.get()
            mode = L.get("mode") if L.get("mode") in ("2d", "3d") else "2d"
            self.mode.set(mode)
            self._applying = True               # the dividers move while the panels go in: not remembered
            try:
                self.place_3d()
                self.switch_view()
            finally:
                self._applying = False
            self.sashes = dict(DEFAULT_LAYOUT["sashes"])
            self.sashes.update(L.get("sashes") or {})
            self.root.after(150, self.apply_sashes)

        def on_close(self):
            try:
                self.settings["layout"] = self.capture_layout()
                save_settings(self.settings)
            finally:
                self.root.destroy()

        def save_screenshot(self):
            """The 3D View as a PNG with a see-through background: each window's
            model cut to its size, the two of a Split View side by side or one
            above the other, as they are shown."""
            shots = []
            for p in self.shown_panes():
                if p.view is None or p.view.error or not p.view.scene:
                    continue
                a = p.view.screenshot_rgba()
                if a is None:
                    continue
                ys, xs = np.nonzero(a[..., 3] > 0)
                if len(xs):
                    m = 12
                    a = a[max(0, ys.min() - m):ys.max() + m + 1, max(0, xs.min() - m):xs.max() + m + 1]
                shots.append(a)
            if not shots:
                messagebox.showinfo(TOOL_NAME, "There is no model on show to save: pick an outfit's or a board's "
                                               "texture on the left.")
                return
            if len(shots) == 1:
                pic = shots[0]
            elif self.stacked.get():
                w = max(a.shape[1] for a in shots)
                pic = np.zeros((sum(a.shape[0] for a in shots), w, 4), np.uint8)
                y = 0
                for a in shots:
                    x = (w - a.shape[1]) // 2
                    pic[y:y + a.shape[0], x:x + a.shape[1]] = a
                    y += a.shape[0]
            else:
                h = max(a.shape[0] for a in shots)
                pic = np.zeros((h, sum(a.shape[1] for a in shots), 4), np.uint8)
                x = 0
                for a in shots:
                    y = (h - a.shape[0]) // 2
                    pic[y:y + a.shape[0], x:x + a.shape[1]] = a
                    x += a.shape[1]
            title = self.view_title.cget("text") or "model"
            name = "".join(c if c.isalnum() or c in " -_()'," else "_" for c in title).strip() or "model"
            path = filedialog.asksaveasfilename(
                title="Save a 3D screenshot", initialdir=self.last_dir("shot_dir"), initialfile=name + ".png",
                defaultextension=".png", filetypes=[("PNG", "*.png")])
            if not path:
                return
            try:
                Image.fromarray(pic, "RGBA").save(path)
            except OSError as e:
                messagebox.showerror(TOOL_NAME, "The screenshot could not be saved:\n%s" % e)
                return
            self.remember("shot_dir", os.path.dirname(path))
            self.status.config(text="Screenshot saved: %s" % os.path.basename(path))

        # ---- export / import -------------------------------------------------------------
        def last_dir(self, key):
            d = self.settings.get(key)
            return d if d and os.path.isdir(d) else os.path.expanduser("~")

        def remember(self, key, folder):
            self.settings[key] = folder
            save_settings(self.settings)

        def export(self):
            p = self.picture()
            if not p:
                return
            rgba, tex, ref, _ = p
            path = filedialog.asksaveasfilename(
                title="Export picture", initialdir=self.last_dir("export_dir"),
                initialfile=export_name(ref, tex) + ".png", defaultextension=".png", filetypes=[("PNG", "*.png")])
            if not path:
                return
            self.remember("export_dir", os.path.dirname(path))
            try:
                save_picture(rgba, tex, path)
            except OSError as e:
                messagebox.showerror(TOOL_NAME, str(e))

        def export_many(self):
            if not self.current:
                return
            targets = self.current[1] if self.current[0] == "group" else [self.current[0]]
            folder = filedialog.askdirectory(title="Export every picture of the %d file%s here to" % (
                len(targets), "" if len(targets) == 1 else "s"), initialdir=self.last_dir("export_dir"))
            if not folder:
                return
            self.remember("export_dir", folder)
            self.root.config(cursor="watch")
            self.root.update()
            n = 0
            try:
                for target in targets:
                    ref = self.catalog.ref(target)
                    for i, tex in enumerate(self.catalog.bank(target).textures):
                        rgba = self.edits.get(target, {}).get(i)
                        Image.fromarray(tex.rgba() if rgba is None else rgba, "RGBA").save(
                            os.path.join(folder, export_name(ref, tex) + ".png"))
                        n += 1
            except (OSError, ValueError) as e:
                messagebox.showerror(TOOL_NAME, str(e))
                return
            finally:
                self.root.config(cursor="")
            messagebox.showinfo(TOOL_NAME, "%d pictures saved in %s\n\nEdit the ones you want, then use "
                                           "\"Import folder...\" to bring them all back." % (n, folder))

        def do_import(self):
            if not self.current or self.current[0] == "group" or self.current[1] is None:
                return
            target, i = self.current
            tex = self.catalog.bank(target).textures[i]
            path = filedialog.askopenfilename(title="Import your picture for %s" % tex.tag,
                                              initialdir=self.last_dir("import_dir"), filetypes=IMAGE_TYPES)
            if not path:
                return
            self.remember("import_dir", os.path.dirname(path))
            try:
                rgba = read_picture(path)
            except Exception as e:
                messagebox.showerror(TOOL_NAME, "%s could not be read:\n%s" % (os.path.basename(path), e))
                return
            rgba, note = fit_picture(rgba, tex)
            self.edits.setdefault(target, {})[i] = rgba
            self.notes[(target, i)] = note
            self.show_original.set(False)
            self.changed_all([target])

        def import_folder(self):
            if not self.catalog:
                return
            folder = filedialog.askdirectory(title="A folder of your pictures, named as \"Export all here...\" "
                                                   "names them", initialdir=self.last_dir("import_dir"))
            if not folder:
                return
            self.remember("import_dir", folder)
            self.root.config(cursor="watch")
            self.root.update()
            done, same, bad = [], 0, []
            try:
                found, unknown = match_folder(self.catalog, folder)
                for path, ref, i in found:
                    tex = self.catalog.bank(ref.target).textures[i]
                    try:
                        rgba = read_picture(path)
                    except Exception as e:
                        bad.append("%s: %s" % (os.path.basename(path), e))
                        continue
                    if rgba.shape == (tex.h, tex.w, 4) and np.array_equal(rgba, tex.rgba()):
                        same += 1                  # exported and not changed
                        continue
                    rgba, note = fit_picture(rgba, tex)
                    self.edits.setdefault(ref.target, {})[i] = rgba
                    self.notes[(ref.target, i)] = note
                    done.append(ref.target)
            finally:
                self.root.config(cursor="")
            self.changed_all(set(done))
            lines = ["%d picture%s imported." % (len(done), "" if len(done) == 1 else "s")]
            if same:
                lines.append("%d skipped: the same as the game's." % same)
            if unknown:
                lines.append("%d not matched to a texture (their names are not as Export names them):\n  %s" % (
                    len(unknown), "\n  ".join(os.path.basename(u) for u in unknown[:8]) +
                    ("\n  ..." if len(unknown) > 8 else "")))
            if bad:
                lines.append("%d could not be read:\n  %s" % (len(bad), "\n  ".join(bad[:5])))
            messagebox.showinfo(TOOL_NAME, "\n\n".join(lines))

        # ---- updates ------------------------------------------------------------------
        # A released copy looks for a newer release on GitHub once a day, in the
        # background; a development copy (no version.txt) never does.
        def check_for_update(self, force=False):
            today = time.strftime("%Y-%m-%d")
            if not self.version or (not force and self.settings.get("update_checked") == today):
                return
            self.settings["update_checked"] = today
            save_settings(self.settings)
            found = {}

            def work():
                try:
                    found["release"] = updates.latest_release()
                except updates.UpdateError:
                    found["release"] = None    # offline: tried again tomorrow

            def wait():
                if worker.is_alive():
                    self.root.after(300, wait)
                    return
                r = found.get("release")
                if r and updates.is_newer(r["version"], self.version):
                    self.release = r
                    self.update_label.config(text="Version %s of the texture tool is out (you have %s)."
                                                 % (r["version"], self.version))
                    self.update_bar.pack(fill="x", after=self.topbar)

            worker = threading.Thread(target=work, daemon=True)
            worker.start()
            self.root.after(300, wait)

        def hide_update(self):
            self.update_bar.pack_forget()

        def show_release(self):
            import webbrowser
            webbrowser.open(self.release["page"] if self.release else updates.RELEASES_PAGE)

        def install_update(self):
            r = self.release
            if not r or not messagebox.askyesno(
                    TOOL_NAME, "Download version %s and put it in place of this one?\n\nYour settings are kept. "
                               "Save your work first: the tool starts again afterwards." % r["version"]):
                return
            self.update_label.config(text="Downloading version %s..." % r["version"])
            self.root.config(cursor="watch")
            result = {}

            def work():
                try:
                    updates.install(r, HERE)
                except Exception as e:
                    result["error"] = str(e)

            def wait():
                if worker.is_alive():
                    self.root.after(300, wait)
                    return
                self.root.config(cursor="")
                if "error" in result:
                    self.update_label.config(text="The update did not work: %s" % result["error"])
                    return
                messagebox.showinfo(TOOL_NAME,
                                    "Version %s is installed. The tool starts again now." % r["version"])
                import subprocess
                subprocess.Popen([sys.executable, os.path.join(HERE, "texturetool.py")], cwd=HERE)
                self.on_close()

            worker = threading.Thread(target=work, daemon=True)
            worker.start()
            self.root.after(300, wait)

        # ---- one picture on every board of a type ----------------------------------------
        def boards_of_type(self, board_type):
            """Every rider's board file of this type (Alpine, Freestyle or BX), as
            the game's own board list gives it."""
            return [r for r in self.catalog.refs if r.kind == "board" and r.board_type == board_type]

        def import_board_type(self):
            if self.catalog:
                BoardTypeDialog(self.root, self)

        def put_on_boards(self, board_type, tag, rgba):
            """Puts the picture `rgba` on texture `tag` ("bord" or "bd_g") of every
            board of `board_type`. Returns how many boards it went on."""
            done = []
            for ref in self.boards_of_type(board_type):
                bank = self.catalog.bank(ref.target)
                for i, tex in enumerate(bank.textures):
                    if tex.tag == tag:
                        picture, note = fit_picture(rgba, tex)
                        self.edits.setdefault(ref.target, {})[i] = picture
                        self.notes[(ref.target, i)] = note
                        done.append(ref.target)
            self.show_original.set(False)
            self.changed_all(set(done))
            return len(done)

        def name_boards(self, board_type, name):
            """The name the game shows for every board of `board_type` ("" puts the
            game's own names back). Returns how many boards."""
            refs = self.boards_of_type(board_type)
            for ref in refs:
                if name:
                    self.names[ref.item] = name
                else:
                    self.names.pop(ref.item, None)
            self.update_name()                 # the name box of the board selected, if it is one of them
            return len(refs)

        def take_off_boards(self, board_type, tag):
            """The game's own picture back on texture `tag` of every board of
            `board_type`. Returns how many boards had one of yours."""
            done = []
            for ref in self.boards_of_type(board_type):
                bank = self.catalog.bank(ref.target)
                mine = self.edits.get(ref.target, {})
                for i, tex in enumerate(bank.textures):
                    if tex.tag == tag and i in mine:
                        del mine[i]
                        done.append(ref.target)
                if not mine:
                    self.edits.pop(ref.target, None)
            self.changed_all(set(done))
            return len(done)

        def revert(self):
            if not self.current or self.current[0] == "group" or self.current[1] is None:
                return
            target, i = self.current
            self.edits.get(target, {}).pop(i, None)
            if not self.edits.get(target):
                self.edits.pop(target, None)
            self.changed_all([target])

        def clear_all(self):
            if self.edits and messagebox.askyesno(TOOL_NAME, "Undo every imported picture?"):
                targets = list(self.edits)
                self.edits, self.notes, self.names, self.meta = {}, {}, {}, {}
                self.update_name()
                self.changed_all(targets)

        # ---- packages ----------------------------------------------------------------------
        def save_as(self):
            if not self.catalog:
                return
            if not self.edits:
                messagebox.showinfo(TOOL_NAME, "Nothing has been changed yet: pick a texture and Import your picture.")
                return
            kind = package_kind(group_items(self.catalog, self.edits))
            dlg = SaveDialog(self.root, self.meta, summary(self.catalog, self.edits))
            if not dlg.result:
                return
            meta = dlg.result
            start = self.settings.get("save_dir_" + kind) or default_mods_folder(kind, HERE) or \
                self.last_dir("export_dir")
            if start and not os.path.isdir(start):
                start = os.path.dirname(start) if os.path.isdir(os.path.dirname(start)) else None
            folder = filedialog.askdirectory(
                title="Save in (OpenTricky's mods\\%s folder, or anywhere)" % KIND_FOLDERS[kind],
                initialdir=start or os.path.expanduser("~"))
            if not folder:
                return
            dest = os.path.join(folder, safe_folder_name(meta["title"]))
            if os.path.exists(os.path.join(dest, "texture.json")) and not messagebox.askyesno(
                    TOOL_NAME, "%s already holds a package. Replace it?" % dest):
                return
            self.root.config(cursor="watch")
            self.root.update()
            try:
                _, files = build_package(self.catalog, self.edits, meta, self.names, lossless=meta.get("lossless"))
                write_package(dest, files)
            except (PackageError, OSError, ValueError) as e:
                messagebox.showerror(TOOL_NAME, str(e))
                return
            finally:
                self.root.config(cursor="")
            self.meta = meta
            self.remember("save_dir_" + kind, folder)
            n = len(files) - 2
            hint = "" if os.path.basename(os.path.normpath(folder)).lower() == KIND_FOLDERS[kind] else \
                "\n\nCopy that folder into mods\\%s next to SSX Tricky.exe." % KIND_FOLDERS[kind]
            messagebox.showinfo(TOOL_NAME, "Saved, with %d texture file%s and one texture.json:\n%s%s" % (
                n, "" if n == 1 else "s", dest, hint))

        def ask_package(self):
            if not self.catalog:
                messagebox.showinfo(TOOL_NAME, "Open the game disc first.")
                return
            folder = filedialog.askdirectory(title="A texture package folder (it holds texture.json)",
                                             initialdir=self.last_dir("export_dir"))
            if not folder:
                return
            if self.edits and not messagebox.askyesno(TOOL_NAME, "Open this package? Your unsaved changes are lost."):
                return
            try:
                meta, edits, names = read_package(folder, self.catalog)
            except (PackageError, OSError, ValueError, KeyError, IndexError) as e:
                messagebox.showerror(TOOL_NAME, str(e))
                return
            old = list(self.edits)
            self.edits, self.notes, self.names, self.meta = edits, {}, names, meta
            self.update_name()
            self.changed_all(set(old) | set(edits))

    root = tk.Tk()
    try:
        ttk.Style().theme_use("vista" if sys.platform == "win32" else "clam")
    except tk.TclError:
        pass
    # Toggles (2D / 3D View, Default / Top / Bottom...) drawn as ordinary buttons,
    # the one that is on in bold blue.
    from tkinter import font as tkfont
    style = ttk.Style()
    style.layout("Box.TRadiobutton", style.layout("TButton"))
    style.layout("Box.TCheckbutton", style.layout("TButton"))
    style.layout("View.TRadiobutton", style.layout("TButton"))
    root.bold_font = tkfont.nametofont("TkDefaultFont").copy()
    root.bold_font.configure(weight="bold")
    for name in ("Box.TRadiobutton", "Box.TCheckbutton", "View.TRadiobutton"):
        style.configure(name, **{k: v for k, v in (style.configure("TButton") or {}).items()})
        style.configure(name, anchor="center")
        maps = {k: list(v) for k, v in (style.map("TButton") or {}).items()}
        maps["foreground"] = [("disabled", "#999"), ("selected", "#0a58b8")] + maps.get("foreground", [])
        maps["background"] = [("selected", "!disabled", "#d6e6f7")] + maps.get("background", [])
        maps["font"] = [("selected", root.bold_font)]
        style.map(name, **maps)
    style.configure("View.TRadiobutton", padding=(4, 3))     # five fit over a half-width window
    App(root)
    root.mainloop()


# -- the command line ------------------------------------------------------------------------

def parse_target(s):
    """"<target>" or "<target>#<index or tag>"."""
    if "#" in s:
        t, i = s.rsplit("#", 1)
        return t, i
    return s, None


def find_index(bank, which):
    if which is None:
        return None
    if which.isdigit():
        return int(which)
    for i, t in enumerate(bank.textures):
        if t.tag == which:
            return i
    raise SystemExit("no picture %r in that file (it has %s)" % (which, ", ".join(t.tag for t in bank.textures)))


def cli(argv):
    ap = argparse.ArgumentParser(prog="texturetool.py", description=TOOL_NAME + " (command line)")
    ap.add_argument("--disc", help="your SSX Tricky (USA) Xbox disc image, or a folder of its files "
                                   "(default: the last one used, or OpenTricky's settings.ini)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list", help="the texture files, or the pictures of one")
    p.add_argument("what", nargs="?", default="", help="skin, board, ui, or a file such as data/char/brodi1_suit.xsh")
    p = sub.add_parser("export", help="save pictures as PNG or DDS")
    p.add_argument("target", help="data/char/brodi1_suit.xsh, or ...#suit / ...#0 for one picture")
    p.add_argument("out", help="a .png or .dds file for one picture, else a folder")
    p = sub.add_parser("pack", help="make a texture package (one outfit or board, or a pack of many)")
    p.add_argument("--out", required=True, help="the folder to save the package in (e.g. mods/boards)")
    p.add_argument("--title", required=True)
    p.add_argument("--author", default="")
    p.add_argument("--description", default="")
    p.add_argument("--version", default="1.0")
    p.add_argument("--lossless", action="store_true", help="32-bit pictures instead of the game's formats")
    p.add_argument("--name", action="append", default=[], metavar="FILE=NAME",
                   help="the name the game shows for the outfit or board of FILE, "
                        "e.g. data/char/brodi1_bord.xsh=\"Element Alpine\" (repeat for each)")
    p.add_argument("--folder", help="also every picture of this folder named as export names them")
    p.add_argument("pictures", nargs="*", help="<file>#<picture>=<your picture>, "
                                               "e.g. data/char/brodi1_suit.xsh#suit=my_suit.png")
    a = ap.parse_args(argv)

    disc = a.disc or load_settings().get("disc") or find_disc_from_settings(HERE)
    if not disc:
        raise SystemExit("no game disc: give --disc <your SSX Tricky Xbox disc image>")
    cat = open_disc(disc)

    if a.cmd == "list":
        if a.what in ("", "skin", "board", "ui"):
            for r in cat.refs:
                if not a.what or r.kind == a.what:
                    extra = "" if r.kind == "ui" else "  %s %s" % (rider_name(r.rider), r.group_label or r.label)
                    print("%-6s %s%s" % (r.kind, r.target, extra))
        else:
            ref = cat.ref(a.what)
            if not ref:
                raise SystemExit("no texture file %s" % a.what)
            for i, t in enumerate(cat.bank(ref.target).textures):
                print("#%d %-5s %4dx%-4d %-13s %-20s keys %s" % (
                    i, t.tag, t.w, t.h, t.format_name, texture_label(ref, t),
                    " ".join("%016x" % k for k in t.level0_keys())))
        return 0

    if a.cmd == "export":
        target, which = parse_target(a.target)
        ref = cat.ref(target)
        if not ref:
            raise SystemExit("no texture file %s" % target)
        bank = cat.bank(ref.target)
        i = find_index(bank, which)
        if i is not None and a.out.lower().endswith((".png", ".dds")):
            tex = bank.textures[i]
            save_picture(tex.rgba(), tex, a.out)
            print(a.out)
            return 0
        os.makedirs(a.out, exist_ok=True)
        for k, tex in enumerate(bank.textures):
            if i is None or k == i:
                path = os.path.join(a.out, export_name(ref, tex) + ".png")
                save_picture(tex.rgba(), tex, path)
                print(path)
        return 0

    if a.cmd == "pack":
        edits = {}

        def add(ref, i, pic_path, rgba=None):
            tex = cat.bank(ref.target).textures[i]
            rgba, note = fit_picture(read_picture(pic_path) if rgba is None else rgba, tex)
            if note:
                print("%s: %s" % (pic_path, note))
            edits.setdefault(ref.target, {})[i] = rgba

        for spec in a.pictures:
            if "=" not in spec:
                raise SystemExit("%s: expected <file>#<picture>=<your picture>" % spec)
            left, pic = spec.split("=", 1)
            target, which = parse_target(left)
            ref = cat.ref(target)
            if not ref or which is None:
                raise SystemExit("%s: expected <file>#<picture>=<your picture>" % spec)
            add(ref, find_index(cat.bank(ref.target), which), pic)
        if a.folder:
            found, unknown = match_folder(cat, a.folder)
            for path, ref, i in found:
                tex = cat.bank(ref.target).textures[i]
                rgba = read_picture(path)
                if rgba.shape == (tex.h, tex.w, 4) and np.array_equal(rgba, tex.rgba()):
                    continue
                add(ref, i, path, rgba)
            for u in unknown:
                print("%s: not matched to a texture" % u)
        names = {}
        for spec in a.name:
            if "=" not in spec:
                raise SystemExit("--name %s: expected FILE=NAME" % spec)
            target, name = spec.split("=", 1)
            ref = cat.ref(target)
            if not ref:
                raise SystemExit("--name %s: no texture file %s" % (spec, target))
            names[ref.item] = name
        try:
            kind, files = build_package(cat, edits, {"title": a.title, "author": a.author,
                                                     "description": a.description, "version": a.version},
                                        names, lossless=a.lossless)
        except PackageError as e:
            raise SystemExit(str(e))
        dest = os.path.join(a.out, safe_folder_name(a.title))
        write_package(dest, files)
        print("%s package saved: %s (%s)" % (kind, dest, summary(cat, edits)))
        return 0
    return 1


def main():
    if len(sys.argv) > 1 and sys.argv[1] not in ("--window",):
        if sys.argv[1].lower().endswith((".iso", ".xiso")) and len(sys.argv) == 2:
            run_window(sys.argv[1])
            return 0
        return cli(sys.argv[1:])
    try:
        run_window(None)
    except Exception:
        traceback.print_exc()
        input("Press Enter to close.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
