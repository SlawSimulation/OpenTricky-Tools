"""The texture tool's 3D view: a rider or a board with all its pictures on
(colour, normal map and gloss), drawn with OpenGL (PyOpenGL and pyopengltk).

    left drag         turn the model          wheel            zoom
    right/middle drag move it                 click            pick a part
"""
import ctypes
import math

import numpy as np

try:
    from OpenGL import GL
    from pyopengltk import OpenGLFrame
    GL_ERROR = None
except Exception as e:                       # the window says how to get them
    GL = None
    OpenGLFrame = object
    GL_ERROR = str(e) or e.__class__.__name__

# The views a window can show, a rider's and a board's: yaw, pitch in degrees
# (the rider faces -y; a board lies along x, its nose at +x, its deck facing
# +z). A board's Top and Bottom look straight at the deck and the base, nose
# up, the way the board's picture is painted (neither mirrored).
VIEW_SETS = {"skin": ("Default", "Front", "Back", "Left", "Right"), "board": ("Default", "Top", "Bottom")}
VIEW_NAMES = ("Default", "Front", "Back", "Left", "Right", "Top", "Bottom")
VIEWS = {
    "skin": {"Default": (-35.0, 18.0), "Front": (0.0, 8.0), "Back": (180.0, 8.0),
             "Left": (90.0, 8.0), "Right": (-90.0, 8.0)},          # the rider's own left and right
    "board": {"Default": (-30.0, 48.0), "Top": (-90.0, 89.9), "Bottom": (90.0, -89.9)},
}


def view_angles(name, kind):
    table = VIEWS["board" if kind == "board" else "skin"]
    return table.get(name, table["Default"])

VERTEX_SHADER = """
#version 120
attribute vec3 aPos;
attribute vec3 aNrm;
attribute vec4 aTan;
attribute vec2 aUV;
uniform mat4 uMVP;
uniform mat4 uView;
varying vec3 vN;
varying vec3 vT;
varying float vW;
varying vec2 vUV;
varying vec3 vPos;
void main() {
    gl_Position = uMVP * vec4(aPos, 1.0);
    vN = (uView * vec4(aNrm, 0.0)).xyz;
    vT = (uView * vec4(aTan.xyz, 0.0)).xyz;
    vW = aTan.w < 0.0 ? -1.0 : 1.0;
    vUV = aUV;
    vPos = (uView * vec4(aPos, 1.0)).xyz;
}
"""

FRAGMENT_SHADER = """
#version 120
uniform sampler2D uColor;
uniform sampler2D uNormal;
uniform sampler2D uGloss;
uniform int uHasColor;
uniform int uHasNormal;
uniform int uHasGloss;
uniform int uFlat;
uniform vec4 uFlatColor;
uniform vec3 uTint;
uniform float uTintAmount;
varying vec3 vN;
varying vec3 vT;
varying float vW;
varying vec2 vUV;
varying vec3 vPos;
void main() {
    if (uFlat == 1) { gl_FragColor = uFlatColor; return; }
    vec4 base = uHasColor == 1 ? texture2D(uColor, vUV) : vec4(0.72, 0.72, 0.72, 1.0);
    if (base.a < 0.25) discard;
    vec3 N = normalize(vN);
    if (!gl_FrontFacing) N = -N;
    if (uHasNormal == 1) {
        vec3 T = vT - N * dot(N, vT);
        if (dot(T, T) > 1e-8) {
            T = normalize(T);
            vec3 B = cross(N, T) * vW;
            vec3 n = texture2D(uNormal, vUV).rgb * 2.0 - 1.0;
            N = normalize(T * n.x + B * n.y + N * n.z);
        }
    }
    vec3 L = normalize(vec3(-0.35, 0.55, 0.75));
    vec3 V = normalize(-vPos);
    vec3 H = normalize(L + V);
    float d = max(dot(N, L), 0.0);
    vec3 col = base.rgb * (0.38 + 0.72 * d);
    if (uHasGloss == 1) {
        vec3 g = texture2D(uGloss, vUV).rgb;
        col += g * pow(max(dot(N, H), 0.0), 24.0) * 0.9;
    }
    col = mix(col, uTint, uTintAmount);
    gl_FragColor = vec4(col, 1.0);
}
"""


