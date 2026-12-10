#!/usr/bin/env python3
"""Fill, export and check the drawings' metadata and PNGs.

Subcommands:

  fill [--titles FILE] [SVG...]
      Write the empty title, creator, rights, date and licence fields into
      each SVG's <metadata>. Never overwrites a field that has a value.
      Without SVG arguments, fills every *.svg at the repository root.
  export SVG...
      Export <name>.svg to <name>.png (page area, 300 DPI) with headless
      Inkscape 1.x and store the SVG's fingerprint in the PNG.
  check [--export | --fix] [SVG...]
      The pre-commit check. Without SVG arguments, checks the staged SVGs.
      Reads SVGs and PNGs from the index. With --export, re-exports stale
      PNGs and then stops so they can be staged. With --fix (the hook),
      fills empty metadata fields (asking for a missing title on the
      terminal), re-exports stale PNGs, stages both and passes.

These scripts change SVG metadata only, never shapes, layout or styling.
Python 3.11+ standard library only.
"""

import argparse
import collections
import datetime
import hashlib
import os
import re
import shlex
import shutil
import struct
import subprocess
import sys
import tempfile
import tomllib
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path
from xml.sax.saxutils import escape

LICENSE_URL = "https://creativecommons.org/licenses/by-sa/4.0/"
EXPORT_DPI = 300
EXPORT_TIMEOUT = 600  # seconds for one Inkscape export
PNG_FINGERPRINT_KEY = "drawings-svg-sha256"
AUTHOR_FILE = "author.toml"

NS = {
    "dc": "http://purl.org/dc/elements/1.1/",
    "cc": "http://creativecommons.org/ns#",
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
}
DC, CC, RDF = NS["dc"], NS["cc"], NS["rdf"]

# Field order follows Inkscape's metadata editor.
FIELDS = ("title", "date", "creator", "rights", "license")
LABELS = {"title": "title", "date": "date", "creator": "creator",
          "rights": "rights", "license": "licence"}
QNAMES = {"title": b"dc:title", "date": b"dc:date", "creator": b"dc:creator",
          "rights": b"dc:rights", "license": b"cc:license"}

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

# Characters XML 1.0 cannot hold, even escaped.
_NOT_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


class DrawingsError(Exception):
    """A refusal or failure, reported to the user without a traceback."""


# --------------------------------------------------------------------------
# git helpers

def git(args, cwd, check=True):
    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True,
                            stdin=subprocess.DEVNULL)
    if check and result.returncode != 0:
        raise DrawingsError("git %s failed: %s" % (
            " ".join(args), result.stderr.decode(errors="replace").strip()))
    return result


def _git_path(out):
    """A path git printed on a line of its own. fsdecode: a path need not
    be UTF-8, and it round-trips to the file system and to git."""
    return os.fsdecode(out.rstrip(b"\r\n"))


def repo_root(cwd="."):
    result = git(["rev-parse", "--show-toplevel"], cwd, check=False)
    if result.returncode != 0:
        raise DrawingsError("not inside a git repository: %s" % Path(cwd).resolve())
    return Path(_git_path(result.stdout)).resolve()


def main_clone_root(cwd="."):
    """The main clone's root, also from a linked worktree (via the common dir)."""
    out = _git_path(git(["rev-parse", "--git-common-dir"], cwd).stdout)
    return (Path(cwd) / out).resolve().parent


def author_path(cwd="."):
    return main_clone_root(cwd) / AUTHOR_FILE


def index_blob(root, path):
    """The staged content of path, or None if it is not in the index."""
    # ":0:" so a name such as "1:x.svg" is not read as stage 1 of x.svg.
    result = git(["cat-file", "blob", ":0:" + path], root, check=False)
    return result.stdout if result.returncode == 0 else None


def matches_index(root, path):
    """True when the working-tree file is what git would stage: hashed with
    git's own clean conversion (core.autocrlf, eol and filter attributes),
    so CRLF on disk against LF in the index is not a difference."""
    staged = git(["rev-parse", "-q", "--verify", ":0:" + path], root, check=False)
    on_disk = git(["hash-object", "--", path], root, check=False)
    return (staged.returncode == 0 and on_disk.returncode == 0
            and staged.stdout.strip() == on_disk.stdout.strip())


def head_blob(root, path):
    result = git(["cat-file", "blob", "HEAD:" + path], root, check=False)
    return result.stdout if result.returncode == 0 else None


def staged_paths(root):
    """Paths added, copied or modified in the index. --no-renames makes a
    renamed file show up as added, so it is checked too."""
    out = git(["diff", "--cached", "--name-only", "--no-renames",
               "--diff-filter=ACM", "-z"], root).stdout
    return [os.fsdecode(p) for p in out.split(b"\0") if p]


def first_commit_year(root, rel):
    """Year of the commit that added this path; this year if not committed.

    No --follow: a drawing committed as a near-copy of another (a wide
    variant, say) gets its own year, not the original's. A renamed file
    gets the year of the rename.
    """
    # Literal: a name such as a[1].svg must not match a1.svg's history.
    out = git(["--literal-pathspecs", "log", "--diff-filter=A", "--format=%ad",
               "--date=format:%Y", "--", rel], root, check=False).stdout
    lines = out.decode("ascii", "replace").split()  # years only
    return lines[-1] if lines else str(datetime.date.today().year)


def relative_to_root(root, path):
    p = Path(path).resolve()
    try:
        return p.relative_to(root).as_posix()
    except ValueError:
        raise DrawingsError("%s is outside the repository %s" % (path, root))


# --------------------------------------------------------------------------
# Markup scanner: locates elements by byte offset so that edits touch only
# the bytes inside <metadata>. Values are read with ElementTree.

_MARKUP = re.compile(
    rb"<!--.*?-->"
    rb"|<!\[CDATA\[.*?\]\]>"
    rb"|<\?.*?\?>"
    rb"|<!DOCTYPE(?:[^\[>]|\[.*?\])*>"
    rb"|<(?P<close>/)?(?P<name>[^\s/>!?]+)"
    rb"(?:\s+[^\s=/>]+\s*=\s*(?:\"[^\"]*\"|'[^']*'))*\s*(?P<selfclose>/)?>",
    re.S)
_XMLNS = re.compile(rb"""\sxmlns:([\w.-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')""")
_WS = re.compile(rb"[ \t\r\n]*")


class Node:
    __slots__ = ("qname", "start", "open_end", "end", "self_closing",
                 "parent", "children")

    def __init__(self, qname, start, open_end, parent, self_closing):
        self.qname = qname
        self.start = start          # offset of '<'
        self.open_end = open_end    # offset after the start tag's '>'
        self.end = None             # offset after the end tag's '>'
        self.self_closing = self_closing
        self.parent = parent
        self.children = []

    @property
    def local(self):
        return self.qname.rpartition(b":")[2]

    def find(self, qname):
        """First descendant with this qualified name, depth first."""
        for child in self.children:
            if child.qname == qname:
                return child
            found = child.find(qname)
            if found is not None:
                return found
        return None


def _text(raw):
    """Bytes from the drawing as text for a message or a comparison. They
    need not be UTF-8: a bad byte becomes U+FFFD, never an exception."""
    return raw.decode("utf-8", "replace")


