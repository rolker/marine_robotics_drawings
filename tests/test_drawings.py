"""Tests for scripts/drawings.py, the pre-commit hook and install_hooks.sh.

Run from the repository root:  python3 -m unittest discover -s tests -v

Every test works in temporary git repositories with their own identity and
no global or system git configuration. Real Inkscape is used only by the
export tests, and only when Inkscape 1.x is installed; the hook tests use a
fake inkscape on PATH.
"""

import contextlib
import datetime
import importlib.util
import io
import os
import pty
import re
import select
import shlex
import shutil
import struct
import subprocess
import sys
import textwrap
import tempfile
import unittest
import unittest.mock
import zlib
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "scripts"

spec = importlib.util.spec_from_file_location("drawings", SCRIPTS / "drawings.py")
drawings = importlib.util.module_from_spec(spec)
spec.loader.exec_module(drawings)

LICENSE = drawings.LICENSE_URL
THIS_YEAR = str(datetime.date.today().year)

GIT_ENV = {
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.invalid",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.invalid",
}
_saved_env = {}


def setUpModule():
    for key in list(GIT_ENV) + ["GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"]:
        _saved_env[key] = os.environ.get(key)
    os.environ.update(GIT_ENV)
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        os.environ.pop(key, None)


def tearDownModule():
    for key, value in _saved_env.items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value


# --------------------------------------------------------------------------
# Fixtures

SVG_OPEN = """<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<!-- Created with Inkscape (http://www.inkscape.org/) -->

<svg
{ns}   xmlns:svg="http://www.w3.org/2000/svg"
   xmlns="http://www.w3.org/2000/svg"
   width="10mm"
   height="5mm"
   viewBox="0 0 10 5"
   version="1.1"
   id="svg8">
  <defs
     id="defs2" />
"""
NS_DECLS = """   xmlns:dc="http://purl.org/dc/elements/1.1/"
   xmlns:cc="http://creativecommons.org/ns#"
   xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
"""
METADATA = """  <metadata
     id="metadata5">
    <rdf:RDF>
      <cc:Work
         rdf:about="">
        <dc:format>image/svg+xml</dc:format>
        <dc:type
           rdf:resource="http://purl.org/dc/dcmitype/StillImage" />
        {children}
      </cc:Work>
    </rdf:RDF>
  </metadata>
"""
SHAPE = '<rect x="1" y="1" width="{w}" height="2" id="r1" style="fill:#0c2d53" />'
SVG_CLOSE = """  <g id="layer1">
    {shape}
  </g>
</svg>
"""

TITLE = "<dc:title>A boat</dc:title>"
DATE = "<dc:date>2019</dc:date>"
CREATOR = "<dc:creator><cc:Agent><dc:title>Ann Author</dc:title></cc:Agent></dc:creator>"
RIGHTS = "<dc:rights><cc:Agent><dc:title>Copyright Ann Author</dc:title></cc:Agent></dc:rights>"
LIC = '<cc:license rdf:resource="%s" />' % LICENSE
COMPLETE = "\n        ".join([TITLE, DATE, CREATOR, RIGHTS, LIC])
EMPTY = "<dc:title></dc:title>"

EMPTY_FORMS = {
    "absent": None,
    "self-closing": "<{q} />",
    "open-close": "<{q}></{q}>",
    "whitespace": "<{q}>  \n   </{q}>",
}
FIELD_QNAMES = {"title": "dc:title", "date": "dc:date", "creator": "dc:creator",
                "rights": "dc:rights", "license": "cc:license"}
FIELD_XML = {"title": TITLE, "date": DATE, "creator": CREATOR, "rights": RIGHTS,
             "license": LIC}

AUTHOR = 'creator = "Ann Author"\nrights = "Copyright Ann Author"\n'


def make_svg(children=EMPTY, width=2, metadata=True, ns=True, metadata_text=None):
    meta = metadata_text if metadata_text is not None else (
        METADATA.format(children=children) if metadata else "")
    return (SVG_OPEN.format(ns=NS_DECLS if ns else "") + meta
            + SVG_CLOSE.format(shape=SHAPE.format(w=width))).encode()


def without_field(field, form="absent"):
    parts = []
    for f in drawings.FIELDS:
        if f != field:
            parts.append(FIELD_XML[f])
        elif EMPTY_FORMS[form] is not None:
            parts.append(EMPTY_FORMS[form].format(q=FIELD_QNAMES[field]))
    return "\n        ".join(parts)


def make_png(fingerprint=None):
    """A valid 2x1 greyscale PNG, optionally with the fingerprint chunk."""
    def chunk(ctype, body):
        return (struct.pack(">I", len(body)) + ctype + body
                + struct.pack(">I", zlib.crc32(ctype + body) & 0xFFFFFFFF))
    ihdr = struct.pack(">IIBBBBB", 2, 1, 8, 0, 0, 0, 0)
    data = (drawings.PNG_SIGNATURE + chunk(b"IHDR", ihdr)
            + chunk(b"tEXt", b"Software\0test")
            + chunk(b"IDAT", zlib.compress(b"\0\x10\x20"))
            + chunk(b"IEND", b""))
    if fingerprint is not None:
        data = drawings.png_set_text(data, drawings.PNG_FINGERPRINT_KEY, fingerprint)
    return data


def strip_metadata(data):
    return re.sub(rb"\s*<metadata.*?</metadata>", b"", data, count=1, flags=re.S)


class Repo:
    """A temporary git repository."""

    def __init__(self, path):
        self.path = Path(path)
        self.path.mkdir(parents=True, exist_ok=True)
        self.git("init", "-q", "-b", "main")

    def git(self, *args, check=True, env=None, date=None):
        full_env = dict(os.environ)
        if env:
            full_env.update(env)
        if date:
            full_env["GIT_AUTHOR_DATE"] = full_env["GIT_COMMITTER_DATE"] = date
        result = subprocess.run(["git", *args], cwd=self.path, capture_output=True,
                                text=True, env=full_env)
        if check and result.returncode != 0:
            raise AssertionError("git %s failed:\n%s%s" % (args, result.stdout, result.stderr))
        return result

    def write(self, name, data):
        path = self.path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data if isinstance(data, bytes) else data.encode())
        return path

    def read(self, name):
        return (self.path / name).read_bytes()

    def add(self, *names):
        self.git("add", "--", *names)

    def commit(self, *names, msg="c", date=None):
        if names:
            self.add(*names)
        self.git("commit", "-q", "--no-verify", "-m", msg, date=date)


def run_quiet(func, *args, **kwargs):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = func(*args, **kwargs)
        except drawings.DrawingsError as e:
            print(str(e), file=err)
            code = "error"
    return code, out.getvalue(), err.getvalue()


class TempRepoCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.repo = Repo(self.tmp / "main")

    def tearDown(self):
        self._tmp.cleanup()

    def titles(self, entries):
        path = self.tmp / "titles.toml"
        lines = ["[titles]"] + ['"%s" = "%s"' % kv for kv in entries.items()]
        path.write_text("\n".join(lines) + "\n")
        return str(path)

    def fill(self, files=(), titles=None, cwd=None):
        return run_quiet(drawings.fill, list(files), titles, cwd=str(cwd or self.repo.path))

    def check(self, files=(), export=False):
        return run_quiet(drawings.check, list(files), export, cwd=str(self.repo.path))


# --------------------------------------------------------------------------
# fill

