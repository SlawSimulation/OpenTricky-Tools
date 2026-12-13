"""Checking for a new version of the texture tool, and installing it.

Releases are published on GitHub (SlawSimulation/OpenTricky-Tools) with tags
texture-tool-v<version>, each with the tool's folder as a zip. A released
copy of the tool has a version.txt (written by the release workflow); a copy
without one (a git checkout) is a development copy: it is never checked or
updated, so work in progress is never overwritten.
"""
import io
import json
import os
import re
import shutil
import tempfile
import urllib.request
import zipfile

REPOSITORY = "SlawSimulation/OpenTricky-Tools"
TAG_PREFIX = "texture-tool-v"
RELEASES_API = "https://api.github.com/repos/%s/releases?per_page=50" % REPOSITORY
RELEASES_PAGE = "https://github.com/%s/releases" % REPOSITORY
VERSION_FILE = "version.txt"
KEEP = {"texturetool-settings.json"}          # yours: never replaced by an update
TIMEOUT = 8                                    # seconds


class UpdateError(Exception):
    pass


def current_version(tool_dir):
    """The version of this copy (from version.txt), or None for a development copy."""
    try:
        with open(os.path.join(tool_dir, VERSION_FILE), "r", encoding="utf-8") as h:
            return h.read().strip() or None
    except OSError:
        return None


def version_key(version):
    """"1.10" -> (1, 10): versions compared number by number."""
    return tuple(int(n) for n in re.findall(r"\d+", version))


def is_newer(latest, current):
    return version_key(latest) > version_key(current)


def _get(url):
    request = urllib.request.Request(url, headers={"User-Agent": "OpenTricky-Texture-Tool",
                                                   "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        return response.read()


def latest_release():
    """The newest published texture tool release: {"version", "notes", "page", "zip"}
    (zip: the download address of its .zip), or None when there is none."""
    try:
        releases = json.loads(_get(RELEASES_API))
    except Exception as e:                    # offline, GitHub down, ...: said, never fatal
        raise UpdateError("could not reach GitHub (%s)" % e)
    best = None
    for r in releases:
        tag = r.get("tag_name", "")
        if r.get("draft") or r.get("prerelease") or not tag.startswith(TAG_PREFIX):
            continue
        version = tag[len(TAG_PREFIX):]
        zips = [a["browser_download_url"] for a in r.get("assets", []) if a.get("name", "").endswith(".zip")]
        if not zips or not version_key(version):
            continue
        if best is None or is_newer(version, best["version"]):
            best = {"version": version, "notes": r.get("body") or "", "page": r.get("html_url") or RELEASES_PAGE,
                    "zip": zips[0]}
    return best


def install(release, tool_dir):
    """Downloads `release` and puts its files over this copy's (your settings
    are kept). The tool must be started again to use them."""
    try:
        data = _get(release["zip"])
    except Exception as e:
        raise UpdateError("the download failed (%s)" % e)
    with tempfile.TemporaryDirectory() as tmp:
        try:
            zipfile.ZipFile(io.BytesIO(data)).extractall(tmp)
        except zipfile.BadZipFile:
            raise UpdateError("the download is not a zip file")
        # The zip holds one folder (OpenTricky-Custom-Texture-Tool-<version>\).
        entries = os.listdir(tmp)
        root = os.path.join(tmp, entries[0]) if len(entries) == 1 and os.path.isdir(
            os.path.join(tmp, entries[0])) else tmp
        if not os.path.isfile(os.path.join(root, "texturetool.py")):
            raise UpdateError("the download does not hold the texture tool")
        for folder, _dirs, files in os.walk(root):
            for name in files:
                src = os.path.join(folder, name)
                rel = os.path.relpath(src, root)
                if rel in KEEP:
                    continue
                dst = os.path.join(tool_dir, rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