def scan(data):
    """Return (root element, its first <metadata> child or None).

    Stops once the metadata element is closed, so its subtree is complete.
    """
    root = meta = None
    stack = []
    pos = 0
    while True:
        i = data.find(b"<", pos)
        if i < 0:
            break
        m = _MARKUP.match(data, i)
        if m is None:
            raise DrawingsError("cannot read the markup at byte %d" % i)
        pos = m.end()
        qname = m.group("name")
        if qname is None:
            continue
        if m.group("close"):
            if not stack or stack[-1].qname != qname:
                raise DrawingsError("unexpected </%s> at byte %d" % (_text(qname), i))
            node = stack.pop()
            node.end = pos
            if node is meta:
                return root, meta
            continue
        parent = stack[-1] if stack else None
        node = Node(qname, i, pos, parent, bool(m.group("selfclose")))
        if parent is not None:
            parent.children.append(node)
        elif root is None:
            root = node
        else:
            raise DrawingsError("more than one root element")
        if meta is None and parent is root and node.local == b"metadata":
            meta = node
        if node.self_closing:
            node.end = pos
            if node is meta:
                return root, meta
        else:
            stack.append(node)
    if root is None:
        raise DrawingsError("no root element")
    if stack:
        raise DrawingsError("<%s> is not closed" % _text(stack[-1].qname))
    return root, meta


def fingerprint(data):
    """sha256 of the SVG bytes without the root's first <metadata> element
    and the whitespace directly before it. Metadata-only edits keep it.
    CRLF reads as LF, so a checkout with core.autocrlf or eol=crlf (CRLF
    on disk, LF in the index) gives the same fingerprint as the index."""
    data = data.replace(b"\r\n", b"\n")
    _, meta = scan(data)
    if meta is not None:
        start = meta.start
        while start > 0 and data[start - 1:start] in (b" ", b"\t", b"\r", b"\n"):
            start -= 1
        data = data[:start] + data[meta.end:]
    return hashlib.sha256(data).hexdigest()


# --------------------------------------------------------------------------
# Reading metadata

def _local(tag):
    return tag.rpartition("}")[2]


def read_fields(data):
    """Field name -> value ('' when absent, self-closing or whitespace only)."""
    try:
        root = ET.fromstring(data)
    except ET.ParseError as e:
        raise DrawingsError("not well-formed XML: %s" % e)
    except (LookupError, ValueError) as e:
        # LookupError: an encoding Python does not know. ValueError: a
        # multi-byte encoding (shift_jis, utf-7), which the parser refuses.
        raise DrawingsError("cannot read the XML: %s" % e)
    values = dict.fromkeys(FIELDS, "")
    meta = next((c for c in root if _local(c.tag) == "metadata"), None)
    work = meta.find(".//{%s}Work" % CC) if meta is not None else None
    if work is None:
        return values
    for field in ("title", "date", "creator", "rights"):
        el = work.find("{%s}%s" % (DC, field))
        if el is not None:
            values[field] = " ".join("".join(el.itertext()).split())
    lic = work.find("{%s}license" % CC)
    if lic is not None:
        # Not stripped: the URL must match exactly, so a padded one fails.
        # Only a blank one reads as empty.
        resource = lic.get("{%s}resource" % RDF) or ""
        values["license"] = resource if resource.strip() else ""
    return values


def metadata_problems(data):
    try:
        values = read_fields(data)
    except DrawingsError as e:
        return [str(e)]
    problems = []
    empty = [LABELS[f] for f in FIELDS if not values[f]]
    if empty:
        problems.append("missing or empty: " + ", ".join(empty))
    if values["license"] and values["license"] != LICENSE_URL:
        problems.append("licence is %r, must be %s" % (values["license"], LICENSE_URL))
    return problems


# --------------------------------------------------------------------------
# Writing metadata (text insertion inside <metadata> only)

def _indent(data, node):
    line_start = data.rfind(b"\n", 0, node.start) + 1
    prefix = data[line_start:node.start]
    return prefix if prefix.strip(b" \t") == b"" else b""


def _agent_xml(value, indent):
    return (b"<cc:Agent>\n" + indent + b"  <dc:title>" + value + b"</dc:title>\n"
            + indent + b"</cc:Agent>")


def _field_xml(field, value, indent):
    inner = indent + b"  "
    if field in ("creator", "rights"):
        q = QNAMES[field]
        return (b"<" + q + b">\n" + inner + _agent_xml(value, inner) + b"\n" + indent
                + b"</" + q + b">")
    if field == "license":
        return b"<cc:license\n" + indent + b'   rdf:resource="' + value + b'" />'
    q = QNAMES[field]
    return b"<" + q + b">" + value + b"</" + q + b">"


def _work_xml(indent, values):
    inner = indent + b"  "
    children = [b"<dc:format>image/svg+xml</dc:format>",
                b"<dc:type\n" + inner
                + b'   rdf:resource="http://purl.org/dc/dcmitype/StillImage" />']
    children += [_field_xml(f, values[f], inner) for f in FIELDS if f in values]
    return (b"<cc:Work\n" + indent + b'   rdf:about="">'
            + b"".join(b"\n" + inner + c for c in children)
            + b"\n" + indent + b"</cc:Work>")


def _rdf_xml(indent, values):
    inner = indent + b"  "
    return (b"<rdf:RDF>\n" + inner + _work_xml(inner, values)
            + b"\n" + indent + b"</rdf:RDF>")


def _insert_children(data, node, children):
    """One edit adding children at the end of node's content."""
    indent = _indent(data, node)
    inner = indent + b"  "
    body = b"".join(b"\n" + inner + c for c in children)
    if node.self_closing:
        cut = data.rfind(b"/", node.start, node.open_end)
        while data[cut - 1:cut] in (b" ", b"\t", b"\r", b"\n"):
            cut -= 1
        return (cut, node.open_end,
                b">" + body + b"\n" + indent + b"</" + node.qname + b">")
    pos = node.children[-1].end if node.children else node.open_end
    return (pos, pos, body)


_PROBE = "drawings-fill-probe"


def _blank_node(data, node):
    """True when node's text reads as empty the way read_fields reads a
    field. The whole document is parsed (a copy with a marker attribute on
    node), so its declared encoding and DTD entities apply exactly as they
    do for check: &#x20;, a no-break space, or an entity that expands to
    whitespace are all empty."""
    name_end = node.start + 1 + len(node.qname)
    probe = data[:name_end] + b" " + _PROBE.encode() + b'=""' + data[name_end:]
    try:
        root = ET.fromstring(probe)
    except (ET.ParseError, LookupError, ValueError):
        return False
    for el in root.iter():
        if _PROBE in el.attrib:
            return not "".join(el.itertext()).split()
    return False


_XML_DECL_ENCODING = re.compile(
    rb"""<\?xml[^>]*?\sencoding\s*=\s*(?:"([^"]*)"|'([^']*)')""")