class FillTest(TempRepoCase):
    def setUp(self):
        super().setUp()
        self.repo.write("author.toml", AUTHOR)

    def assert_complete(self, data, title="A boat"):
        values = drawings.read_fields(data)
        self.assertEqual(values["title"], title)
        self.assertEqual(values["creator"], "Ann Author")
        self.assertEqual(values["rights"], "Copyright Ann Author")
        self.assertEqual(values["license"], LICENSE)
        self.assertTrue(values["date"])
        self.assertEqual(drawings.metadata_problems(data), [])

    def test_inserts_block_when_metadata_absent(self):
        original = make_svg(metadata=False)
        self.repo.write("a.svg", original)
        code, _, err = self.fill(titles=self.titles({"a.svg": "A boat"}))
        self.assertEqual(code, 0, err)
        new = self.repo.read("a.svg")
        self.assert_complete(new)
        self.assertEqual(strip_metadata(new), original)
        self.assertEqual(drawings.fingerprint(new), drawings.fingerprint(original))

    def test_inserted_block_declares_namespaces_on_metadata(self):
        original = make_svg(metadata=False, ns=False)
        self.repo.write("a.svg", original)
        code, _, err = self.fill(titles=self.titles({"a.svg": "A boat"}))
        self.assertEqual(code, 0, err)
        new = self.repo.read("a.svg")
        self.assert_complete(new)
        svg_tag = new[new.find(b"<svg"):new.find(b">", new.find(b"<svg"))]
        self.assertNotIn(b"xmlns:dc", svg_tag)
        meta_tag = new[new.find(b"<metadata"):new.find(b">", new.find(b"<metadata"))]
        for prefix in (b"dc", b"cc", b"rdf"):
            self.assertIn(b"xmlns:" + prefix, meta_tag)
        self.assertEqual(drawings.fingerprint(new), drawings.fingerprint(original))

    def test_empty_metadata_gains_namespaces_on_metadata(self):
        original = make_svg(ns=False, metadata_text='  <metadata\n     id="metadata5" />\n')
        self.repo.write("a.svg", original)
        code, _, err = self.fill(titles=self.titles({"a.svg": "A boat"}))
        self.assertEqual(code, 0, err)
        new = self.repo.read("a.svg")
        self.assert_complete(new)
        meta_tag = new[new.find(b"<metadata"):new.find(b">", new.find(b"<metadata"))]
        self.assertIn(b"xmlns:dc", meta_tag)
        self.assertEqual(drawings.fingerprint(new), drawings.fingerprint(original))

    def test_bare_self_closing_metadata_gains_namespaces(self):
        # The namespace declarations and the expansion of <metadata/> are two
        # edits at the same offset; their order decides whether this works.
        for form in ("<metadata/>", "<metadata />"):
            with self.subTest(form=form):
                original = make_svg(ns=False, metadata_text="  %s\n" % form)
                self.repo.write("a.svg", original)
                code, _, err = self.fill(titles=self.titles({"a.svg": "A boat"}))
                self.assertEqual(code, 0, err)
                new = self.repo.read("a.svg")
                self.assert_complete(new)
                self.assertIn(b'<metadata xmlns:dc="http://purl.org/dc/elements/1.1/" '
                              b'xmlns:cc="http://creativecommons.org/ns#" '
                              b'xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">',
                              new)
                self.assertEqual(drawings.fingerprint(new), drawings.fingerprint(original))

    def test_whitespace_only_field_replaced_byte_exact(self):
        for field, expected in (("title", b"<dc:title>A boat</dc:title>"),
                                ("date", ("<dc:date>%s</dc:date>" % THIS_YEAR).encode())):
            with self.subTest(field=field):
                original = make_svg(without_field(field, "whitespace"))
                self.repo.write("a.svg", original)
                code, _, err = self.fill(titles=self.titles({"a.svg": "A boat"}))
                self.assertEqual(code, 0, err)
                new = self.repo.read("a.svg")
                self.assertIn(expected, new)
                self.assertEqual(len(new) - len(original),
                                 len(expected) - len(EMPTY_FORMS["whitespace"].format(
                                     q=FIELD_QNAMES[field]).encode()))

    def test_metadata_without_work(self):
        original = make_svg(metadata_text='  <metadata\n     id="metadata5">\n  </metadata>\n')
        self.repo.write("a.svg", original)
        code, _, err = self.fill(titles=self.titles({"a.svg": "A boat"}))
        self.assertEqual(code, 0, err)
        self.assert_complete(self.repo.read("a.svg"))

    def test_each_empty_form_is_filled(self):
        for field in drawings.FIELDS:
            for form in EMPTY_FORMS:
                if field == "license" and form == "whitespace":
                    continue  # cc:license carries its value in an attribute
                with self.subTest(field=field, form=form):
                    original = make_svg(without_field(field, form))
                    self.assertTrue(drawings.metadata_problems(original))
                    self.repo.write("a.svg", original)
                    code, _, err = self.fill(titles=self.titles({"a.svg": "A boat"}))
                    self.assertEqual(code, 0, err)
                    new = self.repo.read("a.svg")
                    self.assert_complete(new)
                    self.assertEqual(drawings.fingerprint(new), drawings.fingerprint(original))

    def test_empty_licence_attribute_is_filled(self):
        children = without_field("license") + '\n        <cc:license rdf:resource="  " />'
        self.repo.write("a.svg", make_svg(children))
        code, _, err = self.fill()
        self.assertEqual(code, 0, err)
        self.assert_complete(self.repo.read("a.svg"))

    def test_existing_creator_and_title_kept(self):
        children = "\n        ".join([
            "<dc:title>Old title</dc:title>",
            "<dc:creator><cc:Agent><dc:title>Someone Else</dc:title></cc:Agent></dc:creator>"])
        self.repo.write("a.svg", make_svg(children))
        code, out, err = self.fill(titles=self.titles({"a.svg": "New title"}))
        self.assertEqual(code, 0, err)
        values = drawings.read_fields(self.repo.read("a.svg"))
        self.assertEqual(values["title"], "Old title")
        self.assertEqual(values["creator"], "Someone Else")
        self.assertEqual(values["rights"], "Copyright Ann Author")
        self.assertIn("titles-file entry is ignored", out)

    def test_existing_other_licence_not_overwritten(self):
        other = without_field("license") + \
            '\n        <cc:license rdf:resource="https://example.invalid/other" />'
        self.repo.write("a.svg", make_svg(other))
        code, _, err = self.fill()
        self.assertEqual(code, 0, err)
        new = self.repo.read("a.svg")
        self.assertEqual(drawings.read_fields(new)["license"], "https://example.invalid/other")
        self.assertTrue(drawings.metadata_problems(new))

    def fill_one(self, field, empty_xml):
        """Fill a drawing whose only empty field is field, given as empty_xml."""
        children = "\n        ".join(
            empty_xml if f == field else FIELD_XML[f] for f in drawings.FIELDS)
        original = make_svg(children)
        self.repo.write("a.svg", original)
        code, _, err = self.fill(titles=self.titles({"a.svg": "A boat"}))
        self.assertEqual(code, 0, err)
        new = self.repo.read("a.svg")
        self.assert_complete(new)
        self.assertEqual(drawings.fingerprint(new), drawings.fingerprint(original))
        return new

    def test_empty_agent_title_filled_in_place(self):
        new = self.fill_one("creator", '<dc:creator id="c1"><cc:Agent rdf:about="urn:x">'
                                       '<dc:title></dc:title></cc:Agent></dc:creator>')
        self.assertIn(b'<dc:creator id="c1"><cc:Agent rdf:about="urn:x">'
                      b'<dc:title>Ann Author</dc:title></cc:Agent></dc:creator>', new)

    def test_empty_agent_gains_title(self):
        new = self.fill_one("rights", '<dc:rights><cc:Agent rdf:about="urn:x" /></dc:rights>')
        self.assertIn(b'<cc:Agent rdf:about="urn:x">', new)
        self.assertEqual(new.count(b"<cc:Agent"), 2)  # creator's and rights' only

    def test_self_closing_creator_keeps_attributes(self):
        new = self.fill_one("creator", '<dc:creator id="c1" />')
        self.assertIn(b'<dc:creator id="c1">', new)

    def test_creator_other_children_kept(self):
        new = self.fill_one("creator", "<dc:creator><rdf:Bag /></dc:creator>")
        self.assertIn(b"<rdf:Bag />", new)

    def test_empty_title_keeps_attributes(self):
        new = self.fill_one("title", '<dc:title xml:lang="en"></dc:title>')
        self.assertIn(b'<dc:title xml:lang="en">A boat</dc:title>', new)

    def test_empty_licence_keeps_other_attributes(self):
        new = self.fill_one("license", '<cc:license id="l1" rdf:resource="" />')
        self.assertIn(('<cc:license id="l1" rdf:resource="%s" />' % LICENSE).encode(), new)

    def test_title_with_child_elements_refused(self):
        children = without_field("title") + "\n        <dc:title><rdf:Alt /></dc:title>"
        original = make_svg(children)
        self.repo.write("a.svg", original)
        code, _, err = self.fill(titles=self.titles({"a.svg": "A boat"}))
        self.assertEqual(code, "error")
        self.assertIn("child elements", err)
        self.assertEqual(self.repo.read("a.svg"), original)

    def assert_refused(self, children, message, titles=None):
        original = make_svg(children)
        self.repo.write("a.svg", original)
        code, _, err = self.fill(titles=titles or self.titles({"a.svg": "A boat"}))
        self.assertEqual(code, "error")
        self.assertIn(message, err)
        self.assertNotIn("Traceback", err)
        self.assertEqual(self.repo.read("a.svg"), original)

    def test_field_holding_only_markup_refused(self):
        for field, xml in (("title", "<dc:title><!-- to do --></dc:title>"),
                           ("date", "<dc:date><![CDATA[ ]]></dc:date>"),
                           ("creator", "<dc:creator><?pi x?></dc:creator>"),
                           ("rights", "<dc:rights><cc:Agent><dc:title><!-- x -->"
                                      "</dc:title></cc:Agent></dc:rights>")):
            with self.subTest(field=field):
                children = without_field(field) + "\n        " + xml
                self.assert_refused(children, "holds a comment, processing instruction")

    def test_fill_and_check_agree_on_character_references(self):
        # check reads a field through the XML parser, so a character reference
        # for whitespace is empty and one for any other character is content.
        # fill must agree: fill what check calls empty, leave the rest.
        blank = ["&#x20;", "&#9;", "&#10;", "&#13;", " &#32;\n ", "&#xA0;", "\u00a0"]
        content = ["&amp;", "&#65;", "&lt;"]
        for ref in blank + content:
            with self.subTest(ref=ref):
                original = make_svg(without_field("title") + "\n        <dc:title>%s</dc:title>" % ref)
                self.repo.write("a.svg", original)
                check_says_empty = "missing or empty: title" in " ".join(
                    drawings.metadata_problems(original))
                self.assertEqual(check_says_empty, ref in blank)
                code, out, err = self.fill(titles=self.titles({"a.svg": "A boat"}))
                self.assertEqual(code, 0, err)
                new = self.repo.read("a.svg")
                if ref in blank:
                    self.assertIn(b"<dc:title>A boat</dc:title>", new)
                    self.assertEqual(drawings.metadata_problems(new), [])
                    self.assertEqual(drawings.fingerprint(new), drawings.fingerprint(original))
                else:
                    self.assertEqual(new, original)
                    self.assertIn("complete, unchanged", out)
                    self.assertEqual(drawings.metadata_problems(new), [])

    def fill_and_check_agree(self, original, filled):
        """check and fill read original's title the same way: check reports
        it empty exactly when fill writes it; the result then passes check
        and nothing outside <metadata> changed."""
        self.repo.write("a.svg", original)
        says_empty = "missing or empty: title" in " ".join(drawings.metadata_problems(original))
        self.assertEqual(says_empty, filled)
        code, out, err = self.fill(titles=self.titles({"a.svg": "Caf\u00e9 boat"}))
        self.assertEqual(code, 0, err)
        new = self.repo.read("a.svg")
        self.assertEqual(drawings.metadata_problems(new), [])
        self.assertEqual(drawings.fingerprint(new), drawings.fingerprint(original))
        if filled:
            self.assertEqual(drawings.read_fields(new)["title"], "Caf\u00e9 boat")
        else:
            self.assertEqual(new, original)
            self.assertIn("complete, unchanged", out)
        return new

    def latin1_svg(self, title_bytes):
        svg = make_svg(without_field("title") + "\n        <dc:title>@@</dc:title>")
        svg = svg.replace(b'encoding="UTF-8"', b'encoding="ISO-8859-1"')
        return svg.replace(b"@@", title_bytes)

    def dtd_svg(self, entity, title):
        svg = make_svg(without_field("title") + "\n        <dc:title>%s</dc:title>" % title)
        return svg.replace(b"?>\n", b'?>\n<!DOCTYPE svg [\n  <!ENTITY e "%s">\n]>\n'
                           % entity.encode(), 1)

    def test_non_utf8_drawing_with_raw_no_break_space(self):
        new = self.fill_and_check_agree(self.latin1_svg(b"\xa0"), filled=True)
        # Written in the drawing's own encoding (\xe9 is e-acute in ISO-8859-1).
        self.assertIn(b"<dc:title>Caf\xe9 boat</dc:title>", new)

    def test_non_utf8_drawing_with_title(self):
        self.fill_and_check_agree(self.latin1_svg(b"Caf\xe9"), filled=False)

    def test_dtd_entity_expanding_to_whitespace(self):
        new = self.fill_and_check_agree(self.dtd_svg(" ", "&e;"), filled=True)
        self.assertIn(b"<!ENTITY e", new)

    def test_dtd_entity_expanding_to_text(self):
        self.fill_and_check_agree(self.dtd_svg("Name", "&e;"), filled=False)

    def test_unknown_encoding_reported_without_traceback(self):
        svg = make_svg().replace(b'encoding="UTF-8"', b'encoding="no-such-codec"')
        self.repo.write("a.svg", svg)
        code, _, err = self.fill(titles=self.titles({"a.svg": "A boat"}))
        self.assertEqual(code, "error")
        self.assertIn("cannot read the XML", err)
        self.assertEqual(self.repo.read("a.svg"), svg)
        self.assertIn("cannot read the XML", drawings.metadata_problems(svg)[0])

    def test_multi_byte_encoding_reported_without_traceback(self):
        # The XML parser refuses these with a ValueError, not a ParseError.
        for name in ("shift_jis", "utf-7"):
            with self.subTest(encoding=name):
                svg = make_svg().replace(b'encoding="UTF-8"', b'encoding="%s"'
                                         % name.encode())
                self.repo.write("a.svg", svg)
                code, _, err = self.fill(titles=self.titles({"a.svg": "A boat"}))
                self.assertEqual(code, "error")
                self.assertIn("a.svg: cannot read the XML", err)
                self.assertEqual(self.repo.read("a.svg"), svg)
                self.repo.add("a.svg")
                code, _, err = self.check()
                self.assertEqual(code, 1)
                self.assertIn("a.svg: cannot read the XML", err)
                self.assertNotIn("Traceback", err)

    def test_multi_byte_encoding_on_command_line_has_no_traceback(self):
        svg = make_svg().replace(b'encoding="UTF-8"', b'encoding="shift_jis"')
        self.repo.write("a.svg", svg)
        self.repo.add("a.svg")
        for args in (["check"], ["fill", "a.svg"]):
            with self.subTest(args=args):
                result = subprocess.run(
                    [sys.executable, str(SCRIPTS / "drawings.py"), *args],
                    cwd=self.repo.path, capture_output=True, text=True)
                self.assertEqual(result.returncode, 1)
                self.assertIn("cannot read the XML", result.stderr)
                self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(self.repo.read("a.svg"), svg)

    def test_document_encoding(self):
        decl = b'<?xml version="1.0" encoding="%s"?><svg/>'
        self.assertEqual(drawings.document_encoding(b"<svg/>"), "utf-8")
        self.assertEqual(drawings.document_encoding(decl % b"ISO-8859-1"), "ISO-8859-1")
        for name in (b"UTF-16", b"no-such-codec"):
            with self.assertRaisesRegex(drawings.DrawingsError, "which fill cannot edit"):
                drawings.document_encoding(decl % name)

    def test_character_reference_in_agent_title_filled(self):
        children = without_field("creator") + (
            "\n        <dc:creator><cc:Agent><dc:title>&#x20;</dc:title></cc:Agent></dc:creator>")
        self.repo.write("a.svg", make_svg(children))
        code, _, err = self.fill(titles=self.titles({"a.svg": "A boat"}))
        self.assertEqual(code, 0, err)
        self.assertIn(b"<cc:Agent><dc:title>Ann Author</dc:title></cc:Agent>",
                      self.repo.read("a.svg"))

    def test_character_reference_beside_markup_refused(self):
        children = without_field("title") + "\n        <dc:title>&#x20;<!-- x --></dc:title>"
        self.assert_refused(children, "holds a comment, processing instruction")

    def test_licence_under_second_rdf_prefix_refused_cleanly(self):
        children = (without_field("license") + '\n        <cc:license '
                    'xmlns:r="http://www.w3.org/1999/02/22-rdf-syntax-ns#" r:resource="" />')
        self.assert_refused(children, "would not be well-formed XML")

    def test_control_character_in_title_refused(self):
        path = self.tmp / "titles.toml"
        path.write_text('[titles]\n"a.svg" = "A \\u0001 boat"\n')
        self.assert_refused(EMPTY, "control character", titles=str(path))

    def test_control_character_in_author_refused(self):
        self.repo.write("author.toml", 'creator = "Ann\\u0007"\nrights = "Copyright Ann"\n')
        self.assert_refused(without_field("creator"), "control character")

    def test_guard_refuses_dropped_metadata_element(self):
        def wholesale(data, node, field, value):
            return (node.start, node.end,
                    drawings._field_xml(field, value, drawings._indent(data, node)))
        original = make_svg(without_field("creator") + '\n        <dc:creator>'
                            '<cc:Agent rdf:about="urn:x" /></dc:creator>')
        saved = drawings._fill_existing
        drawings._fill_existing = wholesale
        try:
            with self.assertRaisesRegex(drawings.DrawingsError, "would drop Agent"):
                drawings.fill_bytes(original, {"creator": "Ann Author"})
        finally:
            drawings._fill_existing = saved

    def test_title_from_titles_file_is_escaped(self):
        self.repo.write("a.svg", make_svg())
        code, _, err = self.fill(titles=self.titles({"a.svg": "Boat & <buoy>"}))
        self.assertEqual(code, 0, err)
        new = self.repo.read("a.svg")
        self.assertIn(b"Boat &amp; &lt;buoy&gt;", new)
        self.assert_complete(new, title="Boat & <buoy>")

    def test_missing_title_entry_writes_nothing(self):
        a, b = make_svg(), make_svg(width=3)
        self.repo.write("a.svg", a)
        self.repo.write("b.svg", b)
        code, _, err = self.fill(titles=self.titles({"a.svg": "A boat"}))
        self.assertEqual(code, "error")
        self.assertIn("b.svg", err)
        self.assertEqual(self.repo.read("a.svg"), a)
        self.assertEqual(self.repo.read("b.svg"), b)

    def test_no_titles_option_with_empty_title_writes_nothing(self):
        a = make_svg()
        self.repo.write("a.svg", a)
        code, _, err = self.fill()
        self.assertEqual(code, "error")
        self.assertIn("--titles", err)
        self.assertEqual(self.repo.read("a.svg"), a)

    def test_unknown_key_writes_nothing(self):
        a = make_svg()
        self.repo.write("a.svg", a)
        code, _, err = self.fill(titles=self.titles({"a.svg": "A boat", "typo.svg": "X"}))
        self.assertEqual(code, "error")
        self.assertIn("typo.svg", err)
        self.assertEqual(self.repo.read("a.svg"), a)

    def test_empty_title_string_writes_nothing(self):
        a = make_svg()
        self.repo.write("a.svg", a)
        code, _, err = self.fill(titles=self.titles({"a.svg": "  "}))
        self.assertEqual(code, "error")
        self.assertIn("empty", err)
        self.assertEqual(self.repo.read("a.svg"), a)

    def test_subset_ignores_entries_for_other_drawings(self):
        b = make_svg(width=3)
        self.repo.write("a.svg", make_svg())
        self.repo.write("b.svg", b)
        titles = self.titles({"a.svg": "A boat", "b.svg": "B boat"})
        code, _, err = self.fill(["a.svg"], titles)
        self.assertEqual(code, 0, err)
        self.assert_complete(self.repo.read("a.svg"))
        self.assertEqual(self.repo.read("b.svg"), b)

    def test_default_fills_every_svg_present(self):
        self.repo.write("a.svg", make_svg())
        self.repo.write("b.svg", make_svg(width=3))
        code, _, err = self.fill(titles=self.titles({"a.svg": "A boat", "b.svg": "B boat"}))
        self.assertEqual(code, 0, err)
        self.assert_complete(self.repo.read("a.svg"))
        self.assert_complete(self.repo.read("b.svg"), title="B boat")

    def test_rerun_changes_nothing(self):
        self.repo.write("a.svg", make_svg())
        titles = self.titles({"a.svg": "A boat"})
        self.assertEqual(self.fill(titles=titles)[0], 0)
        once = self.repo.read("a.svg")
        code, out, err = self.fill(titles=titles)
        self.assertEqual(code, 0, err)
        self.assertEqual(self.repo.read("a.svg"), once)
        self.assertIn("complete, unchanged", out)

    def test_non_metadata_bytes_unchanged(self):
        original = make_svg(without_field("rights", "self-closing"))
        self.repo.write("a.svg", original)
        self.assertEqual(self.fill()[0], 0)
        new = self.repo.read("a.svg")
        self.assertNotEqual(new, original)
        self.assertEqual(strip_metadata(new), strip_metadata(original))

    def test_year_from_first_commit(self):
        self.repo.write("a.svg", make_svg())
        self.repo.commit("a.svg", date="2019-05-01T12:00:00+00:00")
        self.repo.write("a.svg", make_svg(width=3))
        self.repo.commit("a.svg", date="2023-05-01T12:00:00+00:00")
        code, _, err = self.fill(titles=self.titles({"a.svg": "A boat"}))
        self.assertEqual(code, 0, err)
        self.assertEqual(drawings.read_fields(self.repo.read("a.svg"))["date"], "2019")

    def test_year_of_name_with_glob_characters_is_its_own(self):
        self.repo.write("a1.svg", "".join("line %d\n" % i for i in range(200)))
        self.repo.commit("a1.svg", date="2015-05-01T12:00:00+00:00")
        self.repo.write("a[1].svg", make_svg())
        self.repo.commit("a[1].svg", date="2019-05-01T12:00:00+00:00")
        code, _, err = self.fill(["a[1].svg"], titles=self.titles({"a[1].svg": "A boat"}))
        self.assertEqual(code, 0, err)
        self.assertEqual(drawings.read_fields(self.repo.read("a[1].svg"))["date"], "2019")

    def test_year_of_near_copy_is_its_own(self):
        # A variant committed as a near-copy of an older drawing (like a
        # _wide version) keeps the year it was added, not the original's.
        self.repo.write("a.svg", make_svg())
        self.repo.commit("a.svg", date="2019-05-01T12:00:00+00:00")
        self.repo.write("a_wide.svg", make_svg(width=3))
        self.repo.commit("a_wide.svg", date="2023-05-01T12:00:00+00:00")
        code, _, err = self.fill(["a_wide.svg"], titles=self.titles({"a_wide.svg": "A boat, wide"}))
        self.assertEqual(code, 0, err)
        self.assertEqual(drawings.read_fields(self.repo.read("a_wide.svg"))["date"], "2023")

    def test_year_of_renamed_drawing_is_the_rename_year(self):
        # No --follow: the date is the year this path was added.
        self.repo.write("a.svg", make_svg())
        self.repo.commit("a.svg", date="2019-05-01T12:00:00+00:00")
        self.repo.git("mv", "a.svg", "b.svg")
        self.repo.commit(date="2023-05-01T12:00:00+00:00")
        code, _, err = self.fill(["b.svg"], titles=self.titles({"b.svg": "A boat"}))
        self.assertEqual(code, 0, err)
        self.assertEqual(drawings.read_fields(self.repo.read("b.svg"))["date"], "2023")

    def test_readme_states_the_date_rule(self):
        # The README must say what the code does: the year the path was
        # added, so a renamed drawing gets the year of the rename.
        text = " ".join((REPO / "README.md").read_text().lower().split())
        self.assertNotIn("the year the svg was first committed", text)
        self.assertIn("a renamed drawing gets the year of the rename", text)

    def test_year_of_uncommitted_file_is_this_year(self):
        self.repo.write("a.svg", make_svg())
        self.assertEqual(self.fill(titles=self.titles({"a.svg": "A boat"}))[0], 0)
        self.assertEqual(drawings.read_fields(self.repo.read("a.svg"))["date"], THIS_YEAR)

    def test_missing_author_file_refuses_and_writes_nothing(self):
        (self.repo.path / "author.toml").unlink()
        a = make_svg()
        self.repo.write("a.svg", a)
        code, _, err = self.fill(titles=self.titles({"a.svg": "A boat"}))
        self.assertEqual(code, "error")
        self.assertIn(str(self.repo.path.resolve() / "author.toml"), err)
        self.assertIn('creator = "', err)
        self.assertEqual(self.repo.read("a.svg"), a)
        self.assertFalse((self.repo.path / "author.toml").exists())

    def test_author_file_with_empty_field_refuses(self):
        self.repo.write("author.toml", 'creator = "Ann Author"\nrights = ""\n')
        a = make_svg()
        self.repo.write("a.svg", a)
        code, _, err = self.fill(titles=self.titles({"a.svg": "A boat"}))
        self.assertEqual(code, "error")
        self.assertIn("rights", err)
        self.assertEqual(self.repo.read("a.svg"), a)

    def test_author_file_not_needed_when_creator_and_rights_set(self):
        (self.repo.path / "author.toml").unlink()
        self.repo.write("a.svg", make_svg(without_field("title")))
        code, _, err = self.fill(titles=self.titles({"a.svg": "A boat"}))
        self.assertEqual(code, 0, err)
        self.assert_complete(self.repo.read("a.svg"))

    def test_wrong_namespace_prefix_refuses(self):
        bad = make_svg(metadata=False).replace(
            b'xmlns:dc="http://purl.org/dc/elements/1.1/"', b'xmlns:dc="http://example.invalid/"')
        self.repo.write("a.svg", bad)
        code, _, err = self.fill(titles=self.titles({"a.svg": "A boat"}))
        self.assertEqual(code, "error")
        self.assertIn("prefix dc", err)
        self.assertEqual(self.repo.read("a.svg"), bad)

    def test_non_ascii_namespace_in_non_utf8_drawing_refuses(self):
        # \xe9 is valid ISO-8859-1, so the drawing parses, but it is not UTF-8.
        bad = make_svg(metadata=False).replace(
            b'xmlns:dc="http://purl.org/dc/elements/1.1/"',
            b'xmlns:dc="http://example.invalid/caf\xe9"').replace(
            b'encoding="UTF-8"', b'encoding="ISO-8859-1"')
        self.repo.write("a.svg", bad)
        code, _, err = self.fill(titles=self.titles({"a.svg": "A boat"}))
        self.assertEqual(code, "error")
        self.assertIn("prefix dc", err)
        self.assertEqual(self.repo.read("a.svg"), bad)