def perspective(fovy, aspect, near, far):
    f = 1.0 / math.tan(math.radians(fovy) / 2)
    return np.array([[f / aspect, 0, 0, 0], [0, f, 0, 0],
                     [0, 0, (far + near) / (near - far), 2 * far * near / (near - far)],
                     [0, 0, -1, 0]], np.float32)


def look_at(eye, target, up):
    f = target - eye
    f /= np.linalg.norm(f)
    s = np.cross(f, up)
    if np.linalg.norm(s) < 1e-6:
        s = np.cross(f, np.array([0, 1, 0], np.float32))
    s /= np.linalg.norm(s)
    u = np.cross(s, f)
    m = np.identity(4, np.float32)
    m[0, :3], m[1, :3], m[2, :3] = s, u, -f
    m[:3, 3] = -m[:3, :3] @ eye
    return m


class ModelView(OpenGLFrame):
    """The 3D view. set_scene(scene, picture) shows a models.Scene;
    picture(target, tag) gives the (h, w, 4) RGBA picture to wear (the
    edited one when there is one)."""

    def __init__(self, master, on_pick=None, on_error=None, **kw):
        super().__init__(master, **kw)
        self.on_pick = on_pick            # called with the part picked by a click (or None)
        self.on_error = on_error          # called with a message when OpenGL cannot draw here
        self.error = None
        self.scene = None
        self.picture = None
        self.hidden_textures = set()      # (target, tag) shown off
        self.wireframe = False
        self.selected = None              # a Part (drawn in orange in the wireframe)
        self.view_name = "Default"
        self.yaw, self.pitch = view_angles("Default", "skin")
        self._fit = None                  # (key, distance, centre) fitting the model in the window
        self.dist_scale = 1.0
        self.pan = np.zeros(3, np.float32)
        self.center = np.zeros(3, np.float32)
        self.radius = 100.0
        self._ready = False
        self._prog = None
        self._buffers = {}                # id(part) -> (vbo, ibo, count)
        self._textures = {}               # (target, tag) -> (gl texture, id of its picture)
        self._drag = None
        self._background = (0.16, 0.16, 0.17, 1.0)
        self._fit_angles = (self.yaw, self.pitch)
        self.on_turn = None               # called when the mouse turns the model away from its view
        self.bind("<Configure>", lambda e: self._resized(), add="+")
        self.bind("<ButtonPress-1>", lambda e: self._press(e, "turn"))
        self.bind("<ButtonPress-2>", lambda e: self._press(e, "move"))
        self.bind("<ButtonPress-3>", lambda e: self._press(e, "move"))
        self.bind("<B1-Motion>", self._motion)
        self.bind("<B2-Motion>", self._motion)
        self.bind("<B3-Motion>", self._motion)
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<MouseWheel>", lambda e: self._zoom(-1 if e.delta > 0 else 1))
        self.bind("<Button-4>", lambda e: self._zoom(-1))
        self.bind("<Button-5>", lambda e: self._zoom(1))

    # ---- the scene -----------------------------------------------------------------
    def set_scene(self, scene, picture, keep_view=False):
        self.scene = scene
        self.picture = picture
        self.selected = None
        if scene and scene.parts:
            p = np.concatenate([part.vertices[:, :3] for part in scene.parts])
            lo, hi = p.min(0), p.max(0)
            self.center = ((lo + hi) / 2).astype(np.float32)
            self.radius = float(np.linalg.norm(hi - lo) / 2) or 100.0
        if not keep_view:
            self._reset_view()
        self._fit = None
        self._drop_buffers()
        self.refresh()

    def set_view(self, name):
        """Show the model from `name` (Default, Top or Bottom), fitted to the window."""
        self.view_name = name if name in VIEW_NAMES else "Default"   # (Default when the model has no such view)
        self._reset_view()
        self.refresh()

    def _reset_view(self):
        self.yaw, self.pitch = view_angles(self.view_name, self.scene.kind if self.scene else "skin")
        self._fit_angles = (self.yaw, self.pitch)
        self._fit = None
        self.pan[:] = 0
        self.dist_scale = 1.0

    def get_camera(self):
        """Where the camera is: to put it back later with set_camera."""
        return (self.view_name, self.yaw, self.pitch, self._fit_angles, self.dist_scale, self.pan.copy())

    def set_camera(self, cam):
        self.view_name, self.yaw, self.pitch, self._fit_angles, self.dist_scale, pan = cam
        self.pan[:] = pan
        self._fit = None
        self.refresh()

    def parts_changed(self):
        """Parts were shown or hidden: the view fits what is shown."""
        self._fit = None
        self.refresh()

    def pictures_changed(self):
        """The pictures may have changed (an import, an undo): worn again."""
        self.refresh()

    def refresh(self):
        if self._ready and self.winfo_ismapped():
            self.tkExpose(None)

    # ---- OpenGL ----------------------------------------------------------------------
    def initgl(self):
        GL.glViewport(0, 0, max(1, self.winfo_width()), max(1, self.winfo_height()))
        if self._ready or self.error:
            return
        try:
            self._gl_setup()
        except Exception as e:            # an old driver: said once, never fatal
            self.error = "OpenGL could not draw here: %s" % (str(e).strip() or e.__class__.__name__)
            if self.on_error:
                self.after_idle(lambda: self.on_error(self.error))

    def _gl_setup(self):
        GL.glClearColor(0.16, 0.16, 0.17, 1.0)
        GL.glEnable(GL.GL_DEPTH_TEST)
        # The game's triangles face their normals counter-clockwise: the back of
        # one (the inside of a face seen from behind the head) is not drawn.
        GL.glFrontFace(GL.GL_CCW)
        GL.glCullFace(GL.GL_BACK)
        GL.glEnable(GL.GL_CULL_FACE)
        self._prog = self._program()
        self._ready = True

    def _program(self):
        def compile_(src, kind):
            s = GL.glCreateShader(kind)
            GL.glShaderSource(s, src)
            GL.glCompileShader(s)
            if not GL.glGetShaderiv(s, GL.GL_COMPILE_STATUS):
                raise RuntimeError(GL.glGetShaderInfoLog(s).decode("latin1", "replace"))
            return s
        prog = GL.glCreateProgram()
        GL.glAttachShader(prog, compile_(VERTEX_SHADER, GL.GL_VERTEX_SHADER))
        GL.glAttachShader(prog, compile_(FRAGMENT_SHADER, GL.GL_FRAGMENT_SHADER))
        for i, name in enumerate(("aPos", "aNrm", "aTan", "aUV")):
            GL.glBindAttribLocation(prog, i, name)
        GL.glLinkProgram(prog)
        if not GL.glGetProgramiv(prog, GL.GL_LINK_STATUS):
            raise RuntimeError(GL.glGetProgramInfoLog(prog).decode("latin1", "replace"))
        self._u = {n: GL.glGetUniformLocation(prog, n) for n in (
            "uMVP", "uView", "uColor", "uNormal", "uGloss", "uHasColor", "uHasNormal", "uHasGloss",
            "uFlat", "uFlatColor", "uTint", "uTintAmount")}
        return prog

    def _drop_buffers(self):
        if not self._ready or not self._buffers:
            self._buffers = {}
            return
        try:
            self.tkMakeCurrent()
            for vbo, ibo, _ in self._buffers.values():
                GL.glDeleteBuffers(2, [vbo, ibo])
        except Exception:
            pass
        self._buffers = {}

    def _part_buffers(self, part):
        b = self._buffers.get(id(part))
        if b is None:
            vbo, ibo = GL.glGenBuffers(2)
            GL.glBindBuffer(GL.GL_ARRAY_BUFFER, vbo)
            GL.glBufferData(GL.GL_ARRAY_BUFFER, part.vertices.nbytes, part.vertices, GL.GL_STATIC_DRAW)
            GL.glBindBuffer(GL.GL_ELEMENT_ARRAY_BUFFER, ibo)
            tris = np.ascontiguousarray(part.triangles, np.uint32)
            GL.glBufferData(GL.GL_ELEMENT_ARRAY_BUFFER, tris.nbytes, tris, GL.GL_STATIC_DRAW)
            b = self._buffers[id(part)] = (vbo, ibo, tris.size)
        return b

    def _texture(self, key):
        """The GL texture of picture `key`, made again when the picture changed."""
        pic = self.picture(*key) if self.picture else None
        if pic is None:
            return None
        have = self._textures.get(key)
        if have and have[1] is pic:
            return have[0]
        tex = have[0] if have else GL.glGenTextures(1)
        GL.glActiveTexture(GL.GL_TEXTURE0 + 7)   # a unit of its own: the draw's units keep their pictures
        GL.glBindTexture(GL.GL_TEXTURE_2D, tex)
        GL.glPixelStorei(GL.GL_UNPACK_ALIGNMENT, 1)
        h, w = pic.shape[:2]
        levels = [np.ascontiguousarray(pic, np.uint8)]
        while max(levels[-1].shape[:2]) > 1:
            a = levels[-1].astype(np.uint16)
            hh, ww = a.shape[:2]
            if hh > 1:
                a = (a[0:hh - hh % 2:2] + a[1:hh:2]) // 2
            if ww > 1:
                a = (a[:, 0:ww - ww % 2:2] + a[:, 1:ww:2]) // 2
            levels.append(np.ascontiguousarray(a, np.uint8))
        for lv, img in enumerate(levels):
            GL.glTexImage2D(GL.GL_TEXTURE_2D, lv, GL.GL_RGBA, img.shape[1], img.shape[0], 0,
                            GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, img)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_LINEAR_MIPMAP_LINEAR)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAG_FILTER, GL.GL_LINEAR)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_S, GL.GL_REPEAT)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_T, GL.GL_REPEAT)
        GL.glBindTexture(GL.GL_TEXTURE_2D, 0)
        self._textures[key] = (tex, pic)
        return tex

    @staticmethod
    def _basis(yaw, pitch):
        """(towards the camera, screen right, screen up) for a view's angles."""
        yaw, pitch = math.radians(yaw), math.radians(pitch)
        d = np.array([math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch),
                      math.sin(pitch)], np.float32)
        f = -d
        s = np.cross(f, np.array([0, 0, 1], np.float32))
        s /= np.linalg.norm(s)
        return d, s, np.cross(s, f)

    def _resized(self):
        self._fit = None

    def _fitted(self, w, h):
        """(distance, centre) showing every shown part whole, as big as the window
        allows, seen from the view's angles (kept while the mouse turns it)."""
        parts = [p for p in self.scene.parts if p.shown] if self.scene else []
        key = (self._fit_angles, w, h, tuple(id(p) for p in parts))
        if self._fit and self._fit[0] == key:
            return self._fit[1], self._fit[2]
        if not parts:
            dist, centre = self.radius / math.sin(math.radians(17.5)), self.center.copy()
        else:
            pts = np.concatenate([p.vertices[np.unique(p.triangles), :3] for p in parts])
            if len(pts) > 6000:
                pts = pts[::len(pts) // 6000 + 1]
            d, s, u = self._basis(*self._fit_angles)
            q = pts - self.center
            x, y, z = q @ s, q @ u, q @ d
            cx, cy = (x.max() + x.min()) / 2, (y.max() + y.min()) / 2
            ty = math.tan(math.radians(35.0) / 2)
            tx = ty * w / h
            need = np.maximum(np.abs(x - cx) / tx, np.abs(y - cy) / ty) + z
            dist = float(need.max()) * 1.06 + self.radius * 0.02
            centre = (self.center + s * cx + u * cy).astype(np.float32)
        self._fit = (key, dist, centre)
        return dist, centre

    def _matrices(self):
        w, h = max(1, self.winfo_width()), max(1, self.winfo_height())
        fit, centre = self._fitted(w, h)
        dist = fit * self.dist_scale
        direction, _, _ = self._basis(self.yaw, self.pitch)
        target = centre + self.pan
        view = look_at(target + direction * dist, target, np.array([0, 0, 1], np.float32))
        proj = perspective(35.0, w / h, max(0.5, dist - self.radius * 4), dist + self.radius * 4)
        return proj @ view, view

    def tkResize(self, evt):
        # pyopengltk sets the viewport of whichever context is current: with two
        # windows that can be the other one's. Each draw sets its own (_draw).
        self.width, self.height = evt.width, evt.height
        self._fit = None
        if self.winfo_ismapped():
            try:
                self.tkMakeCurrent()
            except Exception:
                return
            self.initgl()
            # Made smaller, a window gets no Expose of its own: drawn again here.
            if self._ready:
                self.after_idle(self.refresh)

    def _draw(self, pick=False):
        # This window's own size: the context may have been made for another size.
        GL.glViewport(0, 0, max(1, self.winfo_width()), max(1, self.winfo_height()))
        GL.glClearColor(*((0, 0, 0, 1) if pick else self._background))
        GL.glClear(GL.GL_COLOR_BUFFER_BIT | GL.GL_DEPTH_BUFFER_BIT)
        if not self.scene:
            return
        mvp, view = self._matrices()
        GL.glUseProgram(self._prog)
        u = self._u
        GL.glUniformMatrix4fv(u["uMVP"], 1, GL.GL_TRUE, mvp)
        GL.glUniformMatrix4fv(u["uView"], 1, GL.GL_TRUE, view)
        GL.glUniform1i(u["uColor"], 0)
        GL.glUniform1i(u["uNormal"], 1)
        GL.glUniform1i(u["uGloss"], 2)
        for i in range(4):
            GL.glEnableVertexAttribArray(i)
        passes = [("fill", None)]
        if self.wireframe and not pick:
            passes.append(("wire", None))
        for mode, _ in passes:
            if mode == "wire":
                GL.glPolygonMode(GL.GL_FRONT_AND_BACK, GL.GL_LINE)
                GL.glDepthFunc(GL.GL_LEQUAL)
            else:
                GL.glPolygonMode(GL.GL_FRONT_AND_BACK, GL.GL_FILL)
                GL.glEnable(GL.GL_POLYGON_OFFSET_FILL)
                GL.glPolygonOffset(1.0, 1.0)
                GL.glDepthFunc(GL.GL_LESS)
            for n, part in enumerate(self.scene.parts):
                if not part.shown:
                    continue
                vbo, ibo, count = self._part_buffers(part)
                GL.glBindBuffer(GL.GL_ARRAY_BUFFER, vbo)
                stride = 12 * 4
                for i, (size, off) in enumerate(((3, 0), (3, 12), (4, 24), (2, 40))):
                    GL.glVertexAttribPointer(i, size, GL.GL_FLOAT, False, stride, ctypes.c_void_p(off))
                GL.glBindBuffer(GL.GL_ELEMENT_ARRAY_BUFFER, ibo)
                if pick:
                    GL.glUniform1i(u["uFlat"], 1)
                    GL.glUniform4f(u["uFlatColor"], ((n + 1) & 255) / 255.0, ((n + 1) >> 8) / 255.0, 0, 1)
                elif mode == "wire":
                    GL.glUniform1i(u["uFlat"], 1)
                    sel = part is self.selected
                    GL.glUniform4f(u["uFlatColor"], *((1.0, 0.75, 0.1, 1) if sel else (0.1, 0.9, 1.0, 1)))
                else:
                    GL.glUniform1i(u["uFlat"], 0)
                    for unit, role, flag in ((0, "color", "uHasColor"), (1, "normal", "uHasNormal"),
                                             (2, "gloss", "uHasGloss")):
                        key = part.textures.get(role)
                        tex = self._texture(key) if key and key not in self.hidden_textures else None   # (made on unit 7)
                        GL.glActiveTexture(GL.GL_TEXTURE0 + unit)
                        GL.glBindTexture(GL.GL_TEXTURE_2D, tex or 0)
                        GL.glUniform1i(u[flag], 1 if tex else 0)
                    GL.glActiveTexture(GL.GL_TEXTURE0)
                    GL.glUniform1f(u["uTintAmount"], 0.0)    # the model as the game draws it, selected or not
                GL.glDrawElements(GL.GL_TRIANGLES, count, GL.GL_UNSIGNED_INT, None)
        GL.glPolygonMode(GL.GL_FRONT_AND_BACK, GL.GL_FILL)
        GL.glDisable(GL.GL_POLYGON_OFFSET_FILL)
        for i in range(4):
            GL.glDisableVertexAttribArray(i)
        GL.glUseProgram(0)

    def redraw(self):
        if self._ready:
            try:
                self._draw()
            except Exception as e:
                self._ready = False
                self.error = "OpenGL could not draw here: %s" % (str(e).strip() or e.__class__.__name__)
                if self.on_error:
                    self.after_idle(lambda: self.on_error(self.error))

    # ---- the mouse --------------------------------------------------------------------
    def _press(self, e, what):
        self.focus_set()
        self._drag = (what, e.x, e.y, e.x, e.y)

    def _motion(self, e):
        if not self._drag:
            return
        what, x0, y0, lx, ly = self._drag
        dx, dy = e.x - lx, e.y - ly
        self._drag = (what, x0, y0, e.x, e.y)
        if what == "turn":
            if dx or dy:
                self.yaw = (self.yaw - dx * 0.5) % 360.0
                self.pitch = max(-89.9, min(89.9, self.pitch + dy * 0.4))
                if self.on_turn:
                    self.on_turn()
        else:
            _, view = self._matrices()
            dist = (self._fit[1] if self._fit else self.radius * 3.3) * self.dist_scale
            k = dist * 2 * math.tan(math.radians(35.0) / 2) / max(1, self.winfo_height())   # the mouse's speed on the model
            self.pan += (-view[0, :3] * dx + view[1, :3] * dy).astype(np.float32) * k
        self.refresh()

    def _release(self, e):
        d = self._drag
        self._drag = None
        if d and d[0] == "turn" and abs(e.x - d[1]) + abs(e.y - d[2]) < 4:
            self.pick(e.x, e.y)

    def _zoom(self, step):
        self.dist_scale = max(0.15, min(4.0, self.dist_scale * (0.88 if step < 0 else 1 / 0.88)))
        self.refresh()

    def pick(self, x, y):
        """The part under (x, y): drawn once in flat colours, read back."""
        if not (self._ready and self.scene):
            return
        self.tkMakeCurrent()
        self._draw(pick=True)
        GL.glFinish()
        px = GL.glReadPixels(x, self.winfo_height() - 1 - y, 1, 1, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE)
        px = bytes(px) if not isinstance(px, np.ndarray) else px.tobytes()
        n = px[0] + (px[1] << 8)
        part = self.scene.parts[n - 1] if 0 < n <= len(self.scene.parts) else None
        self.selected = part
        self.refresh()
        if self.on_pick:
            self.on_pick(part)

    def select(self, part):
        self.selected = part
        self.refresh()

    def _read(self, background):
        self._background = background
        try:
            self._draw()
        finally:
            self._background = (0.16, 0.16, 0.17, 1.0)
        GL.glFinish()
        w, h = self.winfo_width(), self.winfo_height()
        GL.glPixelStorei(GL.GL_PACK_ALIGNMENT, 1)
        px = GL.glReadPixels(0, 0, w, h, GL.GL_RGB, GL.GL_UNSIGNED_BYTE)
        a = np.frombuffer(px if isinstance(px, (bytes, bytearray)) else px.tobytes(), np.uint8).reshape(h, w, 3)
        return a[::-1]

    def screenshot(self):
        """(h, w, 3) RGB of what is shown."""
        self.tkMakeCurrent()
        a = self._read(self._background)
        self.refresh()
        return a

    def screenshot_rgba(self):
        """(h, w, 4) RGBA of the model with a see-through background: drawn once
        on black and once on white, the difference is how see-through each pixel is."""
        if not (self._ready and self.scene):
            return None
        self.tkMakeCurrent()
        black = self._read((0, 0, 0, 1)).astype(np.float32)
        white = self._read((1, 1, 1, 1)).astype(np.float32)
        self.refresh()
        alpha = np.clip(255.0 - (white - black).mean(axis=2), 0, 255)
        rgb = np.where(alpha[..., None] > 0, black * 255.0 / np.maximum(alpha[..., None], 1), 0)
        return np.dstack([np.clip(rgb, 0, 255), alpha]).astype(np.uint8)