def document_encoding(data):
    """The encoding named in the XML declaration (UTF-8 when none). fill
    edits bytes, so only encodings that write ASCII as ASCII are accepted."""
    m = _XML_DECL_ENCODING.match(data)
    name = (m.group(1) or m.group(2)).decode("ascii", "replace") if m else "utf-8"
    try:
        ascii_compatible = "<a/>".encode(name) == b"<a/>"
    except (LookupError, UnicodeError):
        ascii_compatible = False
    if not ascii_compatible:
        raise DrawingsError("the drawing declares encoding %r, which fill cannot "
                            "edit; fill it by hand" % name)
    return name


def _set_content(data, node, content):
    """One edit making content the whole content of node. The start tag and
    its attributes are kept; a self-closing node gains an end tag. Content
    that reads as empty (whitespace, also written as character references)
    is replaced. A node with child elements, or with other markup (a
    comment, a processing instruction, CDATA) between its tags, is refused
    rather than emptied."""
    if node.children:
        raise DrawingsError("<%s> has child elements but no text; fill it by hand"
                            % _text(node.qname))
    if node.self_closing:
        cut = data.rfind(b"/", node.start, node.open_end)
        while data[cut - 1:cut] in (b" ", b"\t", b"\r", b"\n"):
            cut -= 1
        return (cut, node.open_end, b">" + content + b"</" + node.qname + b">")
    close = data.rfind(b"</", node.open_end, node.end)
    raw = data[node.open_end:close]
    if b"<" in raw:
        raise DrawingsError("<%s> holds a comment, processing instruction or CDATA "
                            "but no text; fill it by hand" % _text(node.qname))
    if not _blank_node(data, node):
        # read_fields found this field empty, so this should not happen.
        raise DrawingsError("<%s> holds %r, which fill does not read as empty; "
                            "fill it by hand" % (_text(node.qname), _text(raw)))
    return (node.open_end, close, content)


_RESOURCE = re.compile(rb"""(\srdf:resource\s*=\s*)(?:"[^"]*"|'[^']*')""")


def _fill_existing(data, node, field, value):
    """One edit writing value into node, an existing empty field element.
    Its attributes and child elements are kept: the value goes into the
    empty part (the rdf:resource attribute, the text, or the dc:title of
    the cc:Agent)."""
    if field == "license":
        m = _RESOURCE.search(data, node.start, node.open_end)
        if m:
            return (m.start(), m.end(), m.group(1) + b'"' + value + b'"')
        name_end = node.start + 1 + len(node.qname)
        return (name_end, name_end, b' rdf:resource="' + value + b'"')
    if field not in ("creator", "rights"):
        return _set_content(data, node, value)
    indent = _indent(data, node)
    inner = indent + b"  "
    if not node.children:
        return _set_content(data, node, b"\n" + inner + _agent_xml(value, inner)
                            + b"\n" + indent)
    agent = next((c for c in node.children if c.qname == b"cc:Agent"), None)
    if agent is None:
        return _insert_children(data, node, [_agent_xml(value, inner)])
    title = next((c for c in agent.children if c.qname == b"dc:title"), None)
    if title is None:
        return _insert_children(data, agent, [b"<dc:title>" + value + b"</dc:title>"])
    return _set_content(data, title, value)


def _metadata_elements(data):
    """Multiset of (tag, attributes) of every element in the root's first
    <metadata>. cc:license's rdf:resource is left out: fill writes it."""
    root = ET.fromstring(data)
    meta = next((c for c in root if _local(c.tag) == "metadata"), None)
    found = collections.Counter()
    if meta is None:
        return found
    license_tag = "{%s}license" % CC
    resource = "{%s}resource" % RDF
    for el in meta.iter():
        attrs = {k: v for k, v in el.attrib.items()
                 if not (el.tag == license_tag and k == resource)}
        found[(el.tag, tuple(sorted(attrs.items())))] += 1
    return found


def _bindings(data, node):
    """Prefix -> namespace URI in scope at node (from the xmlns:* attributes)."""
    chain = []
    while node is not None:
        chain.append(node)
        node = node.parent
    bound = {}
    for n in reversed(chain):
        for m in _XMLNS.finditer(data, n.start, n.open_end):
            value = m.group(2) if m.group(2) is not None else m.group(3)
            bound[_text(m.group(1))] = _text(value)
    return bound


def _missing_declarations(data, node):
    bound = _bindings(data, node)
    decls = b""
    for prefix, uri in NS.items():
        if prefix not in bound:
            decls += b' xmlns:%s="%s"' % (prefix.encode(), uri.encode())
        elif bound[prefix] != uri:
            raise DrawingsError(
                "prefix %s: is bound to %s, expected %s; fill cannot write "
                "the metadata safely" % (prefix, bound[prefix], uri))
    return decls


def _apply(data, edits):
    # Apply from the end; for equal starts the replacement goes first.
    for start, end, text in sorted(edits, key=lambda e: (e[0], e[1]), reverse=True):
        data = data[:start] + text + data[end:]
    return data


def fill_bytes(data, values):
    """Return data with the given (empty) fields written into <metadata>.

    values maps field -> text. The result is verified: the fingerprint
    (everything outside <metadata>) is unchanged, it parses, no element or
    attribute inside <metadata> is lost, the filled fields read back and no
    other field changed. Otherwise DrawingsError.
    """
    before = read_fields(data)
    # Values in the drawing's own encoding; a character it cannot hold is
    # written as a character reference.
    encoding = document_encoding(data)
    encoded = {f: escape(v, {'"': "&quot;"}).encode(encoding, "xmlcharrefreplace")
               for f, v in values.items()}
    root, meta = scan(data)
    if root.self_closing:
        raise DrawingsError("the <svg> element is empty")
    edits = []
    if meta is None:
        decls = _missing_declarations(data, root)
        ws = _WS.match(data, root.open_end).group()
        indent = ws.rpartition(b"\n")[2] if b"\n" in ws else b"  "
        inner = indent + b"  "
        block = (b"<metadata" + decls + b">\n" + inner + _rdf_xml(inner, encoded)
                 + b"\n" + indent + b"</metadata>")
        edits.append((root.open_end, root.open_end, b"\n" + indent + block))
    else:
        decls = _missing_declarations(data, meta)
        if decls:
            name_end = meta.start + 1 + len(meta.qname)
            edits.append((name_end, name_end, decls))
        work = meta.find(b"cc:Work")
        if work is None:
            rdf = meta.find(b"rdf:RDF")
            target = rdf if rdf is not None else meta
            child_indent = _indent(data, target) + b"  "
            child = (_work_xml(child_indent, encoded) if rdf is not None
                     else _rdf_xml(child_indent, encoded))
            edits.append(_insert_children(data, target, [child]))
        else:
            append = []
            for field in FIELDS:
                if field not in encoded:
                    continue
                existing = next((c for c in work.children
                                 if c.qname == QNAMES[field]), None)
                if existing is not None:
                    edits.append(_fill_existing(data, existing, field, encoded[field]))
                else:
                    append.append(field)
            if append:
                inner = _indent(data, work) + b"  "
                edits.append(_insert_children(
                    data, work, [_field_xml(f, encoded[f], inner) for f in append]))
    new = _apply(data, edits)

    try:
        ET.fromstring(new)
    except (ET.ParseError, LookupError, ValueError) as e:
        raise DrawingsError("internal check failed: the result would not be "
                            "well-formed XML (%s); nothing written" % e)
    if fingerprint(new) != fingerprint(data):
        raise DrawingsError("internal check failed: bytes outside <metadata> "
                            "would change; nothing written")
    lost = _metadata_elements(data) - _metadata_elements(new)
    if lost:
        raise DrawingsError("internal check failed: fill would drop %s from "
                            "<metadata>; nothing written"
                            % ", ".join(sorted(_local(tag) for tag, _ in lost)))
    after = read_fields(new)
    for field in FIELDS:
        expected = " ".join(values[field].split()) if field in values else before[field]
        if after[field] != expected:
            raise DrawingsError("internal check failed: %s reads back as %r, "
                                "expected %r; nothing written"
                                % (LABELS[field], after[field], expected))
    return new


