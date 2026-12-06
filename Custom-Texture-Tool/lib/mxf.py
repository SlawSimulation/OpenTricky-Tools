"""MXF model files (.mxf), the Xbox version's models: the riders' bodies and
heads (data/char/mdlxbx.big) and the boards (data/char/brdxbx.big).

Worked out from the files (the PS2 version's MPF is documented on the SSX
Modding Wiki; the Xbox layout is its own):

File:     u32 version (4), u16 model count, u16 offset of the model headers,
          u32 offset of the model data.
Header:   396 bytes per model: name[16], then u32 fields (offsets are from the
          model's data):
            [0] data offset (from the file's model data)  [1] data size (0: none)
            [2] materials (32 bytes each, from 0; their count = [2] / 32)
            [2]..[6] bones (84 bytes each: name[16], ...)  [6] IK points
            [7], [9] bone weights, mesh groups  [11] vertices
            [12], [13] the shadow volume's faces and edges
          and, 352 bytes in, u16 counts: [3] bones, [8] mesh groups,
          [10] vertices.
Material: five 4-character texture names (colour, -, normal map "_b",
          gloss "_g", environment "envr"; "\\0   " = none) and three floats.
Mesh group (16 bytes): u32 offset of its triangle strip (u16 indices; an
          index repeated starts a new strip), u16 its length, u16 material.
Vertex (64 bytes): position (x, y, z, 1), normal (x, y, z, 0), tangent
          (x, y, z, w = the bitangent's sign), u, v, u32, u32 (weights).
          Positions are the rider standing (as the game's own pose):
          z up, the rider facing -y; 100 units ~ 1 m.
The vertex block holds the vertices twice: only the first copy is used.
"""
import struct

import numpy as np

HEADER_SIZE = 396


class Model:
    def __init__(self, name, materials, vertices, groups):
        self.name = name
        self.materials = materials    # [[colour, "", normal, gloss, env], ...] texture names ("" = none)
        self.vertices = vertices      # (n, 12) float32: position 3, normal 3, tangent 4, uv 2
        self.groups = groups          # [(material index, (k, 3) uint32 triangles)]


def model_names(data):
    """The names of the models of a .mxf file."""
    _, n, hoff, _ = struct.unpack_from("<IHHI", data, 0)
    return [data[hoff + i * HEADER_SIZE:hoff + i * HEADER_SIZE + 16].split(b"\0", 1)[0].decode("latin1")
            for i in range(n)]


def strip_triangles(idx):
    """Triangles of a strip with repeated indices between its runs."""
    a = np.asarray(idx, np.int64)
    if len(a) < 3:
        return np.zeros((0, 3), np.uint32)
    t = np.stack([a[:-2], a[1:-1], a[2:]], 1)
    odd = (np.arange(len(t)) & 1) == 1
    t[odd] = t[odd][:, [1, 0, 2]]                       # keep the winding of alternate triangles
    keep = (t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])
    return t[keep].astype(np.uint32)


def read_model(data, name):
    """One model of a .mxf file by name, or None (no such model, or one
    without geometry such as the shadow ones)."""
    _, n, hoff, doff = struct.unpack_from("<IHHI", data, 0)
    for i in range(n):
        h = hoff + i * HEADER_SIZE
        if data[h:h + 16].split(b"\0", 1)[0].decode("latin1") != name:
            continue
        f = struct.unpack_from("<14I", data, h + 16)
        counts = struct.unpack_from("<14H", data, h + 16 + 88 * 4)
        if not f[1]:
            return None
        m = data[doff + f[0]:doff + f[0] + f[1]]
        mats = []
        for k in range(f[2] // 32):
            names = []
            for s in range(5):
                raw = m[k * 32 + 4 * s:k * 32 + 4 * s + 4]
                names.append(raw.split(b"\0", 1)[0].strip().decode("latin1") if raw[:1] != b"\0" else "")
            mats.append(names)
        nv = counts[10]
        raw = np.frombuffer(m, np.float32, nv * 16, f[11]).reshape(nv, 16)
        verts = np.ascontiguousarray(np.concatenate([raw[:, 0:3], raw[:, 4:7], raw[:, 8:12], raw[:, 12:14]], 1))
        groups = []
        g = f[9]
        first = struct.unpack_from("<I", m, g)[0]
        for k in range(max(0, (first - g) // 16)):
            off, cnt, mat = struct.unpack_from("<IHH", m, g + 16 * k)
            if not cnt or off + 2 * cnt > len(m):
                continue
            tris = strip_triangles(struct.unpack_from("<%dH" % cnt, m, off))
            tris = tris[(tris < nv).all(1)]
            if len(tris):
                groups.append((mat, tris))
        return Model(name, mats, verts, groups)
    return None
