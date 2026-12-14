# SPDX-License-Identifier: LGPL-2.1-or-later
"""ModernDisplay local version history (F15) — Gui-layer Python only.

A Versions panel that surfaces the fork's git-friendly file format
the way a cloud history surfaces versions, but local: every git commit
of the open document is a version row (time, author, one-line summary
of what changed, from the Document.xml diff), with Restore (checks out
that version) and Compare (shows the diff). The git mechanics stay
underneath: the panel is a reader over `git log` + the textconv
extraction (Document.xml out of the .FCStd zip), not a new versioning
system. No commit action — the user commits with git; the panel reads.

Headless-safe core: only `FreeCAD as App` at module level (plus
stdlib); Qt is imported lazily inside the UI functions, so the corpus
case can import this module under FreeCADCmd.

Probed facts this file relies on (probes f15_probe1/2/3, 26.3 binary):
- `git log --format=... -- <file>` lists the file's commits; `git show
  <rev>:<file>` yields the .FCStd bytes; Document.xml inside it is
  the diffable text (textconv does the same extraction).
- A Pad Length 5 -> 8 edit is an 11-line Document.xml diff whose only
  content change is `<Float value="5.0"/>` -> `<Float value="8.0"/>`
  inside the Pad's Length property. A Fillet added is a new `<Object
  type="PartDesign::Fillet" .../>` block (+149 lines, mostly its
  properties). A sketch-geometry edit changes the GeometryList
  entries. So the summary is derivable from a semantic diff of two
  parsed Document.xml files.
- Restore round-trips exactly: `git show v1` opened gives volume
  9680.0 and Pad Length 5.0 for the v1 model (probe 1, P3).
- Document.xml is NOT byte-stable across no-op saves: `LastModifiedDate`
  is rewritten on every save (Document::save), and on this 26.3 branch
  the deterministic-save freeze is defeated by the unconditional
  `RollbackExcludedNames.setValues` in `Document::save()` (PropertyLists
  has no equality guard, so it fires onChanged -> modifiedSinceSave
  before the freeze check — an App follow-up, not this piece). The
  summarizer therefore IGNORES the date/file noise lines instead of
  relying on byte-identical saves. The panel never prompts for
  DeterministicSave: the diff works without it, and the pref does not
  deliver byte-identical files on this branch anyway.
- `App.Document` has no `isModified()` / `Modified` attribute (probe
  f15_dirty_probe). Restore's dirty check is therefore saveCopy-to-temp
  + semantic Document.xml compare (see `_document_is_clean`).
- Shape properties (Part::PropertyPartShape: Shape, AddSubShape, ...)
  are skipped by the summarizer: their .brp pointers / ElementMap
  versions are recompute noise, not model changes. The summary comes
  from the driving properties (Length, Radius, ...) and the object
  list, never from the computed shape.
"""

import difflib
import io
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
import xml.etree.ElementTree as ET

import FreeCAD as App

try:
    import FreeCADGui as Gui
except Exception:
    Gui = None

# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------


class VersionsError(Exception):
    """A git / archive / parse failure with a plain-words message."""


# ---------------------------------------------------------------------------
# Noise: Document.xml lines the summarizer must never report
# ---------------------------------------------------------------------------

# Properties whose value changes on every save (or per file) without any
# model change. LastModifiedDate is rewritten by Document::save() on
# every save; CreationDate / FileName are per-file constants; TipName
# and RollbackExcludedNames are save bookkeeping. Visibility is view
# state, not model content — the visible solid is determined by the
# Tip, which is already reported via adds/removes (adding a feature
# hides the previous Tip, so without this the Fillet summary would
# read "Fillet added; Pad Visibility true -> false").
_NOISE_PROPS = frozenset((
    "CreationDate",
    "LastModifiedDate",
    "LastModifiedBy",
    "FileName",
    "TipName",
    "RollbackExcludedNames",
    "Comment",
    "Visibility",
))

# Computed-shape properties: .brp pointers and ElementMap versions are
# recompute noise, never the model change itself.
_SHAPE_PROP_TYPES = frozenset((
    "Part::PropertyPartShape",
))

# Object-tag attributes that are recompute state, not model changes.
_NOISE_OBJECT_ATTRS = frozenset(("Touched", "Invalid", "Error"))

_GIT_TIMEOUT = 60

# R-8 bounds: the history scan must stay bounded however long the
# file's history grows, and the 5 s panel poll must not re-scan it.
# Rows shown (and summaries computed) cap at the newest
# _MAX_VERSION_ROWS; the working-tree match scan parses at most
# _MAX_MATCH_SCAN revisions semantically (an exact-blob check covers
# a checkout of any age in one git process, no XML parse); and
# list_versions caches by (repo, relpath, HEAD, file mtime+size), so
# a poll tick on an unchanged file runs no log/show/parse at all.
_MAX_VERSION_ROWS = 100
_MAX_MATCH_SCAN = 100
_LIST_CACHE = {}
_LIST_CACHE_MAX = 8


def _fmt_num(value):
    """A float as the user would write it: 5.0 -> "5", 2.5 -> "2.5"."""
    try:
        f = float(value)
    except Exception:
        return str(value)
    if f == int(f) and abs(f) < 1e15:
        return str(int(f))
    return "%g" % f