# --------------------------------------------------------------------------
# Author and titles files

AUTHOR_HELP = """\
fill needs the author file to write the creator and rights fields:
  {path}
Create it at the root of the main clone (it is gitignored; never commit it):

    creator = "Your Name"
    rights  = "Copyright Your Name"

Both fields are required. Leave the year out of rights: each drawing's year
goes into its own date field."""


def load_author(cwd="."):
    path = author_path(cwd)
    if not path.is_file():
        raise DrawingsError("author file not found\n" + AUTHOR_HELP.format(path=path))
    try:
        doc = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        raise DrawingsError("cannot read %s: %s\n%s" % (path, e, AUTHOR_HELP.format(path=path)))
    for key in ("creator", "rights"):
        if not isinstance(doc.get(key), str) or not doc[key].strip():
            raise DrawingsError("%s: '%s' is missing or empty\n%s"
                                % (path, key, AUTHOR_HELP.format(path=path)))
        if _NOT_XML.search(doc[key]):
            raise DrawingsError("%s: '%s' holds a control character that SVG "
                                "metadata cannot store" % (path, key))
    return {"creator": doc["creator"].strip(), "rights": doc["rights"].strip()}


def load_titles(path, root):
    """Read the titles file. Every key must name an SVG present in the
    working tree (path from the repository root); every title must be
    non-empty text. Entries for drawings not being filled are ignored."""
    try:
        doc = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        raise DrawingsError("cannot read titles file %s: %s" % (path, e))
    titles = doc.get("titles")
    if not isinstance(titles, dict):
        raise DrawingsError('titles file %s needs a [titles] table: "name.svg" = "Title"' % path)
    errors = []
    for key, value in titles.items():
        if not key.lower().endswith(".svg") or not (root / key).is_file():
            errors.append("  %s: no such SVG in %s" % (key, root))
        elif not isinstance(value, str) or not value.strip():
            errors.append("  %s: the title is empty" % key)
        elif _NOT_XML.search(value):
            errors.append("  %s: the title holds a control character that SVG "
                          "metadata cannot store" % key)
    if errors:
        raise DrawingsError("titles file %s has errors; nothing written:\n%s"
                            % (path, "\n".join(errors)))
    return {k: v.strip() for k, v in titles.items()}


# --------------------------------------------------------------------------
# fill

def fill(files=(), titles_path=None, cwd="."):
    root = repo_root(cwd)
    titles = load_titles(Path(cwd, titles_path), root) if titles_path else None
    if files:
        paths = [Path(cwd, f).resolve() for f in files]
    else:
        paths = sorted(root.glob("*.svg"))
    plans = []
    missing_titles = []
    need_author = False
    for path in paths:
        rel = relative_to_root(root, path)
        if not rel.lower().endswith(".svg"):
            raise DrawingsError("%s is not an SVG" % rel)
        if not path.is_file():
            raise DrawingsError("%s: no such file; nothing written" % rel)
        try:
            data = path.read_bytes()
        except OSError as e:
            raise DrawingsError("cannot read %s: %s; nothing written" % (rel, e.strerror or e))
        try:
            current = read_fields(data)
        except DrawingsError as e:
            raise DrawingsError("%s: %s; nothing written" % (rel, e))
        needed = [f for f in FIELDS if not current[f]]
        if "title" in needed and (titles is None or rel not in titles):
            missing_titles.append(rel)
        elif "title" not in needed and titles and rel in titles:
            note = "" if titles[rel] == current["title"] else (
                " (it differs from the existing title %r)" % current["title"])
            print("%s: has a title; the titles-file entry is ignored%s" % (rel, note))
        if "creator" in needed or "rights" in needed:
            need_author = True
        plans.append((path, rel, data, needed))
    if missing_titles:
        raise DrawingsError(
            "no title for these drawings; nothing written:\n  %s\n"
            "Give their titles in a titles file passed with --titles:\n\n"
            "    [titles]\n    \"%s\" = \"Title of the drawing\""
            % ("\n  ".join(missing_titles), missing_titles[0]))
    author = load_author(cwd) if need_author else {}

    writes = []
    for path, rel, data, needed in plans:
        if not needed:
            print("%s: complete, unchanged" % rel)
            continue
        values = fill_values(root, rel, needed, titles.get(rel) if titles else None, author)
        try:
            writes.append((path, rel, fill_bytes(data, values), needed))
        except DrawingsError as e:
            raise DrawingsError("%s: %s" % (rel, e))
    for path, rel, new, needed in writes:
        write_file(path, rel, new)
        print("%s: filled %s" % (rel, ", ".join(LABELS[f] for f in needed)))
    return 0


def fill_values(root, rel, needed, title, author):
    """Field -> value for the empty fields of one drawing."""
    values = {}
    for field in needed:
        if field == "title":
            values[field] = title
        elif field in ("creator", "rights"):
            values[field] = author[field]
        elif field == "date":
            values[field] = first_commit_year(root, rel)
        else:
            values[field] = LICENSE_URL
    return values


def write_file(path, rel, new):
    """Replace path with new through a temporary file beside it: a failed
    write leaves the old file, never a truncated one."""
    tmp = path.with_name("." + path.name + ".fill-tmp")
    try:
        tmp.write_bytes(new)
        shutil.copymode(path, tmp)
        os.replace(tmp, path)
    except OSError as e:
        tmp.unlink(missing_ok=True)
        raise DrawingsError("cannot write %s: %s" % (rel, e.strerror or e))


# --------------------------------------------------------------------------
# PNG fingerprint chunk

def png_chunks(data):
    """Yield (type, start, end) for each chunk; end is after the CRC."""
    if not data.startswith(PNG_SIGNATURE):
        raise DrawingsError("not a PNG file")
    pos = len(PNG_SIGNATURE)
    while pos < len(data):
        if pos + 8 > len(data):
            raise DrawingsError("truncated PNG")
        length, ctype = struct.unpack(">I4s", data[pos:pos + 8])
        end = pos + 12 + length
        if end > len(data):
            raise DrawingsError("truncated PNG")
        yield ctype, pos, end
        pos = end
        if ctype == b"IEND":
            return
    raise DrawingsError("truncated PNG (no IEND chunk)")


def _chunk(ctype, body):
    return (struct.pack(">I", len(body)) + ctype + body
            + struct.pack(">I", zlib.crc32(ctype + body) & 0xFFFFFFFF))