class ErrorMessageTest(TempRepoCase):
    """Failures are reported as messages, not tracebacks."""

    def test_fill_missing_file(self):
        code, _, err = self.fill(["nope.svg"])
        self.assertEqual(code, "error")
        self.assertIn("nope.svg: no such file", err)

    def test_fill_directory(self):
        (self.repo.path / "d.svg").mkdir()
        code, _, err = self.fill(["d.svg"])
        self.assertEqual(code, "error")
        self.assertIn("d.svg: no such file", err)

    def test_command_line_has_no_traceback(self):
        result = subprocess.run([sys.executable, str(SCRIPTS / "drawings.py"), "fill", "nope.svg"],
                                cwd=self.repo.path, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("drawings.py: nope.svg: no such file", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_checkout_path_not_utf8(self):
        # repo_root and main_clone_root read paths from git.
        repo = Repo(self.tmp / os.fsdecode(b"\xffclone"))
        repo.write("author.toml", AUTHOR)
        repo.write("a.svg", make_svg())
        code, _, err = run_quiet(drawings.fill, ["a.svg"], self.titles({"a.svg": "A boat"}),
                                 cwd=str(repo.path))
        self.assertEqual(code, 0, err)
        self.assertEqual(drawings.read_fields(repo.read("a.svg"))["creator"], "Ann Author")
        repo.add("a.svg")
        code, _, err = run_quiet(drawings.check, [], False, cwd=str(repo.path))
        self.assertEqual(code, 1)
        self.assertIn("a.png is missing", err)

    def test_fill_prints_a_name_that_is_not_utf8(self):
        name = os.fsdecode(b"\xff.svg")
        (self.repo.path / name).write_bytes(make_svg(COMPLETE))
        result = subprocess.run([sys.executable, str(SCRIPTS / "drawings.py"), "fill"],
                                cwd=self.repo.path, capture_output=True)
        stderr = result.stderr.decode(errors="replace")
        self.assertEqual(result.returncode, 0, stderr)
        self.assertNotIn("Traceback", stderr)
        self.assertIn(b"complete, unchanged", result.stdout)

    def test_export_timeout(self):
        slow = self.tmp / "slow-inkscape"
        slow.write_text("#!/bin/sh\nexec sleep 10\n")
        slow.chmod(0o755)
        svg = self.repo.write("a.svg", make_svg(COMPLETE))
        saved = drawings.EXPORT_TIMEOUT
        drawings.EXPORT_TIMEOUT = 0.5
        try:
            with self.assertRaisesRegex(drawings.DrawingsError, "did not finish exporting"):
                drawings.export_png(svg, str(slow))
        finally:
            drawings.EXPORT_TIMEOUT = saved
        self.assertFalse((self.repo.path / "a.png").exists())

    def test_export_cannot_run_inkscape(self):
        broken = self.tmp / "not-executable"
        broken.write_text("")
        svg = self.repo.write("a.svg", make_svg(COMPLETE))
        with self.assertRaisesRegex(drawings.DrawingsError, "cannot run"):
            drawings.export_png(svg, str(broken))


class AuthorFileTest(TempRepoCase):
    def test_found_from_linked_worktree(self):
        self.repo.write("README", "x")
        self.repo.commit("README")
        wt = self.tmp / "wt"
        self.repo.git("worktree", "add", "-q", "-b", "feature", str(wt))
        self.repo.write("author.toml", AUTHOR)
        self.assertEqual(drawings.author_path(wt), (self.repo.path / "author.toml").resolve())
        (wt / "a.svg").write_bytes(make_svg())
        code, _, err = self.fill(titles=self.titles({"a.svg": "A boat"}), cwd=wt)
        self.assertEqual(code, 0, err)
        self.assertEqual(drawings.read_fields((wt / "a.svg").read_bytes())["creator"], "Ann Author")

    def test_found_from_subdirectory_of_main_clone(self):
        sub = self.repo.path / "sub"
        sub.mkdir()
        self.assertEqual(drawings.author_path(sub), (self.repo.path / "author.toml").resolve())

    def test_git_user_name_ignored(self):
        self.repo.git("config", "user.name", "Somebody Else")
        self.repo.write("author.toml", AUTHOR)
        self.repo.write("a.svg", make_svg())
        self.assertEqual(self.fill(titles=self.titles({"a.svg": "A boat"}))[0], 0)
        new = self.repo.read("a.svg")
        self.assertEqual(drawings.read_fields(new)["creator"], "Ann Author")
        self.assertNotIn(b"Somebody Else", new)


# --------------------------------------------------------------------------
# fingerprint and PNG chunk

class FingerprintTest(unittest.TestCase):
    def test_ignores_metadata_edits(self):
        self.assertEqual(drawings.fingerprint(make_svg(EMPTY)),
                         drawings.fingerprint(make_svg(COMPLETE)))

    def test_ignores_metadata_absent_versus_present(self):
        self.assertEqual(drawings.fingerprint(make_svg(metadata=False)),
                         drawings.fingerprint(make_svg(COMPLETE)))

    def test_ignores_crlf_line_ends(self):
        # git with core.autocrlf or eol=crlf keeps CRLF on disk, LF in the index.
        lf = make_svg(COMPLETE)
        self.assertEqual(drawings.fingerprint(lf.replace(b"\n", b"\r\n")),
                         drawings.fingerprint(lf))

    def test_changes_on_shape_edit(self):
        self.assertNotEqual(drawings.fingerprint(make_svg(COMPLETE, width=2)),
                            drawings.fingerprint(make_svg(COMPLETE, width=3)))

    def test_bad_bytes_in_tag_name_raise_drawings_error(self):
        # scan names the tag in its message; bytes that are not UTF-8 must
        # not turn that into a UnicodeDecodeError.
        for data in (b"<svg><\xff>", b"<svg></\xff>", b"<svg><a></\xff>"):
            with self.subTest(data=data):
                with self.assertRaises(drawings.DrawingsError):
                    drawings.fingerprint(data)


class PngTextTest(unittest.TestCase):
    def chunks(self, data):
        out = []
        for ctype, start, end in drawings.png_chunks(data):
            body = data[start + 8:end - 4]
            crc = struct.unpack(">I", data[end - 4:end])[0]
            self.assertEqual(crc, zlib.crc32(ctype + body) & 0xFFFFFFFF, ctype)
            out.append((ctype, body))
        return out

    def test_round_trip(self):
        original = make_png()
        data = drawings.png_set_text(original, "drawings-svg-sha256", "abc123")
        chunks = self.chunks(data)
        types = [c for c, _ in chunks]
        self.assertEqual(types[0], b"IHDR")
        self.assertEqual(types[-1], b"IEND")
        self.assertLess(types.index(b"tEXt"), types.index(b"IDAT"))
        idat = b"".join(b for c, b in chunks if c == b"IDAT")
        self.assertEqual(zlib.decompress(idat), b"\0\x10\x20")
        self.assertEqual(drawings.png_get_text(data, "drawings-svg-sha256"), "abc123")
        self.assertEqual(drawings.png_get_text(data, "Software"), "test")
        self.assertIsNone(drawings.png_get_text(original, "drawings-svg-sha256"))

    def test_set_twice_replaces(self):
        data = drawings.png_set_text(make_png(), "drawings-svg-sha256", "one")
        data = drawings.png_set_text(data, "drawings-svg-sha256", "two")
        keys = [b.partition(b"\0")[0] for c, b in self.chunks(data) if c == b"tEXt"]
        self.assertEqual(keys.count(b"drawings-svg-sha256"), 1)
        self.assertEqual(drawings.png_get_text(data, "drawings-svg-sha256"), "two")

    def test_missing_iend_raises_even_after_the_key(self):
        data = make_png("abc")
        truncated = data[:data.rindex(b"IEND") - 4]
        self.assertEqual(drawings.png_get_text(data, drawings.PNG_FINGERPRINT_KEY), "abc")
        with self.assertRaisesRegex(drawings.DrawingsError, "no IEND"):
            drawings.png_get_text(truncated, drawings.PNG_FINGERPRINT_KEY)

    def test_not_a_png(self):
        with self.assertRaises(drawings.DrawingsError):
            drawings.png_get_text(b"GIF89a", "x")


# --------------------------------------------------------------------------
# check

class CheckTest(TempRepoCase):
    def stage(self, name, data):
        self.repo.write(name, data)
        self.repo.add(name)

    def fresh_png(self, svg_data):
        return make_png(drawings.fingerprint(svg_data))

    def test_each_missing_field_fails(self):
        for field in drawings.FIELDS:
            with self.subTest(field=field):
                svg = make_svg(without_field(field))
                self.stage("a.svg", svg)
                self.stage("a.png", self.fresh_png(svg))
                code, _, err = self.check()
                self.assertEqual(code, 1)
                self.assertIn("missing or empty: " + drawings.LABELS[field], err)
                self.assertIn("drawings.py fill", err)

    def test_self_closing_title_fails(self):
        svg = make_svg(without_field("title", "self-closing"))
        self.stage("a.svg", svg)
        self.stage("a.png", self.fresh_png(svg))
        code, _, err = self.check()
        self.assertEqual(code, 1)
        self.assertIn("title", err)

    def test_wrong_licence_url_fails(self):
        svg = make_svg(without_field("license")
                       + '\n        <cc:license rdf:resource="https://creativecommons.org/licenses/by/4.0/" />')
        self.stage("a.svg", svg)
        self.stage("a.png", self.fresh_png(svg))
        code, _, err = self.check()
        self.assertEqual(code, 1)
        self.assertIn("must be " + LICENSE, err)

    def test_padded_licence_url_fails(self):
        for padded in (" %s " % LICENSE, "\n   %s" % LICENSE):
            with self.subTest(padded=padded):
                svg = make_svg(without_field("license")
                               + '\n        <cc:license rdf:resource="%s" />' % padded)
                self.stage("a.svg", svg)
                self.stage("a.png", self.fresh_png(svg))
                code, _, err = self.check()
                self.assertEqual(code, 1)
                self.assertIn("must be " + LICENSE, err)

    def test_blank_licence_url_is_empty(self):
        svg = make_svg(without_field("license") + '\n        <cc:license rdf:resource="  " />')
        self.assertEqual(drawings.read_fields(svg)["license"], "")
        self.assertEqual(drawings.metadata_problems(svg), ["missing or empty: licence"])

    def test_missing_png_fails(self):
        self.stage("a.svg", make_svg(COMPLETE))
        code, _, err = self.check()
        self.assertEqual(code, 1)
        self.assertIn("a.png is missing", err)

    def test_stale_png_fails(self):
        self.stage("a.svg", make_svg(COMPLETE, width=3))
        self.stage("a.png", self.fresh_png(make_svg(COMPLETE, width=2)))
        code, _, err = self.check()
        self.assertEqual(code, 1)
        self.assertIn("different version", err)

    def test_fresh_png_passes(self):
        svg = make_svg(COMPLETE)
        self.stage("a.svg", svg)
        self.stage("a.png", self.fresh_png(svg))
        code, _, err = self.check()
        self.assertEqual(code, 0, err)

    def test_fresh_png_with_metadata_only_change_passes(self):
        self.stage("a.png", self.fresh_png(make_svg(EMPTY)))
        self.stage("a.svg", make_svg(COMPLETE))
        self.assertEqual(self.check()[0], 0)

    def test_kept_old_png_passes_when_drawing_unchanged(self):
        self.repo.write("a.svg", make_svg(EMPTY))
        self.repo.write("a.png", make_png())
        self.repo.commit("a.svg", "a.png")
        self.stage("a.svg", make_svg(COMPLETE))
        code, _, err = self.check()
        self.assertEqual(code, 0, err)

    def test_old_png_with_changed_drawing_fails(self):
        self.repo.write("a.svg", make_svg(EMPTY))
        self.repo.write("a.png", make_png())
        self.repo.commit("a.svg", "a.png")
        self.stage("a.svg", make_svg(COMPLETE, width=3))
        code, _, err = self.check()
        self.assertEqual(code, 1)
        self.assertIn("no fingerprint", err)

    def test_old_png_with_new_drawing_fails(self):
        self.stage("a.png", make_png())
        self.stage("a.svg", make_svg(COMPLETE))
        code, _, err = self.check()
        self.assertEqual(code, 1)
        self.assertIn("no fingerprint", err)

    def test_changed_unfingerprinted_png_fails_with_unchanged_drawing(self):
        self.repo.write("a.svg", make_svg(EMPTY))
        self.repo.write("a.png", make_png())
        self.repo.commit("a.svg", "a.png")
        other = make_png().replace(b"Software\0test", b"Software\0edit")
        self.stage("a.png", other)
        self.stage("a.svg", make_svg(COMPLETE))
        code, _, err = self.check()
        self.assertEqual(code, 1)
        self.assertIn("a.png has no fingerprint and is new or changed", err)

    def test_new_unfingerprinted_png_fails_with_unchanged_drawing(self):
        self.repo.write("a.svg", make_svg(EMPTY))
        self.repo.commit("a.svg")
        self.stage("a.png", make_png())
        self.stage("a.svg", make_svg(COMPLETE))
        code, _, err = self.check()
        self.assertEqual(code, 1)
        self.assertIn("a.png has no fingerprint and is new or changed", err)

    def test_png_without_iend_fails(self):
        svg = make_svg(COMPLETE)
        png = self.fresh_png(svg)
        self.stage("a.svg", svg)
        self.stage("a.png", png[:png.rindex(b"IEND") - 4])
        code, _, err = self.check()
        self.assertEqual(code, 1)
        self.assertIn("no IEND", err)

    def test_png_read_from_index_not_working_tree(self):
        svg = make_svg(COMPLETE, width=3)
        self.stage("a.svg", svg)
        self.stage("a.png", self.fresh_png(make_svg(COMPLETE, width=2)))
        self.repo.write("a.png", self.fresh_png(svg))  # fresh, but not staged
        self.assertEqual(self.check()[0], 1)
        self.repo.add("a.png")
        self.repo.write("a.png", make_png())            # stale, but not staged
        self.assertEqual(self.check()[0], 0)

    def test_svg_read_from_index_not_working_tree(self):
        svg = make_svg(COMPLETE)
        self.stage("a.svg", make_svg(EMPTY))
        self.stage("a.png", self.fresh_png(svg))
        self.repo.write("a.svg", svg)  # complete, but not staged
        self.assertEqual(self.check()[0], 1)

    def test_author_file_staged_refused_without_any_svg(self):
        self.repo.write("author.toml", AUTHOR)
        self.repo.git("add", "-f", "author.toml")
        code, _, err = self.check()
        self.assertEqual(code, 1)
        self.assertIn("author.toml is staged", err)

    def test_only_staged_svgs_examined(self):
        self.repo.write("broken.svg", make_svg(EMPTY))
        self.repo.commit("broken.svg")
        self.repo.write("broken.svg", make_svg(EMPTY, width=5))  # modified, not staged
        svg = make_svg(COMPLETE)
        self.stage("a.svg", svg)
        self.stage("a.png", self.fresh_png(svg))
        code, _, err = self.check()
        self.assertEqual(code, 0, err)
        self.assertNotIn("broken", err)

    def test_name_that_looks_like_an_index_stage(self):
        # ":1:x.svg" would be stage 1 of x.svg; the index is read at ":0:".
        svg = make_svg(COMPLETE)
        self.stage("1:x.svg", svg)
        self.stage("1:x.png", self.fresh_png(svg))
        code, _, err = self.check()
        self.assertEqual(code, 0, err)

    def test_renamed_svg_is_checked(self):
        self.repo.write("a.svg", make_svg(EMPTY))
        self.repo.commit("a.svg")
        self.repo.git("mv", "a.svg", "b.svg")
        code, _, err = self.check()
        self.assertEqual(code, 1)
        self.assertIn("b.svg: missing or empty", err)

    def test_explicit_file_checked_from_index(self):
        svg = make_svg(COMPLETE)
        self.repo.write("a.svg", svg)
        self.repo.write("a.png", self.fresh_png(svg))
        self.repo.commit("a.svg", "a.png")
        self.assertEqual(self.check(["a.svg"])[0], 0)
        self.assertEqual(self.check([])[0], 0)

    def test_explicit_non_svg_refused(self):
        self.stage("a.png", make_png())
        code, _, err = self.check(["a.png"])
        self.assertEqual(code, "error")
        self.assertIn("not an SVG: a.png", err)

    def test_suggested_commands_quote_file_names(self):
        self.stage("my boat.svg", make_svg(COMPLETE))
        code, _, err = self.check()
        self.assertEqual(code, 1)
        self.assertIn("python3 scripts/drawings.py export 'my boat.svg'", err)
        self.stage("my boat.svg", make_svg(EMPTY))
        code, _, err = self.check()
        self.assertEqual(code, 1)
        self.assertIn("fill --titles TITLES.toml 'my boat.svg'", err)
        # A pasted hint must not hold shell redirections such as <titles.toml>.
        hint = [l for l in err.splitlines() if "drawings.py fill" in l][0]
        self.assertNotRegex(hint, "[<>]")

    def test_shell_args(self):
        words = ["a b.svg", "-x.svg", "it's.svg", "plain.svg"]
        line = drawings.shell_args(words)
        self.assertEqual(shlex.split(line), ["a b.svg", "./-x.svg", "it's.svg", "plain.svg"])
        self.assertTrue(line.endswith(" plain.svg"))


# --------------------------------------------------------------------------
# pre-commit hook

FAKE_INKSCAPE = """#!{python}
import os, sys
args = sys.argv[1:]
with open(os.environ["FAKE_INKSCAPE_LOG"], "a") as log:
    log.write(" ".join(args) + "\\n")
if args == ["--version"]:
    print("Inkscape 1.2.2 (fake)")
    sys.exit(0)
out = [a.split("=", 1)[1] for a in args if a.startswith("--export-filename=")][0]
with open(out, "wb") as f:
    f.write(bytes.fromhex("{png}"))
"""


class HookTest(TempRepoCase):
    def setUp(self):
        super().setUp()
        shutil.copytree(SCRIPTS, self.repo.path / "scripts",
                        ignore=shutil.ignore_patterns("__pycache__"))
        self.repo.git("config", "core.hooksPath", "scripts/hooks")
        self.repo.git("add", "scripts")
        self.assertEqual(self.commit().returncode, 0)  # the hook passes with no SVG
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        self.log = self.tmp / "inkscape.log"
        fake = self.bin / "inkscape"
        fake.write_text(FAKE_INKSCAPE.format(python=sys.executable, png=make_png().hex()))
        fake.chmod(0o755)
        # No test may ask on a real terminal: by default the hook finds none.
        self.env = {"PATH": str(self.bin) + os.pathsep + os.environ["PATH"],
                    "FAKE_INKSCAPE_LOG": str(self.log),
                    drawings.TTY_ENV: str(self.tmp / "no-terminal")}

    def commit(self, env=None, *args):
        return self.repo.git("commit", "-q", "-m", "c", *args, check=False, env=env)

    def staged(self):
        return self.repo.git("diff", "--cached", "--name-only").stdout.split()

    def head(self, name):
        return drawings.head_blob(self.repo.path, name)

    def status(self):
        """Short status, without the untracked author file and fake tools."""
        out = self.repo.git("status", "--porcelain", "--untracked-files=no").stdout
        return out.splitlines()

    def manual_export(self, name):
        """drawings.py export, as run by hand (nothing staged)."""
        env = dict(os.environ, **self.env)
        subprocess.run([sys.executable, str(SCRIPTS / "drawings.py"), "export", name],
                       cwd=self.repo.path, env=env, check=True, capture_output=True)

    def assert_committed_png(self, png_name, svg):
        self.assertEqual(drawings.png_get_text(self.head(png_name),
                                               drawings.PNG_FINGERPRINT_KEY),
                         drawings.fingerprint(svg))

    def test_stale_png_exported_staged_and_committed(self):
        svg = make_svg(COMPLETE)
        self.repo.write("a.svg", svg)
        self.repo.add("a.svg")
        result = self.commit(self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Exported and staged 1 PNG(s)", result.stderr)
        self.assert_committed_png("a.png", svg)
        self.assertEqual(self.head("a.png"), self.repo.read("a.png"))
        self.assertIn("--export-dpi=300", self.log.read_text())
        self.assertIn("--export-area-page", self.log.read_text())
        self.assertEqual(self.status(), [])  # index and work tree match the commit

    def test_png_with_spaces_in_name_staged(self):
        svg = make_svg(COMPLETE)
        self.repo.write("my boat.svg", svg)
        self.repo.add("my boat.svg")
        result = self.commit(self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_committed_png("my boat.png", svg)

    def test_stages_exactly_the_drawings_png(self):
        # As a pathspec, "a[1].png" would match a1.png and not itself.
        self.repo.write("a1.png", make_png())
        svg = make_svg(COMPLETE)
        self.repo.write("a[1].svg", svg)
        self.repo.add("a[1].svg")
        result = self.commit(self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_committed_png("a[1].png", svg)
        self.assertIsNone(self.head("a1.png"))

    def test_commit_all_stages_into_the_commit(self):
        v0 = make_svg(COMPLETE)
        self.repo.write("a.svg", v0)
        self.repo.write("a.png", make_png(drawings.fingerprint(v0)))
        self.repo.commit("a.svg", "a.png")
        v1 = make_svg(COMPLETE, width=4)
        self.repo.write("a.svg", v1)                       # not staged: -a stages it
        result = self.commit(self.env, "-a")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.head("a.svg"), v1)
        self.assert_committed_png("a.png", v1)
        self.assertEqual(self.status(), [])

    def test_commit_with_paths_exports_then_asks_to_stage(self):
        v0 = make_svg(COMPLETE)
        self.repo.write("a.svg", v0)
        self.repo.write("a.png", make_png(drawings.fingerprint(v0)))
        self.repo.commit("a.svg", "a.png")
        v1 = make_svg(COMPLETE, width=4)
        self.repo.write("b.svg", make_svg(COMPLETE))        # staged, not named
        self.repo.add("b.svg")
        self.repo.write("a.svg", v1)
        result = self.commit(self.env, "--", "a.svg")      # temporary index
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("temporary index", result.stderr)
        self.assertIn("git --literal-pathspecs add -- a.png", result.stderr)
        self.assertEqual(drawings.png_get_text(self.repo.read("a.png"),
                                               drawings.PNG_FINGERPRINT_KEY),
                         drawings.fingerprint(v1))
        self.assertEqual(self.head("a.svg"), v0)           # nothing committed
        self.assertEqual(self.staged(), ["b.svg"])          # index untouched
        self.repo.add("a.svg", "a.png")
        result = self.commit(self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_committed_png("a.png", v1)
        self.assert_committed_png("b.png", make_svg(COMPLETE))

    def test_commit_with_paths_does_not_fill(self):
        self.repo.write("author.toml", AUTHOR)
        title_only = make_svg(TITLE)
        self.repo.write("a.svg", title_only)
        self.repo.commit("a.svg")
        self.repo.write("a.svg", make_svg(TITLE, width=4))
        result = self.commit(self.env, "--", "a.svg")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("missing or empty", result.stderr)
        self.assertIn("temporary index", result.stderr)
        self.assertEqual(self.repo.read("a.svg"), make_svg(TITLE, width=4))
        self.assertEqual(self.exports(), 0)

    def test_export_passes_inkscape_an_absolute_path(self):
        self.repo.write("-x.svg", make_svg(COMPLETE))
        saved_cwd = os.getcwd()
        saved_log = os.environ.get("FAKE_INKSCAPE_LOG")
        os.environ["FAKE_INKSCAPE_LOG"] = str(self.log)
        try:
            os.chdir(self.repo.path)
            drawings.export_png(Path("./-x.svg"), str(self.bin / "inkscape"))
        finally:
            os.chdir(saved_cwd)
            if saved_log is None:
                os.environ.pop("FAKE_INKSCAPE_LOG", None)
            else:
                os.environ["FAKE_INKSCAPE_LOG"] = saved_log
        svg_arg = self.log.read_text().split()[-1]
        self.assertTrue(Path(svg_arg).is_absolute(), svg_arg)
        self.assertEqual(Path(svg_arg).resolve(), (self.repo.path / "-x.svg").resolve())
        self.assertTrue((self.repo.path / "-x.png").is_file())

    def test_missing_author_file_stops_and_writes_nothing(self):
        svg = make_svg(TITLE)
        self.repo.write("a.svg", svg)
        self.repo.add("a.svg")
        result = self.commit(self.env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("missing or empty: date, creator, rights, licence", result.stderr)
        self.assertIn("author file not found", result.stderr)
        self.assertIn("Nothing was written or exported", result.stderr)
        self.assertEqual(self.repo.read("a.svg"), svg)
        self.assertFalse((self.repo.path / "a.png").exists())
        self.assertFalse(self.log.exists())

    def test_empty_fields_filled_from_author_file_and_staged(self):
        self.repo.write("author.toml", AUTHOR)
        svg = make_svg(TITLE)
        self.repo.write("a.svg", svg)
        self.repo.add("a.svg")
        result = self.commit(self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("a.svg: filled date, creator, rights, licence", result.stderr)
        committed = self.head("a.svg")
        values = drawings.read_fields(committed)
        self.assertEqual(values["creator"], "Ann Author")
        self.assertEqual(values["rights"], "Copyright Ann Author")
        self.assertEqual(values["license"], LICENSE)
        self.assertEqual(values["date"], THIS_YEAR)
        self.assertEqual(strip_metadata(committed), strip_metadata(svg))
        self.assertEqual(self.repo.read("a.svg"), committed)
        self.assert_committed_png("a.png", committed)
        self.assertEqual(self.status(), [])

    def test_wrong_licence_still_stops(self):
        self.repo.write("author.toml", AUTHOR)
        svg = make_svg(without_field("license") + '\n<cc:license rdf:resource="x" />')
        self.repo.write("a.svg", svg)
        self.repo.add("a.svg")
        result = self.commit(self.env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("licence is 'x'", result.stderr)
        self.assertEqual(self.repo.read("a.svg"), svg)
        self.assertEqual(self.exports(), 0)

    def test_partly_staged_drawing_with_empty_fields_stops(self):
        self.repo.write("author.toml", AUTHOR)
        self.repo.write("a.svg", make_svg(TITLE))
        self.repo.add("a.svg")
        unstaged = make_svg(TITLE, width=4)
        self.repo.write("a.svg", unstaged)
        result = self.commit(self.env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("stage the rest", result.stderr)
        self.assertIn("Nothing was filled or exported", result.stderr)
        self.assertEqual(self.repo.read("a.svg"), unstaged)
        self.assertEqual(drawings.index_blob(self.repo.path, "a.svg"), make_svg(TITLE))
        self.assertEqual(self.exports(), 0)

    def test_no_terminal_for_title_stops_and_writes_nothing(self):
        self.repo.write("author.toml", AUTHOR)
        svg = make_svg(EMPTY)
        self.repo.write("a.svg", svg)
        self.repo.add("a.svg")
        result = self.commit(self.env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no terminal", result.stderr)
        self.assertIn("drawings.py fill --titles TITLES.toml a.svg", result.stderr)
        self.assertEqual(self.repo.read("a.svg"), svg)
        self.assertEqual(drawings.index_blob(self.repo.path, "a.svg"), svg)
        self.assertEqual(self.exports(), 0)

    def commit_on_terminal(self, answers):
        """Commit with a pseudo-terminal as the hook's terminal, the answers
        already typed. Returns (result, what the hook wrote to it)."""
        master, slave = pty.openpty()
        try:
            os.write(master, answers)
            env = dict(self.env, **{drawings.TTY_ENV: os.ttyname(slave)})
            full_env = dict(os.environ, **env)
            result = subprocess.run(["git", "commit", "-q", "-m", "c"], cwd=self.repo.path,
                                    capture_output=True, text=True, env=full_env,
                                    timeout=60)
            shown = b""
            while select.select([master], [], [], 0)[0]:
                try:
                    chunk = os.read(master, 4096)
                except OSError:
                    break
                if not chunk:
                    break
                shown += chunk
        finally:
            os.close(master)
            os.close(slave)
        return result, shown.decode("utf-8", "replace")

    def test_title_asked_on_terminal(self):
        self.repo.write("author.toml", AUTHOR)
        self.repo.write("a.svg", make_svg(EMPTY))
        self.repo.write("b c.svg", make_svg(EMPTY, width=3))
        self.repo.add("a.svg", "b c.svg")
        result, shown = self.commit_on_terminal(b"A boat\nThe <other> boat\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Title for a.svg (empty to stop the commit): ", shown)
        self.assertIn("Title for b c.svg", shown)
        self.assertEqual(drawings.read_fields(self.head("a.svg"))["title"], "A boat")
        self.assertEqual(drawings.read_fields(self.head("b c.svg"))["title"],
                         "The <other> boat")
        self.assertEqual(drawings.metadata_problems(self.head("b c.svg")), [])
        self.assertEqual(self.status(), [])

    def test_empty_title_answer_stops_and_writes_nothing(self):
        self.repo.write("author.toml", AUTHOR)
        self.repo.write("a.svg", make_svg(EMPTY))
        self.repo.write("b.svg", make_svg(EMPTY, width=3))
        self.repo.add("a.svg", "b.svg")
        result, _ = self.commit_on_terminal(b"A boat\n\n")   # b.svg: empty
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no title was given for b.svg", result.stderr)
        self.assertIn("Nothing was written", result.stderr)
        self.assertEqual(self.repo.read("a.svg"), make_svg(EMPTY))
        self.assertEqual(drawings.index_blob(self.repo.path, "a.svg"), make_svg(EMPTY))
        self.assertEqual(self.exports(), 0)

    def test_title_with_control_character_stops(self):
        self.repo.write("author.toml", AUTHOR)
        self.repo.write("a.svg", make_svg(EMPTY))
        self.repo.add("a.svg")
        result, _ = self.commit_on_terminal(b"A \x01boat\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("control character", result.stderr)
        self.assertEqual(self.repo.read("a.svg"), make_svg(EMPTY))

    def test_drawing_saved_during_title_prompt_stops(self):
        self.repo.write("author.toml", AUTHOR)
        svg = make_svg(EMPTY)
        self.repo.write("a.svg", svg)
        self.repo.add("a.svg")
        saved = make_svg(EMPTY, width=7)
        master, slave = pty.openpty()
        try:
            env = dict(os.environ, **dict(self.env, **{drawings.TTY_ENV: os.ttyname(slave)}))
            proc = subprocess.Popen(["git", "commit", "-q", "-m", "c"], cwd=self.repo.path,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    text=True, env=env)
            shown = b""
            while b"Title for a.svg" not in shown:
                self.assertTrue(select.select([master], [], [], 30)[0], "no prompt")
                shown += os.read(master, 4096)
            self.repo.write("a.svg", saved)                # Inkscape saves meanwhile
            os.write(master, b"A boat\n")
            _, err = proc.communicate(timeout=60)
        finally:
            os.close(master)
            os.close(slave)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("a.svg changed while waiting for the title", err)
        self.assertEqual(self.repo.read("a.svg"), saved)
        self.assertEqual(drawings.index_blob(self.repo.path, "a.svg"), svg)
        self.assertIsNone(self.head("a.svg"))
        self.assertEqual(self.exports(), 0)

    def bare_path(self):
        bare = self.tmp / "bare"
        bare.mkdir()
        (bare / "python3").symlink_to(sys.executable)
        (bare / "git").symlink_to(shutil.which("git"))
        return str(bare)

    def test_missing_inkscape_stops_before_filling(self):
        self.repo.write("author.toml", AUTHOR)
        svg = make_svg(TITLE)
        self.repo.write("a.svg", svg)
        self.repo.add("a.svg")
        result = self.commit({"PATH": self.bare_path()})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Inkscape was not found", result.stderr)
        self.assertIn("Nothing was written or exported", result.stderr)
        self.assertEqual(self.repo.read("a.svg"), svg)
        self.assertEqual(drawings.index_blob(self.repo.path, "a.svg"), svg)

    def test_unstaged_png_stops_before_filling(self):
        self.repo.write("author.toml", AUTHOR)
        svg = make_svg(TITLE)
        self.repo.write("a.svg", svg)
        self.repo.add("a.svg")
        self.repo.write("a.png", make_png())               # untracked, no fingerprint
        result = self.commit(self.env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("an export would overwrite them:\n  a.png", result.stderr)
        self.assertIn("Nothing was written or exported", result.stderr)
        self.assertEqual(self.repo.read("a.svg"), svg)
        self.assertEqual(drawings.index_blob(self.repo.path, "a.svg"), svg)

    def test_partly_staged_other_drawing_stops_before_filling(self):
        self.repo.write("author.toml", AUTHOR)
        svg = make_svg(TITLE)
        self.repo.write("a.svg", svg)
        self.repo.write("b.svg", make_svg(COMPLETE, width=5))
        self.repo.add("a.svg", "b.svg")
        self.repo.write("b.svg", make_svg(COMPLETE, width=6))   # b partly staged
        result = self.commit(self.env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("stage the rest", result.stderr)
        self.assertEqual(self.repo.read("a.svg"), svg)
        self.assertEqual(drawings.index_blob(self.repo.path, "a.svg"), svg)
        self.assertEqual(self.exports(), 0)

    def test_failed_export_puts_the_filled_drawing_back(self):
        self.repo.write("author.toml", AUTHOR)
        svg = make_svg(TITLE)
        self.repo.write("a.svg", svg)
        self.repo.add("a.svg")
        fake = self.bin / "inkscape"
        fake.write_text(fake.read_text() + "\nsys.exit(3)\n")  # every export fails
        result = self.commit(self.env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("could not export", result.stderr)
        self.assertIn("put back as they were", result.stderr)
        self.assertEqual(self.repo.read("a.svg"), svg)
        self.assertEqual(drawings.index_blob(self.repo.path, "a.svg"), svg)

    def test_failed_second_write_puts_the_first_back(self):
        self.repo.write("author.toml", AUTHOR)
        a, b = make_svg(TITLE), make_svg(TITLE, width=3)
        self.repo.write("a.svg", a)
        self.repo.write("b.svg", b)
        self.repo.add("a.svg", "b.svg")
        real_write = drawings.write_file
        calls = []

        def second_fails(path, rel, new):
            calls.append(rel)
            if len(calls) == 2:
                raise drawings.DrawingsError("cannot write %s: disk full" % rel)
            real_write(path, rel, new)

        author = drawings.load_author(self.repo.path)
        plans = [("a.svg", ["date", "creator", "rights", "license"]),
                 ("b.svg", ["date", "creator", "rights", "license"])]
        with unittest.mock.patch.object(drawings, "write_file", second_fails):
            reason, originals = drawings.fill_staged(self.repo.path, plans, author)
        self.assertIn("disk full", reason)
        self.assertIn("put back as they were", reason)
        self.assertEqual(originals, [])
        self.assertEqual(self.repo.read("a.svg"), a)
        self.assertEqual(self.repo.read("b.svg"), b)
        self.assertEqual(drawings.index_blob(self.repo.path, "a.svg"), a)

    def test_missing_inkscape_fails_with_instructions(self):
        bare = self.tmp / "bare"
        bare.mkdir()
        (bare / "python3").symlink_to(sys.executable)
        (bare / "git").symlink_to(shutil.which("git"))
        self.repo.write("a.svg", make_svg(COMPLETE))
        self.repo.add("a.svg")
        result = self.commit({"PATH": str(bare)})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Inkscape was not found", result.stderr)
        self.assertIn("Install Inkscape 1.x", result.stderr)
        self.assertIn("drawings.py export NAME.svg", result.stderr)
        self.assertFalse((self.repo.path / "a.png").exists())

    def test_old_inkscape_fails_with_instructions(self):
        (self.bin / "inkscape").write_text(
            "#!/bin/sh\necho 'Inkscape 0.92.5 (2060ec1f9f, 2020-04-08)'\n")
        self.repo.write("a.svg", make_svg(COMPLETE))
        self.repo.add("a.svg")
        result = self.commit(self.env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not Inkscape 1.x", result.stderr)

    def test_unstaged_png_changes_not_overwritten(self):
        old_png = make_png()
        self.repo.write("a.svg", make_svg(COMPLETE))
        self.repo.write("a.png", old_png)
        self.repo.commit("a.svg", "a.png")
        edited = old_png.replace(b"Software\0test", b"Software\0mine")
        self.repo.write("a.png", edited)                  # unstaged PNG edit
        self.repo.write("a.svg", make_svg(COMPLETE, width=4))
        self.repo.add("a.svg")                             # the drawing changed
        result = self.commit(self.env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("changes that are not staged, and an export would overwrite",
                      result.stderr)
        self.assertIn("Nothing was exported", result.stderr)
        self.assertEqual(self.repo.read("a.png"), edited)
        self.assertFalse(self.log.exists())

    def test_untracked_png_not_overwritten(self):
        self.repo.write("a.png", make_png())
        self.repo.write("a.svg", make_svg(COMPLETE))
        self.repo.add("a.svg")
        result = self.commit(self.env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("an export would overwrite them:\n  a.png", result.stderr)
        self.assertEqual(self.repo.read("a.png"), make_png())
        self.assertFalse(self.log.exists())

    def test_exported_but_unstaged_png_is_staged_without_export(self):
        svg = make_svg(COMPLETE)
        self.repo.write("a.svg", svg)
        self.manual_export("a.svg")                               # not staged
        exported = self.repo.read("a.png")
        self.repo.add("a.svg")
        result = self.commit(self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.head("a.png"), exported)
        self.assertEqual(self.exports(), 1)                       # the manual one only

    def exports(self):
        return self.log.read_text().count("--export-filename") if self.log.exists() else 0

    def test_earlier_export_not_staged_is_replaced(self):
        self.repo.write("a.svg", make_svg(COMPLETE))
        self.manual_export("a.svg")                              # earlier export
        svg = make_svg(COMPLETE, width=4)                        # drawing edited again
        self.repo.write("a.svg", svg)
        self.repo.add("a.svg")
        result = self.commit(self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("changes that are not staged", result.stderr)
        self.assertIn("held an earlier export that was not staged; it was replaced:\n  a.png",
                      result.stderr)
        self.assertEqual(self.exports(), 2)
        self.assert_committed_png("a.png", svg)

    def test_earlier_export_of_committed_png_is_replaced(self):
        v0 = make_svg(COMPLETE)
        self.repo.write("a.svg", v0)
        self.repo.write("a.png", make_png(drawings.fingerprint(v0)))
        self.repo.commit("a.svg", "a.png")
        self.repo.write("a.svg", make_svg(COMPLETE, width=3))
        self.manual_export("a.svg")                              # earlier export
        v2 = make_svg(COMPLETE, width=4)
        self.repo.write("a.svg", v2)
        self.repo.add("a.svg")
        result = self.commit(self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.exports(), 2)
        self.assert_committed_png("a.png", v2)

    def test_png_with_another_drawings_fingerprint_not_overwritten(self):
        b = make_svg(COMPLETE, width=5)
        self.repo.write("b.svg", b)
        self.repo.write("b.png", make_png(drawings.fingerprint(b)))
        self.repo.commit("b.svg", "b.png")
        self.repo.write("a.png", self.repo.read("b.png"))      # copied, untracked
        self.repo.write("a.svg", make_svg(COMPLETE))
        self.repo.add("a.svg")
        result = self.commit(self.env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("an export would overwrite them:\n  a.png", result.stderr)
        self.assertIn("b.svg", result.stderr)
        self.assertEqual(self.repo.read("a.png"), self.repo.read("b.png"))
        self.assertEqual(self.exports(), 0)

    def test_png_with_malformed_fingerprint_not_overwritten(self):
        mine = make_png("not a sha256")
        self.repo.write("a.png", mine)
        self.repo.write("a.svg", make_svg(COMPLETE))
        self.repo.add("a.svg")
        result = self.commit(self.env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("an export would overwrite them:\n  a.png", result.stderr)
        self.assertEqual(self.repo.read("a.png"), mine)
        self.assertEqual(self.exports(), 0)

    def earlier_export_beside(self, *other_files):
        """Commit other_files (name -> bytes, unchecked), leave an earlier
        export of a.svg unstaged, stage a changed a.svg and commit."""
        for name, data in other_files:
            (self.repo.path / os.fsdecode(name)).write_bytes(data)
            self.repo.git("add", "--", os.fsdecode(name))
        self.repo.git("commit", "-q", "--no-verify", "-m", "others")
        self.repo.write("a.svg", make_svg(COMPLETE))
        self.manual_export("a.svg")                               # earlier export
        svg = make_svg(COMPLETE, width=4)
        self.repo.write("a.svg", svg)
        self.repo.add("a.svg")
        result = self.commit(self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertIn("held an earlier export that was not staged", result.stderr)
        self.assert_committed_png("a.png", svg)

    def test_unreadable_other_drawing_is_skipped(self):
        # Another tracked drawing whose markup cannot be scanned (here a tag
        # name that is not UTF-8) cannot match a fingerprint, so the lookup
        # skips it.
        self.earlier_export_beside((b"b.svg", b"<svg><\xff>"))

    def test_tracked_file_name_not_utf8_is_handled(self):
        self.earlier_export_beside((b"b\xff.svg", make_svg(COMPLETE, width=5)),
                                   (b"c\xff.txt", b"x"))

    def test_staged_file_name_not_utf8_does_not_block(self):
        svg = make_svg(COMPLETE)
        self.repo.write("a.svg", svg)
        self.repo.write("a.png", make_png(drawings.fingerprint(svg)))
        (self.repo.path / os.fsdecode(b"\xff.txt")).write_bytes(b"x")
        self.repo.git("add", "--", "a.svg", "a.png", os.fsdecode(b"\xff.txt"))
        result = self.commit(self.env)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_staged_drawing_name_not_utf8_is_reported(self):
        name = os.fsdecode(b"\xff.svg")
        (self.repo.path / name).write_bytes(make_svg(EMPTY))
        self.repo.git("add", "--", name)
        result = self.commit(self.env)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("Traceback", result.stderr)
        self.assertIn("missing or empty", result.stderr)

    def crlf_round_trip(self, fill=False):
        """a.svg with CRLF on disk, LF in the index: the hook exports (and,
        with fill, fills the metadata), stages and passes."""
        svg = make_svg(TITLE if fill else COMPLETE)
        if fill:
            self.repo.write("author.toml", AUTHOR)
        self.repo.write("a.svg", svg.replace(b"\n", b"\r\n"))
        self.repo.add("a.svg")
        self.assertEqual(drawings.index_blob(self.repo.path, "a.svg"), svg)
        result = self.commit(self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("differ between the working tree and the index", result.stderr)
        committed = self.head("a.svg")
        self.assertNotIn(b"\r\n", committed)
        self.assertEqual(drawings.metadata_problems(committed), [])
        self.assert_committed_png("a.png", committed)
        self.assertEqual(self.status(), [])

    def test_autocrlf_drawing_filled_and_exported(self):
        self.repo.git("config", "core.autocrlf", "true")
        self.crlf_round_trip(fill=True)

    def test_autocrlf_drawing_passes_after_export(self):
        self.repo.git("config", "core.autocrlf", "true")
        self.crlf_round_trip()

    def test_eol_crlf_attribute_drawing_passes_after_export(self):
        self.repo.write(".gitattributes", "*.svg text eol=crlf\n")
        self.repo.commit(".gitattributes")
        self.crlf_round_trip()

    def test_manual_export_under_autocrlf_is_fresh(self):
        self.repo.git("config", "core.autocrlf", "true")
        self.repo.write("a.svg", make_svg(COMPLETE).replace(b"\n", b"\r\n"))
        env = dict(os.environ, **self.env)
        subprocess.run([sys.executable, str(SCRIPTS / "drawings.py"), "export", "a.svg"],
                       cwd=self.repo.path, env=env, check=True, capture_output=True)
        self.repo.add("a.svg", "a.png")
        self.assertEqual(self.commit(self.env).returncode, 0)

    def test_crlf_partial_staging_still_stops(self):
        self.repo.git("config", "core.autocrlf", "true")
        self.repo.write("a.svg", make_svg(COMPLETE).replace(b"\n", b"\r\n"))
        self.repo.add("a.svg")
        self.repo.write("a.svg", make_svg(COMPLETE, width=4).replace(b"\n", b"\r\n"))
        result = self.commit(self.env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("stage the rest", result.stderr)
        self.assertFalse((self.repo.path / "a.png").exists())

    def committed_with_png(self):
        v0 = make_svg(COMPLETE)
        self.repo.write("a.svg", v0)
        self.repo.write("a.png", make_png(drawings.fingerprint(v0)))
        self.repo.commit("a.svg", "a.png")
        return v0, make_png(drawings.fingerprint(v0)).replace(b"Software\0test",
                                                              b"Software\0mine")

    def test_staged_png_edit_stops_without_export(self):
        _, edited = self.committed_with_png()
        self.repo.write("a.png", edited)
        self.repo.write("a.svg", make_svg(COMPLETE, width=4))
        self.repo.add("a.png", "a.svg")                    # the hand edit is staged
        result = self.commit(self.env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("staged changes", result.stderr)
        self.assertIn("restore --staged --worktree -- a.png", result.stderr)
        self.assertEqual(self.repo.read("a.png"), edited)  # not exported over
        self.assertEqual(drawings.index_blob(self.repo.path, "a.png"), edited)
        self.assertEqual(self.exports(), 0)

    def test_staged_png_edit_stops_check_export_too(self):
        _, edited = self.committed_with_png()
        self.repo.write("a.png", edited)
        self.repo.write("a.svg", make_svg(COMPLETE, width=4))
        self.repo.add("a.png", "a.svg")
        with unittest.mock.patch.dict(os.environ, self.env):
            code, _, err = self.check(export=True)
        self.assertEqual(code, 1)
        self.assertIn("staged changes", err)
        self.assertEqual(self.repo.read("a.png"), edited)
        self.assertEqual(self.exports(), 0)

    def test_commit_all_keeps_an_unstaged_png_edit(self):
        # Under -a the edit exists only on disk and in git's temporary index,
        # which git drops when the commit stops: exporting over it loses it.
        _, edited = self.committed_with_png()
        self.repo.write("a.png", edited)
        self.repo.write("a.svg", make_svg(COMPLETE, width=4))
        result = self.commit(self.env, "-a")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("staged changes", result.stderr)
        self.assertEqual(self.repo.read("a.png"), edited)
        self.assertEqual(self.exports(), 0)

    def test_ready_png_not_staged_over_a_staged_edit(self):
        _, edited = self.committed_with_png()
        self.repo.write("a.png", edited)
        self.repo.add("a.png")                             # hand edit, staged
        v1 = make_svg(COMPLETE, width=4)
        self.repo.write("a.svg", v1)
        self.repo.add("a.svg")
        ready = make_png(drawings.fingerprint(v1))
        self.repo.write("a.png", ready)                    # an export, not staged
        result = self.commit(self.env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("staged changes", result.stderr)
        self.assertEqual(drawings.index_blob(self.repo.path, "a.png"), edited)
        self.assertEqual(self.repo.read("a.png"), ready)
        self.assertEqual(self.head("a.svg"), make_svg(COMPLETE))

    def test_other_drawing_saved_during_title_prompt_not_exported(self):
        # b.svg needs only an export; saving it while a.svg's title is asked
        # must not commit a PNG of the unstaged version under b's staged
        # fingerprint.
        self.repo.write("author.toml", AUTHOR)
        a = make_svg(EMPTY)
        b = make_svg(COMPLETE, width=5)
        self.repo.write("a.svg", a)
        self.repo.write("b.svg", b)
        self.repo.add("a.svg", "b.svg")
        saved = make_svg(COMPLETE, width=8)
        master, slave = pty.openpty()
        try:
            env = dict(os.environ, **dict(self.env, **{drawings.TTY_ENV: os.ttyname(slave)}))
            proc = subprocess.Popen(["git", "commit", "-q", "-m", "c"], cwd=self.repo.path,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    text=True, env=env)
            shown = b""
            while b"Title for a.svg" not in shown:
                self.assertTrue(select.select([master], [], [], 30)[0], "no prompt")
                shown += os.read(master, 4096)
            self.repo.write("b.svg", saved)                # Inkscape saves b meanwhile
            os.write(master, b"A boat\n")
            _, err = proc.communicate(timeout=60)
        finally:
            os.close(master)
            os.close(slave)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("b.svg differs from its staged copy", err)
        self.assertIsNone(self.head("b.png"))
        self.assertIsNone(self.head("b.svg"))
        self.assertEqual(self.repo.read("b.svg"), saved)
        self.assertEqual(self.repo.read("a.svg"), a)       # the fill was put back
        self.assertEqual(drawings.index_blob(self.repo.path, "a.svg"), a)

    def test_save_during_export_not_undone(self):
        # The export stops because the drawing changed under it; putting the
        # pre-fill bytes back would throw that save away.
        self.repo.write("author.toml", AUTHOR)
        svg = make_svg(TITLE)
        self.repo.write("a.svg", svg)
        self.repo.add("a.svg")
        fake = self.bin / "inkscape"
        fake.write_text(fake.read_text() + textwrap.dedent("""
            svg = [a for a in args if a.endswith(".svg")][0]
            with open(svg, "ab") as f:
                f.write(b"<!-- saved in Inkscape -->\\n")
            """))
        result = self.commit(self.env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("changed during the export", result.stderr)
        self.assertIn("saved again after the hook filled them", result.stderr)
        on_disk = self.repo.read("a.svg")
        self.assertTrue(on_disk.endswith(b"<!-- saved in Inkscape -->\n"))
        self.assertEqual(drawings.metadata_problems(on_disk), [])   # the filled save
        self.assertIsNone(self.head("a.svg"))

    def test_ignored_png_stops_before_filling(self):
        self.repo.write("author.toml", AUTHOR)
        svg = make_svg(TITLE)
        self.repo.write("a.svg", svg)
        self.repo.add("a.svg")
        exclude = self.repo.path / ".git" / "info" / "exclude"
        exclude.write_text(exclude.read_text() + "a.png\n")
        result = self.commit(self.env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("match an ignore rule", result.stderr)
        self.assertIn("a.png (.git/info/exclude:", result.stderr)
        self.assertEqual(self.repo.read("a.svg"), svg)
        self.assertEqual(drawings.index_blob(self.repo.path, "a.svg"), svg)
        self.assertEqual(self.exports(), 0)

    def test_failed_png_stage_puts_the_filled_drawing_back(self):
        self.repo.write("author.toml", AUTHOR)
        svg = make_svg(TITLE)
        self.repo.write("a.svg", svg)
        self.repo.add("a.svg")
        real_stage = drawings.stage

        def png_stage_fails(root, paths):
            if any(p.endswith(".png") for p in paths):
                raise drawings.DrawingsError("git add -- a.png failed: refused")
            real_stage(root, paths)

        with unittest.mock.patch.dict(os.environ, self.env), \
                unittest.mock.patch.object(drawings, "stage", png_stage_fails):
            code, _, err = run_quiet(drawings.check, [], False,
                                     cwd=str(self.repo.path), fix=True)
        self.assertEqual(code, "error")                 # main() reports it, exit 1
        self.assertIn("git add -- a.png failed", err)
        self.assertIn("The exported PNGs are on disk, not staged:\n  a.png", err)
        self.assertIn("put back as they were", err)
        self.assertEqual(self.repo.read("a.svg"), svg)
        self.assertEqual(drawings.index_blob(self.repo.path, "a.svg"), svg)

    def test_png_staged_by_an_abandoned_commit_is_replaced(self):
        # The hook stages a PNG, then the commit is abandoned (here the
        # editor fails). That PNG is the hook's own export, not a user's edit:
        # after the drawing changes again, the next commit replaces it.
        v0, _ = self.committed_with_png()
        self.repo.write("a.svg", make_svg(COMPLETE, width=4))
        self.repo.add("a.svg")
        env = dict(self.env, GIT_EDITOR="false")
        abandoned = self.repo.git("commit", "-q", check=False, env=env)
        self.assertNotEqual(abandoned.returncode, 0)
        self.assertIsNotNone(drawings.index_blob(self.repo.path, "a.png"))
        self.assertNotEqual(drawings.index_blob(self.repo.path, "a.png"), self.head("a.png"))
        v2 = make_svg(COMPLETE, width=6)
        self.repo.write("a.svg", v2)
        self.repo.add("a.svg")
        result = self.commit(self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_committed_png("a.png", v2)

    def test_failed_png_write_leaves_the_old_png(self):
        old = make_png("0" * 64)
        self.repo.write("a.png", old)
        self.repo.write("a.svg", make_svg(COMPLETE))
        real_write = Path.write_bytes

        def half_then_fail(path, data):
            real_write(path, data[:len(data) // 2])
            raise OSError(28, "No space left on device")

        with unittest.mock.patch.dict(os.environ, {"FAKE_INKSCAPE_LOG": str(self.log)}), \
                unittest.mock.patch.object(Path, "write_bytes", half_then_fail):
            with self.assertRaisesRegex(drawings.DrawingsError, "cannot write"):
                drawings.export_png(self.repo.path / "a.svg", str(self.bin / "inkscape"))
        self.assertEqual(self.repo.read("a.png"), old)
        self.assertEqual([n for n in os.listdir(self.repo.path) if "a.png" in n], ["a.png"])

    def test_symlinked_png_not_overwritten(self):
        target = self.tmp / "elsewhere.png"
        other = make_png("0" * 64)
        target.write_bytes(other)
        (self.repo.path / "a.png").symlink_to(target)
        self.repo.write("a.svg", make_svg(COMPLETE))
        self.repo.add("a.svg")
        result = self.commit(self.env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("an export would overwrite them:\n  a.png", result.stderr)
        self.assertEqual(target.read_bytes(), other)
        self.assertEqual(self.exports(), 0)

    def test_partial_staging_stops_without_export(self):
        self.repo.write("a.svg", make_svg(COMPLETE))
        self.repo.add("a.svg")
        self.repo.write("a.svg", make_svg(COMPLETE, width=4))
        result = self.commit(self.env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("stage the rest", result.stderr)
        self.assertFalse((self.repo.path / "a.png").exists())
        self.assertFalse(self.log.exists())

    def test_author_file_refused(self):
        self.repo.write("author.toml", AUTHOR)
        self.repo.git("add", "-f", "author.toml")
        result = self.commit(self.env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("author.toml is staged", result.stderr)


class InstallHooksTest(TempRepoCase):
    def run_install(self, env=None):
        shutil.copytree(SCRIPTS, self.repo.path / "scripts", dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("__pycache__"))
        return subprocess.run(["sh", "scripts/install_hooks.sh"], cwd=self.repo.path,
                              capture_output=True, text=True,
                              env=dict(os.environ, **(env or {})))

    def global_hooks_path(self, value):
        path = self.tmp / "global.gitconfig"
        path.write_text("[core]\n\thooksPath = %s\n" % value)
        return {"GIT_CONFIG_GLOBAL": str(path)}

    def test_sets_hooks_path(self):
        result = self.run_install()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.repo.git("config", "core.hooksPath").stdout.strip(),
                         "scripts/hooks")
        self.assertEqual(self.run_install().returncode, 0)  # idempotent

    def git_dir_hook(self, name, executable=True):
        hooks = Path(self.repo.git("rev-parse", "--absolute-git-dir").stdout.strip()) / "hooks"
        hooks.mkdir(exist_ok=True)
        hook = hooks / name
        hook.write_text("#!/bin/sh\nexit 0\n")
        hook.chmod(0o755 if executable else 0o644)
        return hook

    def test_refuses_when_git_dir_holds_an_active_hook(self):
        self.git_dir_hook("pre-push")
        result = self.run_install()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("pre-push", result.stderr)
        self.assertIn("would stop running", result.stderr)
        self.assertEqual(self.repo.git("config", "core.hooksPath", check=False).stdout, "")

    def test_samples_and_non_executable_files_are_not_active_hooks(self):
        self.git_dir_hook("pre-commit.sample")
        self.git_dir_hook("post-commit", executable=False)
        result = self.run_install()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_already_installed_ignores_git_dir_hooks(self):
        self.repo.git("config", "core.hooksPath", "scripts/hooks")
        self.git_dir_hook("pre-push")
        result = self.run_install()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_refuses_other_hooks_path(self):
        self.repo.git("config", "core.hooksPath", "elsewhere")
        result = self.run_install()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("elsewhere", result.stderr)
        self.assertEqual(self.repo.git("config", "core.hooksPath").stdout.strip(), "elsewhere")

    def test_local_refusal_names_local_unset(self):
        self.repo.git("config", "core.hooksPath", "elsewhere")
        result = self.run_install()
        self.assertIn("in the local git config", result.stderr)
        self.assertIn("git config --local --unset core.hooksPath", result.stderr)

    def test_refuses_global_hooks_path_with_scope_advice(self):
        env = self.global_hooks_path("/somewhere/hooks")
        result = self.run_install(env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("'/somewhere/hooks' in the global git config", result.stderr)
        self.assertIn("run: git config core.hooksPath scripts/hooks", result.stderr)
        self.assertNotIn("--unset", result.stderr)
        self.assertEqual(self.repo.git("config", "--local", "core.hooksPath",
                                       check=False).stdout.strip(), "")

    def test_git_config_failure_changes_nothing(self):
        # A git whose "config --show-scope" fails as git before 2.26 does.
        bin_dir = self.tmp / "oldgit"
        bin_dir.mkdir()
        fake = bin_dir / "git"
        fake.write_text('#!/bin/sh\nfor a in "$@"; do\n'
                        '  [ "$a" = --show-scope ] && { echo "error: unknown option" >&2; exit 129; }\n'
                        'done\nexec %s "$@"\n' % shutil.which("git"))
        fake.chmod(0o755)
        self.repo.git("config", "core.hooksPath", "elsewhere")
        result = self.run_install({"PATH": str(bin_dir) + os.pathsep + os.environ["PATH"]})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("exited with 129", result.stderr)
        self.assertEqual(self.repo.git("config", "core.hooksPath").stdout.strip(), "elsewhere")

    def test_local_value_over_global_is_accepted(self):
        env = self.global_hooks_path("/somewhere/hooks")
        self.repo.git("config", "core.hooksPath", "scripts/hooks")
        result = self.run_install(env)
        self.assertEqual(result.returncode, 0, result.stderr)


# --------------------------------------------------------------------------
# export with the real Inkscape (headless)

def _inkscape_1x():
    try:
        drawings.find_inkscape()
        return True
    except drawings.DrawingsError:
        return False


@unittest.skipUnless(_inkscape_1x(), "Inkscape 1.x is not installed")
class ExportTest(TempRepoCase):
    def png_width(self, data):
        return struct.unpack(">I", data[16:20])[0]

    def test_export_at_300_dpi_with_fingerprint(self):
        svg = make_svg(COMPLETE)
        path = self.repo.write("a.svg", svg)
        code, _, err = run_quiet(drawings.export, ["a.svg"], cwd=str(self.repo.path))
        self.assertEqual(code, 0, err)
        png = self.repo.read("a.png")
        self.assertEqual(self.png_width(png), round(10 / 25.4 * 300))  # 10 mm page
        self.assertEqual(drawings.png_get_text(png, drawings.PNG_FINGERPRINT_KEY),
                         drawings.fingerprint(svg))
        self.assertEqual(path.read_bytes(), svg)  # the export left the SVG alone

    def test_stored_export_filename_ignored(self):
        svg = make_svg(COMPLETE).replace(
            b'id="svg8"', b'id="svg8"\n   inkscape:export-filename="pic.png"\n'
            b'   xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"')
        self.repo.write("pic_wide.svg", svg)
        code, _, err = run_quiet(drawings.export, ["pic_wide.svg"], cwd=str(self.repo.path))
        self.assertEqual(code, 0, err)
        self.assertTrue((self.repo.path / "pic_wide.png").is_file())
        self.assertFalse((self.repo.path / "pic.png").exists())


if __name__ == "__main__":
    unittest.main()
