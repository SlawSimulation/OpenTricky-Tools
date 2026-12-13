"""Which 3D model goes with a texture, and which texture files dress it.

A skin (rider, outfit n) is the rider's body and head models, from
data/char/mdlxbx.big: <rider>_body.mxf and <rider>_head.mxf (Mix Master
Mike's are zz_mmm_*), at their most detailed (the models named ...3000).
Their materials name the pictures they wear:
    suit, st_b, st_g    <rider><n>_suit.xsh
    boot, bt_b, bt_g    <rider><n>_boot.xsh   (also the goggles)
    head, hd_b, hd_g    <rider>_head.xsh      (face, eyes)
    helm, hm_b, hm_g    <rider>_helm.xsh      (hair, helmet)
A board (rider, board n) is the board model of its type (Al, Bx or Fr in
data/char/brdxbx.big's board.mxf), wearing bord and bd_g from
<rider><n>_bord.xsh.
"""
import re

import numpy as np

from archives import big_members
from mxf import read_model, model_names
from catalog import rider_name, tag_name

MODEL_ARCHIVES = ("data/char/mdlxbx.big", "data/char/brdxbx.big")
BOARD_SHAPES = {"Alpine": "Al", "BX": "Bx", "Freestyle": "Fr"}
MODEL_FILE_RIDER = {"mmm": "zz_mmm"}
# Anette and Mallora have no models of their own: their pictures were made for
# these riders' (and their boards for the Freestyle board), so they are shown
# on them. A picture they lack (Mallora has only a suit) is the stand-in's.
STAND_IN = {"anette": "kaori", "mallora": "elise"}
# Boards the game's board list gives no type (Anette's, Mallora's, Mix Master
# Mike's): shown on the board they were made for.
BOARD_TYPE_OF_RIDER = {"anette": "Freestyle", "mallora": "Freestyle", "mmm": "Freestyle"}
PART_LABELS = {"Body": "Body", "Face": "Face", "Eyes": "Eyes", "Goggles": "Goggles", "Head": "Head"}
MATERIAL_BANK = {"suit": "suit", "boot": "boot", "head": "head", "helm": "helm", "bord": "bord"}


class Part:
    """One piece to draw: a model's triangles of one material."""

    def __init__(self, label, model, vertices, triangles, textures, shown=True):
        self.label = label
        self.model = model
        self.vertices = vertices      # (n, 12) float32
        self.triangles = triangles    # (k, 3) uint32
        self.textures = textures      # {"color" | "normal" | "gloss": (target, tag)}
        self.shown = shown


class Scene:
    def __init__(self, title, parts, kind):
        self.title = title
        self.parts = parts
        self.kind = kind              # "skin" or "board"

    def texture_keys(self):
        """Every (target, tag) the scene wears, in a stable order."""
        out = []
        for p in self.parts:
            for role in ("color", "normal", "gloss"):
                k = p.textures.get(role)
                if k and k not in out:
                    out.append(k)
        return out