def png_get_text(data, key):
    """The first tEXt value for key, or None. Reads every chunk, so a
    truncated PNG raises DrawingsError even when the key comes early."""
    want = key.encode("latin-1")
    found = None
    for ctype, start, end in png_chunks(data):
        if ctype == b"tEXt" and found is None:
            k, _, v = data[start + 8:end - 4].partition(b"\0")
            if k == want:
                found = v.decode("latin-1")
    return found


def png_set_text(data, key, value):
    """Return data with one tEXt chunk key=value placed before the first IDAT
    (replacing any existing chunk with that key)."""
    want = key.encode("latin-1")
    out = [PNG_SIGNATURE]
    inserted = False
    for ctype, start, end in png_chunks(data):
        if ctype == b"tEXt" and data[start + 8:end - 4].partition(b"\0")[0] == want:
            continue
        if ctype == b"IDAT" and not inserted:
            out.append(_chunk(b"tEXt", want + b"\0" + value.encode("latin-1")))
            inserted = True
        out.append(data[start:end])
    if not inserted:
        raise DrawingsError("PNG has no image data")
    return b"".join(out)


# --------------------------------------------------------------------------
# export

INKSCAPE_HELP = """\
{problem}
Exporting PNGs needs Inkscape 1.x on PATH (its command line runs headless,
no window). Install Inkscape 1.x, or run
  python3 scripts/drawings.py export NAME.svg
on a machine that has it, and stage the PNGs it writes."""


def find_inkscape():
    exe = shutil.which("inkscape")
    if exe is None:
        raise DrawingsError(INKSCAPE_HELP.format(problem="Inkscape was not found on PATH."))
    try:
        result = subprocess.run([exe, "--version"], capture_output=True, text=True,
                                errors="replace", stdin=subprocess.DEVNULL, timeout=300)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise DrawingsError(INKSCAPE_HELP.format(problem="Cannot run %s: %s" % (exe, e)))
    m = re.search(r"Inkscape (\d+)\.(\d+)", result.stdout + result.stderr)
    if not m or m.group(1) != "1":
        found = m.group(0) if m else "an unknown version"
        raise DrawingsError(INKSCAPE_HELP.format(
            problem="%s is %s, not Inkscape 1.x." % (exe, found)))
    return exe


def export_png(svg, exe, staged=None):
    """Export svg to <name>.png beside it, with the fingerprint chunk. The
    fingerprint is taken from staged (the index's copy) when given, else
    from the file; a file that differs from staged is refused."""
    svg = Path(svg)
    data = svg.read_bytes()
    if staged is not None and fingerprint(data) != fingerprint(staged):
        # Rendering the file on disk under the staged copy's fingerprint
        # would commit a PNG of a drawing that is not committed. The
        # fingerprint, not the bytes: it leaves out metadata and line ends,
        # which git's eol conversion may change between disk and index.
        raise DrawingsError("%s differs from its staged copy; stage it and commit again"
                            % svg.name)
    png = svg.with_suffix(".png")
    with tempfile.TemporaryDirectory() as tmpdir:
        out = Path(tmpdir) / "export.png"
        try:
            result = subprocess.run(
                [exe, "--export-type=png", "--export-filename=%s" % out,
                 "--export-dpi=%d" % EXPORT_DPI, "--export-area-page",
                 # Absolute, so a name starting with "-" is not read as an option.
                 str(svg.absolute())],
                capture_output=True, stdin=subprocess.DEVNULL, timeout=EXPORT_TIMEOUT)
        except subprocess.TimeoutExpired:
            raise DrawingsError("Inkscape did not finish exporting %s within %d s"
                                % (svg, EXPORT_TIMEOUT))
        except OSError as e:
            raise DrawingsError("cannot run %s to export %s: %s" % (exe, svg, e))
        if result.returncode != 0 or not out.is_file():
            raise DrawingsError("Inkscape could not export %s:\n%s" % (
                svg, result.stderr.decode(errors="replace").strip()))
        exported = out.read_bytes()
    if svg.read_bytes() != data:
        raise DrawingsError("%s changed during the export; export it again" % svg)
    source = staged if staged is not None else data
    out = png_set_text(exported, PNG_FINGERPRINT_KEY, fingerprint(source))
    # A temporary file beside the PNG, renamed into place: a failed write
    # leaves the old PNG, never a truncated one.
    tmp = png.with_name("." + png.name + ".export-tmp")
    try:
        tmp.write_bytes(out)
        if png.is_file():
            shutil.copymode(png, tmp)
        os.replace(tmp, png)
    except OSError as e:
        tmp.unlink(missing_ok=True)
        raise DrawingsError("cannot write %s: %s" % (png, e.strerror or e))
    return png


def export(files, cwd="."):
    exe = find_inkscape()
    for f in files:
        path = Path(cwd, f)
        if path.suffix.lower() != ".svg" or not path.is_file():
            raise DrawingsError("%s is not an SVG file" % f)
        png = export_png(path, exe)
        print("exported %s" % png)
    return 0


# --------------------------------------------------------------------------
# check

def shell_args(paths):
    """Paths as words to paste into a shell command line: quoted, and never
    read as an option."""
    return " ".join(shlex.quote("./" + p if p.startswith("-") else p) for p in paths)


def png_state(root, svg_rel, svg_data):
    """(state, reason): state is 'fresh', 'kept' or 'stale'. The PNG is
    read from the index. 'kept' is an unfingerprinted PNG identical to
    HEAD's, beside a drawing whose fingerprint matches HEAD's."""
    png_rel = svg_rel[:-4] + ".png"
    png = index_blob(root, png_rel)
    if png is None:
        return "stale", "%s is missing" % png_rel
    try:
        stored = png_get_text(png, PNG_FINGERPRINT_KEY)
    except DrawingsError as e:
        return "stale", "%s: %s" % (png_rel, e)
    current = fingerprint(svg_data)
    if stored is not None:
        if stored == current:
            return "fresh", ""
        return "stale", "%s was exported from a different version of the drawing" % png_rel
    # An unfingerprinted PNG is kept only as it was committed, beside a
    # drawing whose shapes are unchanged since that commit.
    if head_blob(root, png_rel) != png:
        return "stale", "%s has no fingerprint and is new or changed" % png_rel
    head_svg = head_blob(root, svg_rel)
    if head_svg is not None:
        try:
            if fingerprint(head_svg) == current:
                return "kept", ""
        except DrawingsError:
            pass
    return "stale", "%s has no fingerprint and the drawing is new or changed" % png_rel


_SHA256_HEX = re.compile(r"[0-9a-f]{64}")


def other_drawings_fingerprints(root, rel):
    """Fingerprint -> path of every tracked SVG other than rel, from the
    index and from the working tree. A drawing that cannot be scanned (bad
    markup) is left out: it cannot be the drawing an export came from."""
    out = git(["ls-files", "-z"], root).stdout
    found = {}
    # fsdecode: a tracked name need not be UTF-8; it round-trips to git.
    for other in (os.fsdecode(p) for p in out.split(b"\0") if p):
        if other == rel or not other.lower().endswith(".svg"):
            continue
        on_disk = root / other
        versions = [index_blob(root, other)]
        if on_disk.is_file() and not on_disk.is_symlink():
            versions.append(on_disk.read_bytes())
        for data in versions:
            if data is None:
                continue
            try:
                found.setdefault(fingerprint(data), other)
            except DrawingsError:
                pass
    return found