def _fmt_value(value):
    """A parsed property value as a short string for the summary."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return _fmt_num(value)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, (list, tuple)):
        return ", ".join(_fmt_value(v) for v in value)
    text = str(value)
    return text if len(text) <= 40 else text[:37] + "..."


# ---------------------------------------------------------------------------
# git plumbing (stdlib subprocess only; no external script dependency)
# ---------------------------------------------------------------------------


def git_available():
    """True when a git binary is on PATH."""
    return shutil.which("git") is not None


def _run_git(repo, args, binary=False):
    """Run git -C <repo> <args>; return stdout (str, or bytes when
    binary). Raises VersionsError with git's stderr on failure."""
    cmd = ["git", "-C", repo] + list(args)
    try:
        proc = subprocess.run(
            cmd, capture_output=True, timeout=_GIT_TIMEOUT)
    except FileNotFoundError:
        raise VersionsError("git was not found on this machine")
    except subprocess.TimeoutExpired:
        raise VersionsError("git took too long (%s)" % " ".join(cmd))
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", "replace").strip()
        raise VersionsError("git %s failed: %s"
                            % (" ".join(args), err[:200] or "unknown error"))
    if binary:
        return proc.stdout
    return proc.stdout.decode("utf-8", "replace")


def find_repo(path):
    """The git repository root containing <path>, or None (not in a repo,
    or git missing)."""
    if not path or not git_available():
        return None
    directory = path if os.path.isdir(path) else os.path.dirname(path)
    if not directory:
        return None
    try:
        root = _run_git(directory, ["rev-parse", "--show-toplevel"]).strip()
    except VersionsError:
        return None
    return root or None


def _relpath(repo, path):
    return os.path.relpath(os.path.abspath(path), repo)


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------


def versions_state(doc):
    """(state, reason, info) for the Versions panel on <doc>.

    States: "no-doc" (nothing open), "unsaved" (no file yet),
    "no-git" (git missing), "no-repo" (file not in a repo), "ok".
    info holds repo + relpath when state is "ok"."""
    if doc is None:
        return ("no-doc", "No document open.", {})
    path = getattr(doc, "FileName", "") or ""
    if not path:
        return ("unsaved",
                "Save this document first — versions come from its file "
                "in git.", {})
    if not git_available():
        return ("no-git",
                "git was not found on this machine — versions need git "
                "on PATH.", {})
    repo = find_repo(path)
    if repo is None:
        return ("no-repo",
                "This file is not in a git repository yet — commit it "
                "once to start its history.", {})
    return ("ok", "", {"repo": repo, "relpath": _relpath(repo, path)})


def _working_tree_matches_version(repo, relpath, revs=None):
    """True when the working file's MODEL content equals some committed
    version of it. A restore leaves the working tree at an old
    version (dirty vs HEAD, but committed) — that is not an
    uncommitted edit, and a further restore must stay allowed.

    Bounded (R-8): an exact-blob check first (the working file's git
    blob hash against every blob the file has had, one git process,
    no XML parse — covers a checkout of any age), then a semantic
    scan of at most the newest _MAX_MATCH_SCAN revisions (a save
    rewrites LastModifiedDate, so byte equality alone would never
    hold after a reopen+save; the panel only ever restores from its
    newest _MAX_VERSION_ROWS rows, so the semantic window covers
    every restore the panel itself made). A semantic match older
    than the window reads as uncommitted — a safe refusal, never a
    silent overwrite."""
    path = os.path.join(repo, relpath)
    try:
        blob = _run_git(repo, ["hash-object", "--", relpath]).strip()
        raw = _run_git(repo, ["log", "--raw", "--format=", "--",
                              relpath])
        for line in raw.splitlines():
            # ":100644 100644 <old-blob> <new-blob> M\t<path>"
            fields = line.split()
            if len(fields) >= 4 and fields[3] == blob:
                return True
    except VersionsError:
        pass
    try:
        current = parse_document_xml(document_xml_current(path))
    except VersionsError:
        return False
    if revs is None:
        try:
            revs = _run_git(
                repo,
                ["log", "--max-count=%d" % _MAX_MATCH_SCAN,
                 "--format=%H", "--", relpath]).split()
        except VersionsError:
            return False
    for rev in list(revs)[:_MAX_MATCH_SCAN]:
        try:
            other = parse_document_xml(
                document_xml_at(repo, relpath, rev))
        except VersionsError:
            continue
        if _parsed_equal(other, current):
            return True
    return False


def _list_cache_key(repo, rel):
    """(repo, rel, HEAD, mtime_ns, size) or None when uncacheable
    (no HEAD yet, file unreadable). HEAD covers new commits; the
    file stat covers edits, saves, and checkouts. Staging alone
    cannot flip the uncommitted verdict (a staged genuine edit is
    still uncommitted; a staged restored version still matches a
    committed version), so the index need not be in the key."""
    try:
        head = _run_git(repo, ["rev-parse", "--verify", "HEAD"]).strip()
        st = os.stat(os.path.join(repo, rel))
    except (VersionsError, OSError):
        return None
    return (repo, rel, head, st.st_mtime_ns, st.st_size)