class ModelLibrary:
    """The game's model files, read once from the disc."""

    def __init__(self, catalog):
        self.catalog = catalog
        self._files = None

    def files(self):
        if self._files is None:
            self._files = {}
            for path in MODEL_ARCHIVES:
                if self.catalog.disc.exists(path):
                    for name, data in big_members(self.catalog.disc.read(path)):
                        self._files[name.replace("\\", "/").split("/")[-1].lower()] = data
        return self._files

    def _texture(self, target, tag):
        """(target, tag) when that bank has that picture, else None."""
        if not tag:
            return None
        ref = self.catalog.ref(target)
        if not ref:
            return None
        try:
            bank = self.catalog.bank(ref.target)
        except ValueError:
            return None
        for t in bank.textures:
            if t.tag.lower() == tag.lower():
                return (ref.target, t.tag)
        return None

    def _parts(self, data, model_name, label, banks, shown=True):
        model = read_model(data, model_name)
        if model is None:
            return []
        parts = []
        merged = {}                   # one part per picture (two materials can wear the same)
        for mat_index, tris in model.groups:
            mat = model.materials[mat_index] if mat_index < len(model.materials) else ["", "", "", "", ""]
            have = merged.get(mat[0])
            merged[mat[0]] = (mat, np.concatenate([have[1], tris]) if have else tris)
        multi = len(merged) > 1
        for mat, tris in merged.values():
            bank = banks.get(MATERIAL_BANK.get(mat[0], ""))
            textures = {}
            if bank:
                for role, slot in (("color", 0), ("normal", 2), ("gloss", 3)):
                    k = self._texture(bank, mat[slot])
                    if k:
                        textures[role] = k
            text = label + (" - " + tag_name(mat[0]) if multi and mat[0] else "")
            parts.append(Part(text, model_name, model.vertices, tris, textures, shown))
        return parts

    def scene_for(self, ref):
        """(Scene, None) for the texture bank `ref`, or (None, why not)."""
        if ref is None or ref.kind == "ui":
            return None, "UI pictures have no 3D model."
        files = self.files()
        rider = ref.rider or ""
        if ref.kind == "board":
            data = files.get("board.mxf")
            board_type = ref.board_type or BOARD_TYPE_OF_RIDER.get(rider, "")
            shape = BOARD_SHAPES.get(board_type or "", "Al")
            if data is None:
                return None, "The board model (data/char/brdxbx.big) is not on this disc."
            banks = {"bord": ref.target}      # the board file selected (also mallora_bord, mmm1_bord, ...)
            parts = self._parts(data, shape, "Board", banks)
            title = "%s board%s%s" % (rider_name(rider), " %d" % ref.outfit if ref.outfit else "",
                                       " - %s (%s)" % (ref.game_name, ref.board_type) if ref.game_name else "")
            if rider in STAND_IN:
                title += " - on %s's Freestyle board" % rider_name(STAND_IN[rider])
            elif not ref.board_type and board_type:
                title += " - %s board" % board_type
            return (Scene(title, parts, "board"), None) if parts else (None, "The board model could not be read.")

        model_rider = STAND_IN.get(rider, rider)
        base = MODEL_FILE_RIDER.get(model_rider, model_rider)
        body, head = files.get(base + "_body.mxf"), files.get(base + "_head.mxf")
        if body is None:
            return None, "%s has no model of their own on the disc." % rider_name(rider)
        outfit = ref.outfit or 1

        def bank(part, numbered):
            """The rider's own file of this part (this outfit's, the first
            outfit's or the only one), else the stand-in's."""
            for who in (rider, model_rider):
                names = (["%s%d_%s" % (who, outfit, part), "%s1_%s" % (who, part)] if numbered else []) + \
                        ["%s_%s" % (who, part)]
                for name in names:
                    if self.catalog.ref("data/char/%s.xsh" % name):
                        return "data/char/%s.xsh" % name
            return None
        banks = {"suit": bank("suit", True), "boot": bank("boot", True),
                 "head": bank("head", False), "helm": bank("helm", False)}
        if banks["suit"] and not banks["suit"].endswith("%s%d_suit.xsh" % (rider, outfit)):
            m = re.search(r"(\d+)_suit\.xsh$", banks["suit"])
            outfit = int(m.group(1)) if m else outfit
        parts = []
        for data in (body, head):
            if data is None:
                continue
            names = model_names(data)
            for name in names:
                m = re.match(r"^(.*?)3000$", name)
                if not m or "shdw" in name.lower():
                    continue
                stem = m.group(1)
                if stem.lower().endswith("hair"):
                    label = "Hair"
                elif stem.lower().endswith("pack"):
                    label = "Backpack"
                else:
                    label = PART_LABELS.get(stem, stem)
                parts += self._parts(data, name, label, banks)
        if not parts:
            return None, "The model of %s could not be read." % rider_name(rider)
        title = "%s, outfit %d%s" % (rider_name(rider), outfit,
                                     " - " + ref.game_name if ref.game_name and ref.outfit else "")
        if rider in STAND_IN:
            title = "%s - on %s's model" % (rider_name(rider), rider_name(model_rider))
        return Scene(title, parts, "skin"), None