def unstaged_pngs(root, svg_rels):
    """The working-tree PNGs of these drawings that differ from the index
    (or are untracked), which an export would overwrite.

    Returns (ready, replaced, unstaged). ready: PNGs that already carry the
    staged drawing's fingerprint. replaced: earlier exports, which the
    export may overwrite. unstaged: (PNG, reason) pairs the export must not
    overwrite.

    The fingerprint is a hash of the drawing's content, not its name, so it
    cannot prove which drawing a PNG was exported from. A PNG counts as an
    earlier export when it is a regular file that carries a well-formed
    fingerprint (only export and the hook write one) that is not the
    current fingerprint of another tracked drawing.
    """
    ready, replaced, unstaged = [], [], []
    for rel in svg_rels:
        png_rel = rel[:-4] + ".png"
        on_disk = root / png_rel
        if not on_disk.exists() and not on_disk.is_symlink():
            continue
        if on_disk.is_symlink() or not on_disk.is_file():
            unstaged.append((png_rel, "not a regular file"))
            continue
        if matches_index(root, png_rel):
            continue
        data = on_disk.read_bytes()
        try:
            stored = png_get_text(data, PNG_FINGERPRINT_KEY)
        except DrawingsError as e:
            unstaged.append((png_rel, str(e)))
            continue
        if stored is None:
            unstaged.append((png_rel, "no fingerprint"))
        elif stored == fingerprint(index_blob(root, rel)):
            ready.append(png_rel)
        elif not _SHA256_HEX.fullmatch(stored):
            unstaged.append((png_rel, "the fingerprint is not one export writes"))
        else:
            other = other_drawings_fingerprints(root, rel).get(stored)
            if other is not None:
                unstaged.append((png_rel, "carries the fingerprint of %s" % other))
            else:
                replaced.append(png_rel)
    return ready, replaced, unstaged


TTY_ENV = "DRAWINGS_TTY"  # the terminal the hook asks on; tests point it elsewhere


def ask_title(rel):
    """Ask on the terminal for rel's title. Returns (title, None), or
    (None, reason) when there is no terminal, the answer is empty or not
    storable, or input ends. Git runs hooks with stdin from /dev/null, so
    the terminal is opened directly; a GUI git client has none."""
    path = os.environ.get(TTY_ENV, "/dev/tty")
    try:
        fd = os.open(path, os.O_RDWR | getattr(os, "O_NOCTTY", 0))
    except OSError:
        return None, "there is no terminal to ask for a title on"
    try:
        os.write(fd, ("Title for %s (empty to stop the commit): " % rel)
                 .encode("utf-8", "backslashreplace"))
        line = b""
        while not line.endswith(b"\n"):
            chunk = os.read(fd, 1024)
            if not chunk:
                break
            line += chunk
    except KeyboardInterrupt:
        return None, "interrupted"
    except OSError as e:
        return None, "cannot read the terminal: %s" % (e.strerror or e)
    finally:
        os.close(fd)
    title = line.decode("utf-8", "replace").strip()
    if not title:
        return None, "no title was given for %s" % rel
    if _NOT_XML.search(title):
        return None, ("the title for %s holds a control character that SVG "
                      "metadata cannot store" % rel)
    return title, None


def staging_index_ok(root):
    """False when git commit runs on a temporary index, as `git commit
    <paths>` does (next-index-*.lock). What a hook stages there goes into
    the commit, but the real index keeps the old copy, so the next commit
    would undo it. A plain commit uses index; `git commit -a`, index.lock."""
    env = os.environ.get("GIT_INDEX_FILE")
    if not env:
        return True
    git_dir = Path(_git_path(git(["rev-parse", "--absolute-git-dir"], root).stdout))
    # Relative to the hook's working directory, the top of the work tree.
    return Path(env).resolve() in {(git_dir / "index").resolve(),
                                   (git_dir / "index.lock").resolve()}


def stage(root, paths):
    git(["--literal-pathspecs", "add", "--", *paths], root)


TEMP_INDEX_NOTE = (
    "This commit names its files (git commit <paths>), so git gives the hook\n"
    "a temporary index: anything the hook staged there would be committed\n"
    "but left out of the real index. The hook only reports and exports here.\n"
    "Stage the files and run git commit without paths to let it fill and stage.")


def metadata_help(root, rels):
    return ("Fix the metadata with\n"
            "  python3 scripts/drawings.py fill --titles TITLES.toml %s\n"
            "(creator and rights come from %s; see README.md), or set the\n"
            "fields in Inkscape (File > Document Properties > Metadata).\n"
            "fill never overwrites a field, so a wrong licence must be\n"
            "corrected by hand. Nothing was exported."
            % (shell_args(rels), author_path(root)))


def partial_help(rels, what):
    return ("These drawings differ between the working tree and the index:\n  %s\n"
            "The %s reads the file on disk, so stage the rest of the "
            "change (git add) or stash it, then commit again. Nothing was "
            "%s." % ("\n  ".join(rels), what,
                     "exported" if what == "export" else "filled or exported"))


def fillable(data):
    """The empty fields the hook may fill, or [] when it may not: the
    drawing cannot be read, or its licence is set to something else."""
    try:
        values = read_fields(data)
    except DrawingsError:
        return []
    if values["license"] and values["license"] != LICENSE_URL:
        return []
    return [f for f in FIELDS if not values[f]]


def restore_files(originals):
    """Put back the bytes the hook read before filling: (path, rel, data)
    triples. Returns the files that could not be restored."""
    failed = []
    for path, rel, data in originals:
        try:
            write_file(path, rel, data)
        except DrawingsError as e:
            failed.append(str(e))
    return failed


def unfill(root, originals):
    """Undo fill_staged. originals are (path, rel, before, written): a
    drawing that still holds what the hook wrote gets its earlier bytes
    back on disk and in the index (they matched the index before the fill,
    so staging them restores it). A drawing saved since the fill is the
    user's newer version: it is left alone, its filled copy staged.
    Returns (failed, left): messages for files that could not be put back,
    and the drawings left alone."""
    back, left = [], []
    for path, rel, before, written in originals:
        try:
            current = path.read_bytes()
        except OSError:
            current = None
        if current == written:
            back.append((path, rel, before))
        else:
            left.append(rel)
    failed = restore_files(back)
    if not failed and back:
        try:
            stage(root, [rel for _, rel, _ in back])
        except DrawingsError as e:
            failed.append(str(e))
    return failed, left


def unfill_message(root, originals, error, extra=""):
    """error, followed by what unfill did."""
    failed, left = unfill(root, originals)
    lines = [str(error)]
    if extra:
        lines.append(extra)
    if left:
        lines.append("These drawings were saved again after the hook filled them, so "
                     "they were left as they are\n(the filled copy is still staged):\n  %s"
                     % "\n  ".join(left))
    if failed:
        lines.append("The filled drawings could not all be put back: %s"
                     % "; ".join(failed))
    elif not left:
        lines.append("The filled drawings were put back as they were.")
    else:
        lines.append("The other filled drawings were put back as they were.")
    return "\n".join(lines)