def list_versions(doc):
    """(rows, uncommitted, state, reason) for <doc>.

    rows is newest-first, capped at the newest _MAX_VERSION_ROWS:
    {hash, short, author, date, subject}. uncommitted is True when
    the file has genuine uncommitted edits (a working tree sitting
    at an old committed version, e.g. right after a restore, does
    not count). Cached by (repo, relpath, HEAD, file stat) so the
    panel's 5 s poll on an unchanged file runs no log/show/parse.
    A git failure raises VersionsError — never a silent
    uncommitted=False."""
    state, reason, info = versions_state(doc)
    if state != "ok":
        return ([], False, state, reason)
    repo = info["repo"]
    rel = info["relpath"]
    key = _list_cache_key(repo, rel)
    if key is not None and key in _LIST_CACHE:
        rows, uncommitted = _LIST_CACHE[key]
        return (list(rows), uncommitted, "ok", "")
    out = _run_git(repo, ["log",
                          "--max-count=%d" % _MAX_VERSION_ROWS,
                          "--format=%H%x00%an%x00%ci%x00%s%x1e",
                          "--", rel])
    rows = []
    for record in out.split("\x1e"):
        record = record.strip("\n")
        if not record.strip():
            continue
        parts = record.split("\x00")
        if len(parts) < 4:
            continue
        rows.append({
            "hash": parts[0],
            "short": parts[0][:7],
            "author": parts[1],
            "date": parts[2],
            "subject": parts[3],
        })
    status = _run_git(repo, ["status", "--porcelain", "--", rel])
    uncommitted = bool(status.strip()) and not \
        _working_tree_matches_version(
            repo, rel, revs=[r["hash"] for r in rows])
    if key is not None:
        if len(_LIST_CACHE) >= _LIST_CACHE_MAX:
            _LIST_CACHE.clear()
        _LIST_CACHE[key] = (list(rows), uncommitted)
    return (rows, uncommitted, "ok", "")


# ---------------------------------------------------------------------------
# Document.xml extraction + semantic parse
# ---------------------------------------------------------------------------


def _read_document_xml_from_zip(zip_bytes_or_path):
    """Document.xml out of a .FCStd (bytes or a path), LF-normalized."""
    try:
        if isinstance(zip_bytes_or_path, (bytes, bytearray)):
            zf = zipfile.ZipFile(io.BytesIO(bytes(zip_bytes_or_path)))
            close = True
        else:
            zf = zipfile.ZipFile(zip_bytes_or_path)
            close = True
        try:
            data = zf.read("Document.xml")
        finally:
            if close:
                zf.close()
    except (zipfile.BadZipFile, KeyError, OSError) as exc:
        raise VersionsError("not a readable .FCStd file (%s)" % exc)
    return data.decode("utf-8", "replace").replace("\r\n", "\n")


def document_xml_at(repo, relpath, rev):
    """Document.xml of <relpath> at git revision <rev>."""
    raw = _run_git(repo, ["show", "%s:%s" % (rev, relpath)], binary=True)
    return _read_document_xml_from_zip(raw)


def document_xml_current(path):
    """Document.xml of the working file at <path>."""
    return _read_document_xml_from_zip(path)


def _scalar_value(prop_elem):
    """The scalar value of a <Property> element, or None when it is a
    computed shape (skipped), a geometry list (handled separately), or
    unparseable."""
    ptype = prop_elem.get("type", "")
    if ptype in _SHAPE_PROP_TYPES:
        return None
    for child in prop_elem:
        tag = child.tag
        if tag == "Float":
            try:
                return float(child.get("value"))
            except (TypeError, ValueError):
                return None
        if tag == "Bool":
            return child.get("value") in ("true", "1")
        if tag == "String":
            return child.get("value", "")
        if tag == "Integer":
            try:
                return int(child.get("value"))
            except (TypeError, ValueError):
                return None
        if tag == "PropertyPlacement":
            try:
                return tuple(float(child.get(a, 0.0)) for a in
                             ("Px", "Py", "Pz", "Q0", "Q1", "Q2", "Q3"))
            except (TypeError, ValueError):
                return None
        if tag == "Link":
            return child.get("value", "")
        if tag == "LinkSub":
            subs = [s.get("value", "") for s in child.findall("Sub")]
            return (child.get("value", ""), subs)
        if tag == "LinkList":
            return [l.get("value", "") for l in child.findall("Link")]
    return None


def _geometry_signature(prop_elem):
    """A canonical string for a sketch GeometryList property, or None.
    Only used to DETECT a geometry change, never to describe it.
    Float literals are rounded to 9 significant digits: a reopen+save
    shifts computed values by 1 ULP (the same wobble that made the
    XZ_Plane quaternion read ...475 on disk vs ...476 after saveCopy),
    and a 1e-9 mm difference is not a geometry change."""
    for child in prop_elem:
        if child.tag == "GeometryList":
            parts = []
            for geom in child:
                attrs = " ".join("%s=%s" % (k, v)
                                 for k, v in sorted(geom.attrib.items()))
                kids = "".join(
                    ET.tostring(g, encoding="unicode")
                    for g in geom)
                parts.append("<%s %s>%s" % (geom.tag, attrs, kids))
            raw = "\n".join(parts)
            return re.sub(r"-?\d+\.\d+(?:[eE][-+]?\d+)?",
                          lambda m: "%.9g" % float(m.group(0)), raw)
    return None


