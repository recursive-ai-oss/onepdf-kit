"""Cases of suite `pdfa`, part two: checks, prepare, XMP, profile names and the no-content-dropped rule (docs/suite-pdfa.md)."""

from __future__ import annotations

import zlib

from . import pdfa_defects as D
from .pdfa_cases import PROV, SPEC, fl, mk, opts, out, save
from .pdfa_common import B, DATA, icc_rgb, xmp_packet

CLEAN_REFS = ["ISO 19005-2:2011 6 (requirements)"]
CHK = lambda **kw: {"do": "check", "options": opts(**kw)}  # noqa: E731
PREP = lambda **kw: {"do": "prepare", "options": opts(**kw)}  # noqa: E731
CONTENT_PAGE = {"unknown-operator", "q-nesting", "cmyk-without-intent", "inline-lzw"}


def claimed(font="tt", part=2, conf="B", **kw):
    b = B(font, **kw)
    b.pdfa_claim(part, conf)
    return b


def cases() -> list:
    C = []
    add = C.append

    # -- check: a clean file, every kind of defect, the agreement with the save ------------------------------------
    add(mk("check/clean/part2-b", claimed().finish(), [CHK()],
           {"input_verapdf": {"flavour": "2b", "compliant": True}, "reports": {"0": {"violations": {"empty": True}}}},
           ["pdfa.check"], CLEAN_REFS))
    for part, conf in ((2, "U"), (3, "B"), (3, "U")):
        b = claimed("cid-unicode" if conf == "U" else "tt", part, conf)
        add(mk(f"check/clean/part{part}-{conf.lower()}", b.finish(), [CHK(part=part, conformance=conf)],
               {"input_verapdf": {"flavour": fl(part, conf), "compliant": True}, "reports": {"0": {"violations": {"empty": True}}}},
               ["pdfa.check", "pdfa.options.part", "pdfa.options.conformance"], [SPEC[str(part)] + f" level {conf}"]))
    add(mk("check/clean/read-only-document", claimed().finish(), [CHK()],
           {"input_verapdf": {"flavour": "2b", "compliant": True}, "reports": {"0": {"violations": {"empty": True}}}},
           ["pdfa.check"], CLEAN_REFS, open_={"editing": False}, note="CheckPdfA works on a document opened without editing"))
    b = claimed("cid")
    add(mk("check/level-u/missing-unicode-mapping", b.finish(), [CHK(conformance="U")],
           {"input_verapdf": {"flavour": "2u", "fails": ["6.2.11.7.2"]}, "reports": {"0": {"violations": {"clauses": ["6.2.11.7"], "named_object": True}}}},
           ["pdfa.check", "pdfa.options.conformance"], ["ISO 19005-2:2011 6.2.11.7"]))
    b = claimed("cid")
    add(mk("check/level-b/missing-unicode-mapping-is-fine", b.finish(), [CHK(conformance="B")],
           {"input_verapdf": {"flavour": "2b", "compliant": True}, "reports": {"0": {"violations": {"empty": True}}}},
           ["pdfa.check", "pdfa.options.conformance"], ["ISO 19005-2:2011 6.2.11.7 (level U and A only)"]))
    b = claimed("tt", 2, "B")
    add(mk("check/part3/a-part-2-claim-is-not-a-part-3-claim", b.finish(), [CHK(part=3)],
           {"input_verapdf": {"flavour": "3b", "fails": ["6.6.4"]}, "reports": {"0": {"violations": {"clauses": ["6.6.4"], "named_object": True}}}},
           ["pdfa.check", "pdfa.options.part"], ["ISO 19005-3:2011 6.6.4 (pdfaid:part is the part the file conforms to)"],
           note="the metadata claims part 2, and the options ask for part 3"))

    add(mk("check/notdef/glyph-zero-is-shown", None,
           [{"do": "set_info", "key": "Title", "value": "Quarterly report"}, {"do": "blank_page", "width": 612, "height": 792},
            {"do": "font_text", "file": "font", "size": 12, "text": "A@B", "x": 72, "y": 700}, CHK(), save()],
           {"reports": {"3": {"violations": {"clauses": ["6.2.11.8"], "named_object": True}}, "4": {"violations": {"clauses": ["6.2.11.8"], "named_object": True}}},
            "failures": [{"step": 4, "kind": "pdfa"}], "outputs": []},
           ["pdfa.check"], ["ISO 19005-2:2011 6.2.11.8 (.notdef shall not be referenced)"],
           files={"font.ttf": (DATA / "fonts" / "kit-text.ttf").read_bytes()}, inputs={"font": "font.ttf"},
           note="the text uses '@', which the font lacks; the library checks .notdef for fonts it embedded itself (AddFont), and names the object and page"))

    # every unrepairable defect: the check lists it, veraPDF fails the input on the same clause, the save refuses with it, nothing written
    for name, (fn, clause) in D.DEFECTS.items():
        b = claimed()
        fn(b)
        rep = {"clauses": [clause]}
        if name in CONTENT_PAGE:
            rep["page"] = 0
        if name == "embedded-file":
            rep["named_object"] = True
        add(mk(f"check/defect/{name}", b.finish(), [CHK(), save()],
               {"input_verapdf": {"flavour": "2b", "fails": [clause]},
                "reports": {"0": {"violations": rep}, "1": {"violations": {"clauses": [clause]}}},
                "failures": [{"step": 1, "kind": "pdfa"}], "outputs": []},
               ["pdfa.check", "pdfa.save"], [f"ISO 19005-2:2011 {clause}"],
               note=f"the file conforms except for {name}; the check and the save name the same clause"))

    # several defects at once: every one is listed
    b = claimed()
    D.lzw_stream(b)
    D.unknown_operator(b)
    D.hidden_annotation(b)
    D.javascript(b)
    add(mk("check/defect/several-are-all-listed", b.finish(), [CHK(), save()],
           {"input_verapdf": {"flavour": "2b", "fails": ["6.1.7.2", "6.2.2", "6.3.2", "6.5.1"]},
            "reports": {"0": {"violations": {"clauses": ["6.1.7.2", "6.2.2", "6.3.2", "6.5.1"]}}, "1": {"violations": {"clauses": ["6.1.7.2", "6.2.2", "6.3.2", "6.5.1"]}}},
            "failures": [{"step": 1, "kind": "pdfa"}], "outputs": []},
           ["pdfa.check", "pdfa.save"], ["ISO 19005-2:2011 6.1.7.2, 6.2.2, 6.3.2, 6.5.1"],
           note="a refusal lists every violation, not the first"))

    # part 3 and embedded files
    b = claimed(part=3)
    D.embedded_file(b)
    add(mk("check/part3/embedded-file-without-association", b.finish(), [CHK(part=3)],
           {"input_verapdf": {"flavour": "3b", "fails": ["6.8"]}, "reports": {"0": {"violations": {"clauses": ["6.8"], "named_object": True}}}},
           ["pdfa.check", "pdfa.options.part"], ["ISO 19005-3:2011 6.8 (embedded files need AFRelationship, a MIME type, a modification date and an /AF entry)"]))

    # -- repairs: the check lists, prepare fixes, the save conforms ---------------------------------------------------
    def repair(cid, b, clause, rows=(), note="", witness=()):
        add(mk(f"prepare/repairs/{cid}", b.finish(), [CHK(), PREP(), CHK(), save()],
               {"input_verapdf": {"flavour": "2b", "fails": [clause, *witness]},
                "reports": {"0": {"violations": {"clauses": [clause]}}, "1": {"violations": {"empty": True}}, "2": {"violations": {"empty": True}}},
                "outputs": [out(2, "B")]},
               ["pdfa.prepare", "pdfa.check", "pdfa.save", *rows], [f"ISO 19005-2:2011 {clause}"], note=note))

    b = B("tt")
    repair("xmp-and-output-intent", b, "6.6.2.1", ["pdfa.xmp"], "a document with no output intent and no metadata; the library's check reports the missing packet, veraPDF also the device colour without an intent", witness=["6.2.4.3"])
    b = claimed()
    D.no_id(b)
    add(mk("save/repairs/file-identifier", b.finish(), [CHK(), save()],
           {"input_verapdf": {"flavour": "2b", "fails": ["6.1.3"]}, "reports": {"0": {"violations": {"clauses": ["6.1.3"]}}},
            "outputs": [out(2, "B", grep={"present": [r"/ID\s*\["]})]},
           ["pdfa.save", "pdfa.check"], ["ISO 19005-2:2011 6.1.3 (the trailer has /ID)"], note="the save writes the identifier the file lacks"))
    b = claimed()
    D.no_print_flag(b)
    repair("print-flag", b, "6.3.2", note="the annotation's flags lack Print")
    b = claimed()
    D.no_appearance(b)
    repair("annotation-appearance", b, "6.3.3", note="a square annotation without /AP gets a generated normal appearance")
    b = claimed()
    D.need_appearances(b)
    repair("need-appearances-flag", b, "6.4.1", note="NeedAppearances true with no fields to regenerate")

    # prepare twice: nothing more changes, the remaining violations are the same
    b = claimed()
    D.unknown_operator(b)
    add(mk("prepare/idempotent/remaining-violations-are-stable", b.finish(), [PREP(), PREP(), CHK()],
           {"reports": {"0": {"violations": {"clauses": ["6.2.2"]}}, "2": {"violations": {"clauses": ["6.2.2"]}}}, "reports_equal": [[0, 1], [1, 2]]},
           ["pdfa.prepare", "pdfa.check"], ["ISO 19005-2:2011 6.2.2"], note="prepare returns what is still wrong and a second call returns the same list"))
    b = B("tt")
    add(mk("prepare/idempotent/second-call-changes-nothing", b.finish(), [PREP(), save(document_id="4B49544B49544B49544B49544B49544B"), PREP(), save(document_id="4B49544B49544B49544B49544B49544B")],
           {"reports": {"0": {"violations": {"empty": True}}, "2": {"violations": {"empty": True}}}, "outputs": [out(2, "B"), out(2, "B")], "outputs_equal": True},
           ["pdfa.prepare", "pdfa.save"], ["ISO 19005-2:2011 6.2.3, 6.6.2.1"], note="a prepared document saves to the same bytes before and after a second prepare"))
    b = B("tt")
    D.hidden_annotation(b)
    add(mk("prepare/repairs/other-annotation-flags-are-kept", b.finish(), [PREP()],
           {"reports": {"0": {"violations": {"clauses": ["6.3.2"]}}}},
           ["pdfa.prepare"], ["ISO 19005-2:2011 6.3.2 (Hidden must not be set)"], note="only Print is added; a hidden annotation stays a violation"))

    # -- XMP: the identification, from Info, replaced or kept -------------------------------------------------------------
    b = B("tt", info={"Title": "Quarterly report", "Author": "Ada Lovelace", "Subject": "Figures for Q3", "Keywords": "q3, finance",
                      "Creator": "Kit writer", "Producer": "Kit generator", "CreationDate": "D:20240102030405Z", "ModDate": "D:20240102030405Z"})
    add(mk("xmp/identification/from-info", b.finish(),
           [{"do": "xmp"}, PREP(), {"do": "xmp"}, save()],
           {"reports": {"0": {"present": False}, "2": {"present": True, "well_formed": True, "part": 2, "conformance": "B", "title": "Quarterly report"}},
            "outputs": [out(2, "B", xmp={"part": "2", "conformance": "B", "title": "Quarterly report", "creator": "Ada Lovelace", "description": "Figures for Q3",
                                          "keywords": "q3, finance", "creator_tool": "Kit writer", "producer": "Kit generator"})]},
           ["pdfa.xmp", "pdfa.prepare", "pdfa.save"], ["ISO 19005-2:2011 6.6.2.3 (XMP properties agree with Info)", "ISO 19005-2:2011 6.6.4"],
           note="XMP is written from the Info dictionary; the in-memory document reports its identification after prepare"))
    for part, conf in ((3, "U"), (2, "U"), (3, "B")):
        b = B("tt")
        add(mk(f"xmp/identification/part{part}-{conf.lower()}", b.finish(), [PREP(part=part, conformance=conf), {"do": "xmp"}],
               {"reports": {"1": {"present": True, "part": part, "conformance": conf}}},
               ["pdfa.xmp", "pdfa.options.part", "pdfa.options.conformance"], [f"ISO 19005-{part}:2011 6.6.4 (pdfaid:part and pdfaid:conformance)"]))
    b = B("tt")
    b.metadata(xmp_packet(3, "B", title="Quarterly report"))
    b.intent()
    add(mk("xmp/existing/another-claim-is-replaced", b.finish(), [save()],
           {"outputs": [out(2, "B", xmp={"part": "2", "conformance": "B", "absent": ["<pdfaid:part>3<"]})]},
           ["pdfa.xmp", "pdfa.save"], ["ISO 19005-2:2011 6.6.4"], note="a packet that claims part 3 is replaced by one claiming the requested part 2"))
    b = B("tt")
    b.metadata(xmp_packet(2, "B", title="Quarterly report", extra="<!--kit-marker-->"))
    b.intent()
    add(mk("xmp/existing/the-same-claim-is-kept", b.finish(), [save()],
           {"outputs": [out(2, "B", grep={"present": [r"kit-marker"]})]},
           ["pdfa.xmp", "pdfa.save"], ["ISO 19005-2:2011 6.6.4"], note="a packet that already claims part 2, level B stays as written"))

    # -- the profile name ------------------------------------------------------------------------------------------------
    for part, conf in ((2, "B"), (2, "U"), (2, "A"), (3, "B"), (3, "U"), (3, "A")):
        add(mk(f"metadata/name/part{part}-{conf.lower()}", B("tt").finish(), [{"do": "name", "options": opts(part, conf)}],
               {"reports": {"0": {"name": f"PDF/A-{part}{conf.lower()}"}}},
               ["pdfa.metadata", "pdfa.options.part", "pdfa.options.conformance"], ["ISO 19005-2:2011 3 (the conformance levels are written PDF/A-2a, -2b, -2u)"],
               note="the name the identification is written under: PDF/A-<part><level in lower case>"))

    # -- a conformance save never drops content -------------------------------------------------------------------------------
    def broken_flate() -> bytes:
        return b"\x78\x9c" + b"\x00garbage not a deflate stream"

    def corrupt_form(b):
        n = b.p.stream("/Type /XObject /Subtype /Form /BBox [0 0 612 792] /Filter /FlateDecode", broken_flate())
        b.res["XObject"] = f"<< /Fm1 {n} 0 R >>"
        b.content += " /Fm1 Do"
        return [n]

    def font_program_corrupt(b):
        # replace the embedded font program's data with a cut-off Flate stream
        n = b.p.stream("/Length1 100 /Filter /FlateDecode", zlib.compress(b"x" * 400)[:-12])
        for k, body in list(b.p.objs.items()):
            if b"/FontFile2" in body:
                b.p.objs[k] = body.split(b"/FontFile2")[0] + f"/FontFile2 {n} 0 R >>".encode()
                return [n, k]
        raise AssertionError

    def font_program_missing(b):
        for k, body in list(b.p.objs.items()):
            if b"/FontFile2" in body:
                head = body.split(b"/FontFile2")[0]
                b.p.objs[k] = head + b"/FontFile2 9999 0 R >>"
                return [k, 9999]
        raise AssertionError

    def profile_missing(b):
        oi = b.cat["OutputIntents"].strip("[] ").split()[0]
        n = int(oi)
        b.p.objs[n] = b"<< /Type /OutputIntent /S /GTS_PDFA1 /OutputConditionIdentifier (sRGB) /DestOutputProfile 9999 0 R >>"
        return [n, 9999]

    def xmp_unreadable(b):
        n = b.p.stream("/Type /Metadata /Subtype /XML /Filter /FlateDecode", broken_flate())
        b.cat["Metadata"] = f"{n} 0 R"
        return [n]

    def image_corrupt(b):
        n = b.p.stream("/Type /XObject /Subtype /Image /Width 8 /Height 8 /ColorSpace /DeviceGray /BitsPerComponent 8 /Filter /FlateDecode", broken_flate())
        b.res["XObject"] = f"<< /Im1 {n} 0 R >>"
        b.content += " q 20 0 0 20 72 600 cm /Im1 Do Q"
        return [n]

    def missing_resource(b):
        b.res["XObject"] = "<< /Im1 9999 0 R >>"
        b.content += " q 20 0 0 20 72 600 cm /Im1 Do Q"
        return [9999]

    for cid, fn, what in (("form-content-stream-cannot-be-decoded", corrupt_form, "a form XObject whose Flate data is invalid"),
                          ("font-program-is-cut-short", font_program_corrupt, "an embedded font program whose Flate data ends early"),
                          ("font-program-object-is-missing", font_program_missing, "a /FontFile2 reference to an object the file does not have"),
                          ("icc-profile-object-is-missing", profile_missing, "an output intent whose /DestOutputProfile leads nowhere"),
                          ("xmp-packet-cannot-be-read", xmp_unreadable, "a metadata stream with invalid Flate data (never replaced by a new packet)"),
                          ("image-cannot-be-decoded", image_corrupt, "an image whose Flate data is invalid"),
                          ("resource-entry-is-missing", missing_resource, "a page resource entry that is a reference to nothing")):
        b = claimed()
        objs = fn(b)
        add(mk(f"nodrop/{cid}", b.finish(), [CHK(), save()],
               {"reports": {"0": {"violations": {"object_any": objs}}, "1": {"violations": {"object_any": objs}}},
                "failures": [{"step": 1, "kind": "pdfa"}], "outputs": []},
               ["pdfa.nodrop", "pdfa.check", "pdfa.save"], ["ISO 19005-2:2011 6.1.7 and 6.2 (the file is written as it is read: nothing is silently dropped)"],
               note=f"{what}: the check and the save name the object and the save writes nothing"))
    # a normal save is unchanged: it drops the bad part and writes the file
    b = claimed()
    missing_resource(b)
    add(mk("nodrop/a-save-without-pdfa-still-writes", b.finish(), [save(pdfa=False)],
           {"outputs": [{"header_version": "1.7"}]},
           ["pdfa.nodrop"], ["ISO 32000-2 7.3.10 (a reference to a missing object is the null object)"], note="without a PDF/A profile the save writes a null for the missing object, as before"))
    return C