def needs_author(plans):
    return any(f in ("creator", "rights") for _, needed in plans for f in needed)


def fill_staged(root, plans, author):
    """Fill the empty fields of the staged drawings in plans, a list of
    (rel, needed), and stage them. The caller has checked that each drawing
    matches the index and loaded author when needs_author(plans). Returns
    (reason, originals): reason is None when done, else why nothing was
    written; originals are (path, rel, bytes read before asking, bytes
    written), for unfill. All questions come before any write, and the writes are all or
    nothing."""
    originals = [(root / rel, rel, (root / rel).read_bytes()) for rel, _ in plans]
    titles = {}
    for rel, needed in plans:
        if "title" in needed:
            title, reason = ask_title(rel)
            if title is None:
                return ("Cannot fill the title: %s. Nothing was written.\n%s"
                        % (reason, metadata_help(root, [r for r, _ in plans]))), []
            titles[rel] = title
    # A drawing saved while the question was open would have its unstaged
    # change filled and staged, or be overwritten: look again.
    changed = [rel for path, rel, data in originals
               if not path.is_file() or path.is_symlink() or path.read_bytes() != data
               or not matches_index(root, rel)]
    if changed:
        return ("".join("%s changed while waiting for the title; stage it and "
                        "commit again.\n" % rel for rel in changed)
                + "Nothing was written."), []
    writes = []
    for (path, rel, data), (_, needed) in zip(originals, plans):
        values = fill_values(root, rel, needed, titles.get(rel), author)
        try:
            writes.append((path, rel, fill_bytes(data, values), needed))
        except DrawingsError as e:
            return "%s: %s. Nothing was written." % (rel, e), []
    done = []
    try:
        for path, rel, new, needed in writes:
            write_file(path, rel, new)
            done.append((path, rel))
        stage(root, [rel for _, rel, _, _ in writes])
    except DrawingsError as e:
        back = dict(((path, rel), data) for path, rel, data in originals)
        failed = restore_files([(path, rel, back[(path, rel)]) for path, rel in done])
        if failed:
            return "%s\nCould not put back: %s" % (e, "; ".join(failed)), []
        return "%s\nThe drawings were put back as they were." % e, []
    for path, rel, new, needed in writes:
        print("%s: filled %s" % (rel, ", ".join(LABELS[f] for f in needed)),
              file=sys.stderr)
    return None, [(path, rel, data, new)
                  for (path, rel, data), (_, _, new, _) in zip(originals, writes)]


def earlier_staged_export(root, rel, png):
    """True when png, the staged PNG of drawing rel, is an export the hook
    staged for an uncommitted version of the drawing, left in the index by
    a commit that was then abandoned (an empty message, say). It carries a
    well-formed fingerprint that is neither HEAD's version of the drawing
    (an image tool editing the committed PNG keeps that one) nor another
    drawing's."""
    try:
        stored = png_get_text(png, PNG_FINGERPRINT_KEY)
    except DrawingsError:
        return False
    if stored is None or not _SHA256_HEX.fullmatch(stored):
        return False
    head_svg = head_blob(root, rel)
    if head_svg is not None:
        try:
            if fingerprint(head_svg) == stored:
                return False
        except DrawingsError:
            return False
    return other_drawings_fingerprints(root, rel).get(stored) is None


def staged_png_edits(root, svg_rels):
    """The PNGs of these drawings whose staged copy differs from HEAD's: a
    change the user staged, or under `git commit -a` a working-tree change
    that only exists in git's temporary index. An export or a stage would
    replace it, and git drops that index when the commit stops. An earlier
    export the hook staged itself is not one (earlier_staged_export)."""
    edits = []
    for rel in svg_rels:
        png_rel = rel[:-4] + ".png"
        staged_png = index_blob(root, png_rel)
        if (staged_png is not None and staged_png != head_blob(root, png_rel)
                and not earlier_staged_export(root, rel, staged_png)):
            edits.append(png_rel)
    return edits


def ignored_pngs(root, svg_rels):
    """(PNG, rule) for the PNGs of these drawings that git add would refuse
    because an ignore rule matches them (a tracked PNG is not affected)."""
    pngs = [rel[:-4] + ".png" for rel in svg_rels]
    if not pngs:
        return []
    out = subprocess.run(["git", "check-ignore", "-v", "-z",
                          "--stdin"], cwd=root, capture_output=True,
                         input=b"".join(os.fsencode(p) + b"\0" for p in pngs))
    if out.returncode not in (0, 1):
        raise DrawingsError("git check-ignore failed: %s"
                            % out.stderr.decode(errors="replace").strip())
    # -z -v: source, line, pattern, path, each NUL-terminated.
    fields = [os.fsdecode(f) for f in out.stdout.split(b"\0")]
    found = []
    for i in range(0, len(fields) - 3, 4):
        source, line, pattern, path = fields[i:i + 4]
        found.append((path, "%s:%s: %s" % (source, line, pattern)))
    return found


STAGED_EDIT_HELP = (
    "These PNGs have staged changes, and the drawing beside each needs a new\n"
    "export, which would replace them:\n  %s\n"
    "To let the hook export them, discard the change:\n"
    "  git --literal-pathspecs restore --staged --worktree -- %s\n"
    "or commit the PNG change on its own first. Nothing was written or exported.")