def parse_document_xml(xml_text):
    """The model content of a Document.xml, as data.

    Returns {"objects": {name: {"type": str, "props": {name: value},
    "geometry": str-or-None}}}. Only model content: noise properties,
    computed shapes, and recompute-state attributes are excluded, so
    two parses compare equal when the model is unchanged."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise VersionsError("Document.xml does not parse (%s)" % exc)
    objects = {}
    objs_elem = root.find("Objects")
    if objs_elem is not None:
        for obj in objs_elem.findall("Object"):
            name = obj.get("name")
            if not name:
                continue
            objects[name] = {"type": obj.get("type", ""),
                             "props": {}, "geometry": None}
    data_elem = root.find("ObjectData")
    if data_elem is not None:
        for obj in data_elem.findall("Object"):
            name = obj.get("name")
            if name not in objects:
                objects[name] = {"type": "", "props": {}, "geometry": None}
            entry = objects[name]
            # Properties sit one level down: <Object><Properties>
            # <Property .../> — not directly under <Object>. The
            # <_Property> elements are transient/internal state and are
            # a different tag, so they are never read here.
            props_elem = obj.find("Properties")
            if props_elem is None:
                continue
            for prop in props_elem.findall("Property"):
                pname = prop.get("name")
                if not pname or pname in _NOISE_PROPS:
                    continue
                geom = _geometry_signature(prop)
                if geom is not None:
                    entry["geometry"] = geom
                    continue
                value = _scalar_value(prop)
                if value is not None:
                    entry["props"][pname] = value
    return {"objects": objects}


def _values_equal(a, b):
    """Tolerant equality: floats compare within 1e-9 (a reopen+save
    shifts a quaternion's last digit — 0.7071067811865475 on disk vs
    ...476 after saveCopy — and that is not a model change); lists and
    tuples compare element-wise (Placement, LinkSub)."""
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(
            _values_equal(x, y) for x, y in zip(a, b))
    if isinstance(a, float) or isinstance(b, float):
        try:
            return abs(float(a) - float(b)) <= 1e-9
        except Exception:
            return a == b
    return a == b


def _parsed_equal(a, b):
    """Semantic equality of two parsed Document.xml dicts, tolerant
    of the float64 text round-trip wobble (see _values_equal). Plain
    dict == would call a reopened doc 'dirty' on a 1-ULP quaternion
    shift and refuse every restore after a restore."""
    ao = a.get("objects", {})
    bo = b.get("objects", {})
    if set(ao) != set(bo):
        return False
    for name in ao:
        if ao[name].get("type") != bo[name].get("type"):
            return False
        if ao[name].get("geometry") != bo[name].get("geometry"):
            return False
        ap = ao[name].get("props", {})
        bp = bo[name].get("props", {})
        if set(ap) != set(bp):
            return False
        for key in ap:
            if not _values_equal(ap[key], bp[key]):
                return False
    return True


def _names_of(value):
    """The object names a link/list value refers to (as a set)."""
    if isinstance(value, str):
        return {value} if value else set()
    if isinstance(value, (list, tuple)):
        names = set()
        for item in value:
            if isinstance(item, str):
                names.add(item)
            elif isinstance(item, (list, tuple)):
                names.update(_names_of(item))
        return names
    return set()


def _explained_by_add_remove(old_value, new_value, added, removed):
    """True when a Tip/Group change is just the bookkeeping of objects
    being added or removed (the change is already reported as
    "<Name> added/removed"). A Tip move to an EXISTING object is a real
    change and is not explained.

    - Gained names all newly added: the Tip/Group moved because the
      object was added (the lost side is just the previous Tip — it
      still exists, it only stopped being the Tip).
    - Nothing gained, lost names all removed: the Group shrank because
      the object was removed.
    Anything else (notably a Tip move to an existing object) is a
    real change and is reported."""
    old_names = _names_of(old_value)
    new_names = _names_of(new_value)
    gained = new_names - old_names
    lost = old_names - new_names
    if gained and gained <= added:
        return True
    if not gained and lost and lost <= removed:
        return True
    return False


def summarize_change(old, new):
    """One-line summary of the model change from parsed <old> to parsed
    <new> (either may be None: None means 'no earlier version').

    Rules, in order: objects added / removed by name; changed driving
    property values as "<Obj> <Prop> <old> -> <new>"; sketch geometry
    changes as "<Sketch> geometry changed". Noise (dates, file name,
    save bookkeeping, computed shapes, recompute state) never appears.
    A Tip/Group change that only mirrors an add/remove is bookkeeping
    of that add/remove, not a change of its own. No semantic change
    -> "Saved (no model change)"."""
    if new is None:
        return "Saved (no model change)"
    if old is None:
        return "Initial version"
    old_objs = old.get("objects", {})
    new_objs = new.get("objects", {})
    added = set(new_objs) - set(old_objs)
    removed = set(old_objs) - set(new_objs)
    changes = []
    for name in sorted(added):
        changes.append("%s added" % name)
    for name in sorted(removed):
        changes.append("%s removed" % name)
    for name in sorted(set(old_objs) & set(new_objs)):
        o_props = old_objs[name].get("props", {})
        n_props = new_objs[name].get("props", {})
        for pname in sorted(set(o_props) & set(n_props)):
            if not _values_equal(o_props[pname], n_props[pname]):
                if pname in ("Tip", "Group") and _explained_by_add_remove(
                        o_props[pname], n_props[pname], added, removed):
                    continue
                changes.append("%s %s %s -> %s"
                               % (name, pname,
                                  _fmt_value(o_props[pname]),
                                  _fmt_value(n_props[pname])))
        for pname in sorted(set(n_props) - set(o_props)):
            changes.append("%s %s set to %s"
                           % (name, pname, _fmt_value(n_props[pname])))
        for pname in sorted(set(o_props) - set(n_props)):
            changes.append("%s %s cleared" % (name, pname))
        if old_objs[name].get("geometry") != new_objs[name].get("geometry"):
            changes.append("%s geometry changed" % name)
    if not changes:
        return "Saved (no model change)"
    if len(changes) <= 2:
        return "; ".join(changes)
    return "; ".join(changes[:2]) + " (+%d more)" % (len(changes) - 2)


def _parent_rev(repo, rev):
    """The parent of <rev>, or None for a root commit."""
    try:
        return _run_git(repo, ["rev-parse", "--verify", rev + "^"]).strip()
    except VersionsError:
        return None


def summarize_version(repo, relpath, rev):
    """The one-line summary of revision <rev> (vs its parent)."""
    new_xml = document_xml_at(repo, relpath, rev)
    new = parse_document_xml(new_xml)
    parent = _parent_rev(repo, rev)
    if parent is None:
        return "Initial version"
    old_xml = document_xml_at(repo, relpath, parent)
    old = parse_document_xml(old_xml)
    return summarize_change(old, new)


def compare_text(repo, relpath, rev):
    """(diff_text, n_hidden) — the unified Document.xml diff of <rev>
    vs its parent, with the noise lines filtered out (dates, file
    name, save bookkeeping, recompute state). The root commit diffs
    against empty.

    Noise is tracked by property BLOCK, not by line: a noise
    property's value sits on its own line (<String value="..."/>)
    that never carries the property name, so a line-only regex would
    miss it. A <Property name="<noise>"> line opens a noise block;
    </Property> closes it; +/- lines inside are hidden."""
    new_xml = document_xml_at(repo, relpath, rev)
    parent = _parent_rev(repo, rev)
    old_xml = (document_xml_at(repo, relpath, parent)
               if parent is not None else "")
    raw = list(difflib.unified_diff(
        old_xml.splitlines(), new_xml.splitlines(),
        fromfile="parent", tofile=rev[:7], lineterm=""))
    kept = []
    hidden = 0
    in_noise = False
    for line in raw:
        body = line[1:] if line[:1] in ("+", "-", " ") else line
        if "<Property name=\"" in body:
            in_noise = any(('name="%s"' % noise) in body
                           for noise in _NOISE_PROPS)
        if line.startswith(("+", "-")) and not line.startswith(("+++", "---")):
            if in_noise or _is_noise_diff_line(line):
                hidden += 1
                continue
        kept.append(line)
        if "</Property>" in body:
            in_noise = False
    return ("\n".join(kept) + "\n", hidden)


_NOISE_LINE_RES = (
    re.compile(r'name="(CreationDate|LastModifiedDate|LastModifiedBy|'
               r'FileName|TipName|RollbackExcludedNames|Comment)"'),
    re.compile(r'\b(Touched|Invalid|Error)="'),
)


def _is_noise_diff_line(line):
    return any(rx.search(line) for rx in _NOISE_LINE_RES)


# ---------------------------------------------------------------------------
# Restore
# ---------------------------------------------------------------------------


def _document_is_clean(doc, path):
    """True when the open document matches the file on disk.

    App.Document has no isModified() (probed) — so this saves a copy
    to temp and compares the SEMANTIC model content (noise-filtered,
    same parse as the summarizer). A dirty document, or a file changed
    under it, compares unequal."""
    tmp = None
    try:
        fd, tmp = tempfile.mkstemp(suffix=".FCStd")
        os.close(fd)
        doc.saveCopy(tmp)
        disk = parse_document_xml(document_xml_current(path))
        mem = parse_document_xml(document_xml_current(tmp))
        return _parsed_equal(disk, mem)
    except Exception:
        # A comparison failure is a refusal, not a crash: never restore
        # on an unknown state.
        return False
    finally:
        if tmp:
            try:
                os.remove(tmp)
            except OSError:
                pass


def _restore_blocked_reason():
    """Why a restore must not close the document right now, or None.
    A guided panel (or any task dialog, e.g. sketch edit) open on
    the document means closing it would strand that panel on a dead
    document. Headless there is no panel, so no block; in the GUI an
    unanswerable check refuses — unknown state is a refusal."""
    # Headless (FreeCADCmd): FreeCADGui imports but has no
    # Control and no main window — no panel can be open, so
    # no block. Only when a GUI is actually up does an
    # unanswerable check refuse.
    if Gui is None or not hasattr(Gui, "Control"):
        return None
    try:
        if Gui.getMainWindow() is None:
            return None
    except Exception:
        return None
    try:
        import ModernDisplayGuided as Guided
        if Guided.guided_panel_open():
            return ("Close the open panel first, then restore.")
    except Exception:
        return ("Could not check for an open panel — "
                "not restoring.")
    try:
        if Gui.Control.activeTaskDialog() is not None:
            return ("Close the open panel first, then restore.")
    except Exception:
        return ("Could not check for an open panel — "
                "not restoring.")
    return None


def restore_version(doc, rev):
    """Check out revision <rev> of the open document's file and reopen
    it. Returns (new_doc, message).

    Refuses (returns (None, reason)) when the document is unsaved, not
    in git, a panel is open on it, dirty (unsaved in-memory changes),
    the file has genuine uncommitted changes, the revision does not
    contain the file, or the document will not close — a checkout
    would destroy work, or strand a panel, in all those cases. A
    working tree sitting at an old committed version (right after a
    restore) is not an uncommitted change, so a further restore stays
    allowed. The current version stays in git history, so restoring
    back is the same operation on the newest row.

    Order is the honesty rule (R-8, C-B5): validate, then CLOSE and
    verify the document is gone, only then check out, then reopen
    and verify the reopened file matches the revision semantically.
    "Restored" is reported only after that verification — never
    while the old in-memory document is still open over a checked-out
    file (its next save would silently overwrite the restore)."""
    if doc is None:
        return (None, "No document open.")
    state, reason, info = versions_state(doc)
    if state != "ok":
        return (None, reason)
    blocked = _restore_blocked_reason()
    if blocked:
        return (None, blocked)
    repo = info["repo"]
    rel = info["relpath"]
    path = getattr(doc, "FileName", "") or ""
    name = doc.Name
    for other_name, other in list(App.listDocuments().items()):
        if other_name != name and \
                os.path.abspath(getattr(other, "FileName", "") or "") \
                == os.path.abspath(path):
            return (None, "This file is also open as %s — close that "
                          "copy first, then restore." % other_name)
    if not _document_is_clean(doc, path):
        return (None, "Unsaved changes — save first, then restore.")
    try:
        status = _run_git(repo, ["status", "--porcelain", "--", rel])
    except VersionsError as exc:
        return (None, str(exc))
    if status.strip() and not _working_tree_matches_version(repo, rel):
        return (None, "Uncommitted changes — commit or stash first, "
                      "then restore.")
    # Validate the revision BEFORE closing anything: a bad rev must
    # leave the document open and the file untouched.
    try:
        full_rev = _run_git(
            repo, ["rev-parse", "--verify",
                   "%s^{commit}" % rev]).strip()
        _run_git(repo, ["cat-file", "-e", "%s:%s" % (full_rev, rel)])
    except VersionsError:
        return (None, "Version %s does not contain this file — "
                      "nothing restored." % rev[:7])
    # Close first, and prove it: a close that raises or silently
    # leaves the document open refuses the restore with the file
    # still untouched.
    try:
        App.closeDocument(name)
    except Exception as exc:
        return (None, "The document would not close (%s) — "
                      "nothing restored, file untouched." % exc)
    if name in App.listDocuments():
        return (None, "The document would not close — "
                      "nothing restored, file untouched.")
    try:
        _run_git(repo, ["checkout", full_rev, "--", rel])
    except VersionsError as exc:
        try:
            App.openDocument(path)
            reopened = " The document was reopened unchanged."
        except Exception:
            reopened = (" The document is closed; reopen the file "
                        "to continue.")
        return (None, "Checkout of %s failed (%s) — not restored.%s"
                      % (rev[:7], exc, reopened))
    try:
        new_doc = App.openDocument(path)
    except Exception as exc:
        return (None, "Checked out %s but the file would not reopen "
                      "(%s) — the version is still in git history."
                      % (rev[:7], exc))
    # Prove the reopened document is the restored version before
    # saying so: same file, and the file's model content matches
    # the revision's semantically.
    try:
        matches = (
            new_doc is not None
            and os.path.abspath(
                getattr(new_doc, "FileName", "") or "")
            == os.path.abspath(path)
            and _parsed_equal(
                parse_document_xml(
                    document_xml_at(repo, rel, full_rev)),
                parse_document_xml(document_xml_current(path))))
    except VersionsError:
        matches = False
    if not matches:
        return (None, "Checked out %s and reopened, but the reopened "
                      "document does not match that version — not "
                      "reporting it restored." % rev[:7])
    return (new_doc, "Restored %s." % rev[:7])


# ---------------------------------------------------------------------------
# Summary cache (git show per row is slow on a long history; a revision's
# summary never changes, so cache by (repo, relpath, rev), capped).
# ---------------------------------------------------------------------------

_SUMMARY_CACHE = {}
_SUMMARY_CACHE_MAX = 256


def _cached_summary(repo, relpath, rev):
    key = (repo, relpath, rev)
    if key in _SUMMARY_CACHE:
        return _SUMMARY_CACHE[key]
    summary = summarize_version(repo, relpath, rev)
    if len(_SUMMARY_CACHE) >= _SUMMARY_CACHE_MAX:
        _SUMMARY_CACHE.clear()
    _SUMMARY_CACHE[key] = summary
    return summary


# ---------------------------------------------------------------------------
# UI — Qt is imported lazily so the core above stays headless-importable.
# ---------------------------------------------------------------------------

_VERSIONS_DOCK_OBJECT_NAME = "ModernVersionsDock"
_VERSIONS_DOCK_TITLE = "Modern Versions"
_POLL_MS = 5000


def _qt():
    """(QtWidgets, QtCore) — imported on demand, None-safe headless."""
    from PySide6 import QtWidgets, QtCore
    return QtWidgets, QtCore


class VersionsPanel(object):
    """The Versions panel widget (built lazily; see build())."""

    def __init__(self):
        self._widget = None
        self._list = None
        self._status = None
        self._restore_btn = None
        self._compare_btn = None
        self._timer = None
        self._row_keys = []
        self._last_note = None

    def build(self):
        QtWidgets, QtCore = _qt()
        if self._widget is not None:
            return self._widget
        widget = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(widget)
        layout.setContentsMargins(6, 6, 6, 6)
        self._status = QtWidgets.QLabel("Versions")
        self._status.setWordWrap(True)
        layout.addWidget(self._status)
        self._list = QtWidgets.QListWidget(widget)
        self._list.setSelectionMode(
            QtWidgets.QAbstractItemView.SingleSelection)
        layout.addWidget(self._list, 1)
        btn_row = QtWidgets.QHBoxLayout()
        self._restore_btn = QtWidgets.QPushButton("Restore", widget)
        self._compare_btn = QtWidgets.QPushButton("Compare", widget)
        refresh_btn = QtWidgets.QPushButton("Refresh", widget)
        btn_row.addWidget(self._restore_btn)
        btn_row.addWidget(self._compare_btn)
        btn_row.addStretch(1)
        btn_row.addWidget(refresh_btn)
        layout.addLayout(btn_row)
        self._reason = QtWidgets.QLabel("", widget)
        self._reason.setObjectName("ModernVersionsReason")
        self._reason.setWordWrap(True)
        layout.addWidget(self._reason)
        self._restore_btn.clicked.connect(self._on_restore)
        self._compare_btn.clicked.connect(self._on_compare)
        refresh_btn.clicked.connect(self.refresh)
        self._list.itemSelectionChanged.connect(self._sync_buttons)
        self._list.itemDoubleClicked.connect(self._on_compare)
        self._timer = QtCore.QTimer(widget)
        self._timer.setInterval(_POLL_MS)
        self._timer.timeout.connect(self.refresh)
        self._widget = widget
        self._sync_buttons()
        return widget

    # -- dock show/hide drives the poll (no git subprocess while hidden)
    def showEvent(self):
        if self._timer is not None:
            self._timer.start()

    def hideEvent(self):
        if self._timer is not None:
            self._timer.stop()

    def _sync_buttons(self):
        enabled = self._list is not None and bool(
            self._list.selectedItems())
        if self._restore_btn is not None:
            self._restore_btn.setEnabled(enabled)
        if self._compare_btn is not None:
            self._compare_btn.setEnabled(enabled)
        reason = getattr(self, "_reason", None)
        if reason is not None:
            reason.setText(
                "" if enabled else
                "Restore and Compare are not applicable until "
                "a version is selected in the list.")

    def _selected_rev(self):
        if self._list is None:
            return None
        items = self._list.selectedItems()
        if not items:
            return None
        QtWidgets, QtCore = _qt()
        return items[0].data(QtCore.Qt.UserRole)

    def _set_status(self, text):
        if self._status is not None:
            import ModernDisplayPanelBase as _PanelBase
            self._status.setText(_PanelBase.plain_user_text(text))

    def _set_note(self, text):
        """The poll's status line — set only when the computed note
        actually changed. An action message (Restore refused, Restored
        ...) set via _set_status must NOT be clobbered by the next
        5 s poll tick: the note is only rewritten when the underlying
        state (row set, uncommitted flag, reason) changes, so the
        action message persists until something real changes."""
        if text != self._last_note:
            self._last_note = text
            self._set_status(text)

    def refresh(self):
        """Rebuild the row list from git log (summaries cached by rev).
        Skips the rebuild when the row set is unchanged, so the 5 s
        poll never flickers or steals the selection."""
        if self._widget is None:
            return
        doc = App.ActiveDocument
        try:
            rows, uncommitted, state, reason = list_versions(doc)
        except VersionsError as exc:
            self._set_status(str(exc))
            return
        if state != "ok":
            self._list.clear()
            self._row_keys = []
            self._set_note(reason)
            self._sync_buttons()
            return
        state2, _reason, info = versions_state(doc)
        repo = info["repo"]
        rel = info["relpath"]
        keys = [r["hash"] for r in rows]
        if keys != self._row_keys:
            QtWidgets, QtCore = _qt()
            self._list.clear()
            for row in rows:
                try:
                    summary = _cached_summary(repo, rel, row["hash"])
                except VersionsError:
                    summary = "(could not read this version)"
                date = row["date"][:16]
                text = "%s  %s  %s  (%s)" % (
                    date, row["author"], summary, row["short"])
                item = QtWidgets.QListWidgetItem(text)
                item.setData(QtCore.Qt.UserRole, row["hash"])
                item.setToolTip("Commit %s — %s" % (row["hash"],
                                                     row["subject"]))
                self._list.addItem(item)
            self._row_keys = keys
        if len(rows) >= _MAX_VERSION_ROWS:
            note = "newest %d versions" % _MAX_VERSION_ROWS
        else:
            note = "%d version%s" % (len(rows),
                                     "" if len(rows) == 1 else "s")
        if uncommitted:
            note += " — uncommitted changes (commit to make a version)"
        self._set_note(note)
        self._sync_buttons()

    def _on_restore(self):
        rev = self._selected_rev()
        if not rev:
            return
        doc = App.ActiveDocument
        try:
            _new_doc, message = restore_version(doc, rev)
        except VersionsError as exc:
            self._set_status(str(exc))
            return
        self._set_status(message)
        self.refresh()

    def _on_compare(self, _item=None):
        rev = self._selected_rev()
        if not rev:
            return
        doc = App.ActiveDocument
        state, _reason, info = versions_state(doc)
        if state != "ok":
            self._set_status(_reason)
            return
        try:
            diff, hidden = compare_text(info["repo"], info["relpath"], rev)
            summary = _cached_summary(info["repo"], info["relpath"], rev)
        except VersionsError as exc:
            self._set_status(str(exc))
            return
        QtWidgets, QtCore = _qt()
        dialog = QtWidgets.QDialog(self._widget)
        dialog.setWindowTitle("Compare %s — %s" % (rev[:7], summary))
        dialog.setMinimumSize(700, 500)
        layout = QtWidgets.QVBoxLayout(dialog)
        head = QtWidgets.QLabel(summary)
        head.setWordWrap(True)
        layout.addWidget(head)
        if hidden:
            layout.addWidget(QtWidgets.QLabel(
                "%d unchanged date/bookkeeping line%s hidden."
                % (hidden, "" if hidden == 1 else "s")))
        view = QtWidgets.QTextEdit(dialog)
        view.setReadOnly(True)
        view.setPlainText(diff if diff.strip() else
                          "(no model change in this version)")
        view.setFontFamily("monospace")
        layout.addWidget(view, 1)
        close_btn = QtWidgets.QPushButton("Close", dialog)
        close_btn.clicked.connect(dialog.accept)
        layout.addWidget(close_btn)
        dialog.exec()


_PANEL = VersionsPanel()


def versions_panel():
    """The singleton panel (builds its widget on first use)."""
    return _PANEL


def versions_dock():
    """The Versions dock widget, or None when absent / headless."""
    if Gui is None:
        return None
    QtWidgets, QtCore = _qt()
    main = Gui.getMainWindow()
    if main is None:
        return None
    return main.findChild(QtWidgets.QDockWidget,
                          _VERSIONS_DOCK_OBJECT_NAME)


def ensure_versions_dock():
    """Create (or raise) the bottom Versions dock, tabbed with the
    timeline strip when it exists. Returns the dock or None."""
    if Gui is None:
        return None
    QtWidgets, QtCore = _qt()
    main = Gui.getMainWindow()
    if main is None:
        return None
    dock = versions_dock()
    if dock is None:
        dock = QtWidgets.QDockWidget(_VERSIONS_DOCK_TITLE, main)
        dock.setObjectName(_VERSIONS_DOCK_OBJECT_NAME)
        dock.setAllowedAreas(QtCore.Qt.BottomDockWidgetArea)
        panel = versions_panel()
        dock.setWidget(panel.build())
        main.addDockWidget(QtCore.Qt.BottomDockWidgetArea, dock)
        timeline = main.findChild(QtWidgets.QDockWidget, "ModernTimeline")
        if timeline is not None:
            main.tabifyDockWidget(timeline, dock)

        class _DockEventFilter(QtCore.QObject):
            """Starts the panel poll while the dock is visible, stops
            it when hidden (no git subprocess while the panel is
            closed). Defined here, not at module level: QtCore is a
            lazy import, and the module must import headless."""
            def __init__(self, dock, panel):
                super(_DockEventFilter, self).__init__(dock)
                self._panel = panel

            def eventFilter(self, obj, event):
                if event.type() == QtCore.QEvent.Show:
                    self._panel.showEvent()
                elif event.type() == QtCore.QEvent.Hide:
                    self._panel.hideEvent()
                return False

        dock.installEventFilter(_DockEventFilter(dock, panel))
    dock.show()
    dock.raise_()
    versions_panel().refresh()
    return dock


def hide_versions_dock():
    """Close the Versions dock (used by the D8 off-switch)."""
    dock = versions_dock()
    if dock is not None:
        versions_panel().hideEvent()
        dock.close()


class VersionsCommand(object):
    """Modern_Versions — open / raise the Versions panel."""

    def GetResources(self):
        return {
            "MenuText": "Versions",
            "ToolTip": "Local version history — every saved version of "
                       "this document, from git",
        }

    def IsActive(self):
        try:
            import ModernDisplayCmd as Cmd
            return Cmd.versions_enabled()
        except Exception:
            return True

    def Activated(self):
        ensure_versions_dock()