def check(files=(), export_stale=False, cwd=".", fix=False):
    """The pre-commit check. export_stale re-exports stale PNGs and stops.
    fix (the hook) fills empty metadata (asking for titles on the
    terminal), re-exports stale PNGs, stages both and lets the commit go
    on; on a temporary index it falls back to export_stale."""
    root = repo_root(cwd)
    staged = staged_paths(root)
    temp_index = fix and not staging_index_ok(root)
    if temp_index:
        fix, export_stale = False, True
    if fix:
        export_stale = True
    problems = []
    if AUTHOR_FILE in staged:
        problems.append("%s is staged; it is private to this clone and must "
                        "never be committed. Unstage it: git restore --staged %s"
                        % (AUTHOR_FILE, AUTHOR_FILE))
    if files:
        svgs = [relative_to_root(root, Path(cwd, f)) for f in files]
        not_svg = [rel for rel in svgs if not rel.lower().endswith(".svg")]
        if not_svg:
            raise DrawingsError("not an SVG: %s" % ", ".join(not_svg))
    else:
        svgs = [p for p in staged if p.lower().endswith(".svg")]

    checked = []
    metadata_failed = []
    to_fill = []
    for rel in svgs:
        data = index_blob(root, rel)
        if data is None:
            problems.append("%s: not in the index" % rel)
            continue
        issues = metadata_problems(data)
        if issues:
            needed = fillable(data) if fix else []
            if needed:
                to_fill.append((rel, needed))
            else:
                metadata_failed.append(rel)
                problems.extend("%s: %s" % (rel, i) for i in issues)
            continue
        checked.append(rel)

    if problems:
        print("Drawings check failed:", file=sys.stderr)
        for p in problems:
            print("  " + p, file=sys.stderr)
        if metadata_failed:
            print(metadata_help(root, metadata_failed), file=sys.stderr)
        if temp_index and metadata_failed:
            print(TEMP_INDEX_NOTE, file=sys.stderr)
        return 1
    # Everything that can stop the commit is checked before anything is
    # asked or written. The fingerprint leaves out <metadata>, so a drawing
    # about to be filled is stale or fresh already, before the fill.
    stale = []
    for rel in checked + [rel for rel, _ in to_fill]:
        state, reason = png_state(root, rel, index_blob(root, rel))
        if state == "stale":
            stale.append((rel, reason))
    if not stale and not to_fill:
        return 0

    if stale and not export_stale:
        print("PNGs out of date:", file=sys.stderr)
        for rel, reason in stale:
            print("  " + reason, file=sys.stderr)
        print("Export them with\n  python3 scripts/drawings.py export %s"
              % shell_args(rel for rel, _ in stale), file=sys.stderr)
        return 1

    def fill_failed(reason):
        print("Drawings check failed:", file=sys.stderr)
        for rel, needed in to_fill:
            print("  %s: missing or empty: %s"
                  % (rel, ", ".join(LABELS[f] for f in needed)), file=sys.stderr)
        print(reason, file=sys.stderr)
        return 1

    filling = [rel for rel, _ in to_fill]
    partial = [rel for rel in filling
               if not (root / rel).is_file() or (root / rel).is_symlink()
               or not matches_index(root, rel)]
    partial += [rel for rel, _ in stale if rel not in filling
                and (not (root / rel).is_file() or not matches_index(root, rel))]
    if partial:
        if to_fill:
            return fill_failed(partial_help(partial, "fill"))
        print(partial_help(partial, "export"), file=sys.stderr)
        return 1
    ignored = ignored_pngs(root, [rel for rel, _ in stale]) if fix else []
    if ignored:
        print("These PNGs match an ignore rule, so the hook could not stage them:\n  %s\n"
              "Remove the rule, or add the PNG once with git add -f, then commit again.\n"
              "Nothing was written or exported."
              % "\n  ".join("%s (%s)" % i for i in ignored), file=sys.stderr)
        return 1
    staged_edits = staged_png_edits(root, [rel for rel, _ in stale])
    if staged_edits:
        print(STAGED_EDIT_HELP % ("\n  ".join(staged_edits), shell_args(staged_edits)),
              file=sys.stderr)
        if temp_index:
            print(TEMP_INDEX_NOTE, file=sys.stderr)
        return 1
    ready, replaced, unstaged = unstaged_pngs(root, [rel for rel, _ in stale])
    if unstaged or (ready and not fix):
        if ready and not fix:
            print("These PNGs are already exported from the staged drawings but are "
                  "not staged:\n  %s\nLook at them, stage them and commit again:\n"
                  "  git --literal-pathspecs add -- %s"
                  % ("\n  ".join(ready), shell_args(ready)), file=sys.stderr)
        if unstaged:
            print("These PNGs have changes that are not staged, and an export would "
                  "overwrite them:\n  %s\nStage the ones to keep (git add), or "
                  "discard the changes (git restore, or move an untracked PNG "
                  "away), then commit again."
                  % "\n  ".join("%s (%s)" % u for u in unstaged), file=sys.stderr)
        print("Nothing was written or exported." if to_fill else "Nothing was exported.",
              file=sys.stderr)
        if temp_index:
            print(TEMP_INDEX_NOTE, file=sys.stderr)
        return 1
    author = {}
    if needs_author(to_fill):
        try:
            author = load_author(root)
        except DrawingsError as e:
            return fill_failed("%s\nNothing was written or exported." % e)
    to_export = [(rel, reason) for rel, reason in stale
                 if rel[:-4] + ".png" not in ready]
    exe = None
    if to_export:
        try:
            exe = find_inkscape()
        except DrawingsError as e:
            print("PNGs out of date:\n  %s\n%s"
                  % ("\n  ".join(r for _, r in to_export), e), file=sys.stderr)
            if to_fill:
                print("Nothing was written or exported.", file=sys.stderr)
            return 1

    originals = []
    if to_fill:
        reason, originals = fill_staged(root, to_fill, author)
        if reason is not None:
            return fill_failed(reason)
    pngs = []
    try:
        for rel, _ in to_export:
            export_png(root / rel, exe, staged=index_blob(root, rel))
            pngs.append(rel[:-4] + ".png")
    except DrawingsError as e:
        if originals:
            raise DrawingsError(unfill_message(root, originals, e))
        raise
    if replaced:
        print("These PNGs held an earlier export that was not staged; it was "
              "replaced:\n  %s" % "\n  ".join(replaced), file=sys.stderr)
    if fix:
        to_stage = ready + pngs
        if to_stage:
            try:
                stage(root, to_stage)
            except DrawingsError as e:
                left = ("The exported PNGs are on disk, not staged:\n  %s"
                        % "\n  ".join(pngs)) if pngs else ""
                if originals:
                    raise DrawingsError(unfill_message(root, originals, e, left))
                raise DrawingsError("%s\n%s" % (e, left) if left else str(e))
            print("Exported and staged %d PNG(s) for the staged drawings:\n  %s\n"
                  "Look at them after the commit; to change one, fix the drawing "
                  "and commit again (or git commit --amend)."
                  % (len(to_stage), "\n  ".join(to_stage)), file=sys.stderr)
        return 0
    print("Exported %d PNG(s) for the staged drawings. Look at them, stage them\n"
          "and commit again:\n  git --literal-pathspecs add -- %s"
          % (len(pngs), shell_args(pngs)),
          file=sys.stderr)
    if temp_index:
        print(TEMP_INDEX_NOTE, file=sys.stderr)
    return 1


# --------------------------------------------------------------------------

def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="drawings.py",
        description="Fill SVG metadata, export PNGs and check them before a commit.")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("fill", help="write empty metadata fields into SVGs")
    p.add_argument("--titles", help="TOML file with a [titles] table: \"name.svg\" = \"Title\"")
    p.add_argument("files", nargs="*", help="SVGs (default: every *.svg at the repository root)")
    p = sub.add_parser("export", help="export SVGs to PNGs at 300 DPI with Inkscape")
    p.add_argument("files", nargs="+", help="SVGs to export")
    p = sub.add_parser("check", help="check staged SVGs' metadata and PNGs")
    p.add_argument("--export", action="store_true",
                   help="re-export stale PNGs (then stop, so they can be staged)")
    p.add_argument("--fix", action="store_true",
                   help="the hook's mode: fill empty metadata (asking for titles on "
                        "the terminal), re-export stale PNGs, stage them and pass")
    p.add_argument("files", nargs="*", help="SVGs to check (default: the staged ones)")
    args = parser.parse_args(argv)
    # A file name that is not UTF-8 holds surrogates after fsdecode; print
    # it escaped rather than fail (stderr already does this).
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    try:
        if args.command == "fill":
            return fill(args.files, args.titles)
        if args.command == "export":
            return export(args.files)
        return check(args.files, args.export, fix=args.fix)
    except DrawingsError as e:
        print("drawings.py: %s" % e, file=sys.stderr)
        return 1
    except OSError as e:
        # A file-system failure not caught above: report it without a traceback.
        print("drawings.py: %s" % e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
