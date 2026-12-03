"""Cases of the `write` suite, second half: encryption on write, the editable view, attachments, new documents,
catalog entries and unreachable objects. See write_cases.py for how the cases are built and judged."""

from __future__ import annotations

import hashlib

from .casegen import Spec
from .pdfb import D, N, S
from .pdfcrypt import Crypt
from .write_cases import (A, CAT, ID_X, PAGES5, RICH, RICH_PAGES, b, edit, full, inc, info, mk, out, pg)
from .write_docs import pages_doc

ENC_REFS = ["ISO 32000-2 7.6.1 (encryption)", "ISO 32000-2 7.6.3 (general encryption algorithm)"]
PERMS_REF = "ISO 32000-2 7.6.4.2 (Table 22: permission bits of /P)"

R_INFO = {2: (1, 40, "RC4", "1.4"), 3: (2, 128, "RC4", "1.4"), 4: (4, 128, "AESv2", "1.6"), 6: (5, 256, "AESv3", "2.0")}


def enc_doc(r: int, *, user=b"user", owner=b"owner", xmp=True, perms=-4, em=True, **kw):
    v, bits, method, ver = R_INFO[r]
    c = Crypt(r, user=user, owner=owner, perms=perms, encrypt_metadata=em)
    return pages_doc(3, version=ver, info={"Title": "Secret"}, xmp=xmp, crypt=c, **kw)


def p_value(flags: int) -> int:
    """/P of Table 22: bits 7-8 and 13-32 are reserved and set; the rest are the flags."""
    v = (0xFFFFF0C0 | flags) & 0xFFFFFFFF
    return v - (1 << 32) if v & 0x80000000 else v


FLAGS = {"Print": (4, "printlow"), "ModifyContents": (8, "modifyother"), "CopyContent": (16, "extract"), "ModifyAnnotations": (32, "modifyannotations"),
         "FillForms": (256, "modifyforms"), "ExtractForAccessibility": (512, "accessibility"), "AssembleDocument": (1024, "modifyassembly"),
         "PrintHighQuality": (2048, None)}


def encrypt_cases() -> list[Spec]:
    r: list[Spec] = []
    pages3 = pg("Page 1", "Page 2", "Page 3")
    for rev in (2, 3, 4, 6):
        v, bits, method, _ = R_INFO[rev]
        doc = enc_doc(rev)
        name = {2: "rc4-40", 3: "rc4-128", 4: "aes-128", 6: "aes-256"}[rev]
        r.append(mk(f"own:write/encrypt-keep/{name}", "write.encrypt.keep", doc,
                    {"open": {"password": "user"}, "steps": [], "save": full()},
                    out(password="user", input_password="user", same_graph_as_input=True, pages=pages3,
                        encrypt={"R": rev, "V": v, "bits": bits, "method": method, "P": -4, "opens_with": ["user", "owner"], "owner_by": {"owner": True, "user": False}, "refuses": ["wrong"]}),
                    ENC_REFS))
    r.append(mk("own:write/encrypt-keep/opened-with-owner-password", "write.encrypt.keep", enc_doc(4),
                {"open": {"password": "owner"}, "steps": [], "save": full()},
                out(password="user", input_password="user", same_graph_as_input=True, encrypt={"R": 4, "opens_with": ["user", "owner"], "owner_by": {"owner": True, "user": False}}), ENC_REFS))
    r.append(mk("own:write/encrypt-keep/aes-256-packed", ["write.encrypt.keep", "write.save.objstm"], enc_doc(6),
                {"open": {"password": "user"}, "steps": [], "save": full({"xref": "stream"})},
                out(password="user", input_password="user", same_graph_as_input=True, xref="stream", objstm="some", encrypt={"R": 6, "V": 5}), ENC_REFS))
    r.append(mk("own:write/encrypt-keep/plain-stays-plain", "write.encrypt.keep", A(), {"steps": [], "save": full({"encryption": "keep"})},
                out(same_graph_as_input=True, encrypt=False), ENC_REFS))
    r.append(mk("own:write/encrypt-keep/metadata-flag-kept", "write.encrypt.keep", enc_doc(4, em=False),
                {"open": {"password": "user"}, "steps": [], "save": full()},
                out(password="user", input_password="user", same_graph_as_input=True, encrypt={"R": 4, "metadata_clear": True}), ENC_REFS + ["ISO 32000-2 7.6.2 (/EncryptMetadata)"]))
    for rev in (3, 6):
        r.append(mk(f"own:write/encrypt-keep/incremental-r{rev}", ["write.encrypt.keep", "write.incremental"], enc_doc(rev),
                    {"open": {"password": "user"}, "steps": [info("Title", "Changed")], "save": inc()},
                    out(password="user", prefix_of_input=True, encrypt={"R": rev, "opens_with": ["user"]}, at=[{"path": "Info/Title", "is": {"text": "Changed"}}],
                        pages=pages3), ENC_REFS + ["ISO 32000-2 7.5.6 (incremental updates)"]))
    # remove
    for rev in (2, 4, 6):
        r.append(mk(f"own:write/encrypt-remove/from-r{rev}", "write.encrypt.remove", enc_doc(rev),
                    {"open": {"password": "user"}, "steps": [], "save": full({"encryption": "remove"})},
                    out(input_password="user", same_graph_as_input=True, encrypt=False, pages=pages3), ENC_REFS))
    r.append(mk("own:write/encrypt-remove/plain-document", "write.encrypt.remove", A(), {"steps": [], "save": full({"encryption": "remove"})},
                out(same_graph_as_input=True, encrypt=False), ENC_REFS))
    # set: ciphers
    base = A()
    new = lambda **kw: {"user": "u", "owner": "o", **kw}   # noqa: E731
    r.append(mk("own:write/encrypt-set/aes-128", "write.encrypt.set.cipher", base,
                {"steps": [], "save": full({"encryption": "set", "new_encryption": new(cipher="aes128")})},
                out(password="u", same_graph_as_input=True, min_version="1.6", pages=pg(*PAGES5),
                    encrypt={"R": 4, "V": 4, "bits": 128, "method": "AESv2", "opens_with": ["u", "o"]}), ENC_REFS + ["ISO 32000-2 7.6.2 (crypt filters, AESV2)"]))
    r.append(mk("own:write/encrypt-set/aes-256", ["write.encrypt.set.cipher", "write.encrypt.aes256", "write.save.version"], base,
                {"steps": [], "save": full({"encryption": "set", "new_encryption": new(cipher="aes256")})},
                out(password="u", same_graph_as_input=True, header_version="2.0", pages=pg(*PAGES5),
                    encrypt={"R": 6, "V": 5, "bits": 256, "method": "AESv3", "opens_with": ["u", "o"]}), ENC_REFS + ["ISO 32000-2 7.6.4.3 (revision 6)"]))
    r.append(mk("own:write/encrypt-set/default-cipher-is-aes-256", "write.encrypt.set.cipher", base,
                {"steps": [], "save": full({"encryption": "set", "new_encryption": {"user": "u"}})},
                out(password="u", encrypt={"R": 6, "V": 5, "method": "AESv3"}), ENC_REFS))
    r.append(mk("own:write/encrypt-set/rc4-is-not-offered", "write.encrypt.set.cipher", base,
                {"steps": [], "save": full({"encryption": "set", "new_encryption": new(cipher="rc4")})},
                {"failures": [{"step": 0, "kind": "argument"}], "outputs": []}, ENC_REFS))
    r.append(mk("own:write/encrypt-set/without-settings", "write.encrypt.set.cipher", base,
                {"steps": [], "save": full({"encryption": "set"})}, {"failures": [{"step": 0, "kind": "argument"}], "outputs": []}, ENC_REFS))
    r.append(mk("own:write/encrypt-set/replaces-existing", "write.encrypt.set.cipher", enc_doc(3),
                {"open": {"password": "user"}, "steps": [], "save": full({"encryption": "set", "new_encryption": new(cipher="aes256")})},
                out(password="u", input_password="user", same_graph_as_input=True, encrypt={"R": 6, "opens_with": ["u", "o"], "refuses": ["user", "owner"]}), ENC_REFS))
    r.append(mk("own:write/encrypt-set/aes-128-packed", ["write.encrypt.set.cipher", "write.save.objstm"], base,
                {"steps": [], "save": full({"xref": "stream", "encryption": "set", "new_encryption": new(cipher="aes128")})},
                out(password="u", same_graph_as_input=True, xref="stream", objstm="some", encrypt={"R": 4}), ENC_REFS))
    # passwords
    r.append(mk("own:write/encrypt-passwords/user-and-owner-differ", ["write.encrypt.set.userpassword", "write.encrypt.set.ownerpassword"], base,
                {"steps": [], "save": full({"encryption": "set", "new_encryption": {"cipher": "aes256", "user": "u1", "owner": "o1"}})},
                out(password="u1", same_graph_as_input=True, encrypt={"R": 6, "opens_with": ["u1", "o1"], "refuses": ["", "bad", "u1x"], "owner_by": {"o1": True, "u1": False}}), ENC_REFS))
    r.append(mk("own:write/encrypt-passwords/aes-128-user-and-owner", ["write.encrypt.set.userpassword", "write.encrypt.set.ownerpassword"], base,
                {"steps": [], "save": full({"encryption": "set", "new_encryption": {"cipher": "aes128", "user": "u1", "owner": "o1"}})},
                out(password="u1", same_graph_as_input=True, encrypt={"R": 4, "opens_with": ["u1", "o1"], "refuses": ["", "bad"], "owner_by": {"o1": True, "u1": False}}), ENC_REFS))
    r.append(mk("own:write/encrypt-passwords/empty-user-password", "write.encrypt.set.userpassword", base,
                {"steps": [], "save": full({"encryption": "set", "new_encryption": {"cipher": "aes256", "user": "", "owner": "o2"}})},
                out(same_graph_as_input=True, pages=pg(*PAGES5), encrypt={"R": 6, "opens_with": ["", "o2"], "owner_by": {"o2": True, "": False}}), ENC_REFS + ["ISO 32000-2 7.6.4.3 (an empty user password opens without asking)"]))
    r.append(mk("own:write/encrypt-passwords/owner-defaults-to-user", "write.encrypt.set.ownerpassword", base,
                {"steps": [], "save": full({"encryption": "set", "new_encryption": {"cipher": "aes256", "user": "only"}})},
                out(password="only", encrypt={"R": 6, "opens_with": ["only"], "owner_by": {"only": True}}), ENC_REFS))
    r.append(mk("own:write/encrypt-passwords/empty-owner-defaults-to-user", "write.encrypt.set.ownerpassword", base,
                {"steps": [], "save": full({"encryption": "set", "new_encryption": {"cipher": "aes128", "user": "only", "owner": ""}})},
                out(password="only", encrypt={"R": 4, "opens_with": ["only"], "owner_by": {"only": True}}), ENC_REFS))
    # permissions
    for name, (bit, cap) in FLAGS.items():
        want = {"R": 6, "P": p_value(bit)}
        if cap:
            want["capabilities"] = {cap: True}
        r.append(mk(f"own:write/encrypt-permissions/only-{name.lower()}", "write.encrypt.set.permissions", base,
                    {"steps": [], "save": full({"encryption": "set", "new_encryption": {"cipher": "aes256", "user": "u", "permissions": [name]}})},
                    out(password="u", encrypt=want), ENC_REFS + [PERMS_REF]))
    r.append(mk("own:write/encrypt-permissions/none", "write.encrypt.set.permissions", base,
                {"steps": [], "save": full({"encryption": "set", "new_encryption": {"cipher": "aes256", "user": "u", "permissions": []}})},
                out(password="u", encrypt={"R": 6, "P": p_value(0), "capabilities": {"printlow": False, "extract": False, "modifyother": False, "modifyannotations": False, "modifyforms": False}}), ENC_REFS + [PERMS_REF]))
    r.append(mk("own:write/encrypt-permissions/all", "write.encrypt.set.permissions", base,
                {"steps": [], "save": full({"encryption": "set", "new_encryption": {"cipher": "aes256", "user": "u", "permissions": 3900}})},
                out(password="u", encrypt={"R": 6, "P": -4, "capabilities": {"printlow": True, "printhigh": True, "extract": True, "modifyother": True, "modifyannotations": True, "modifyforms": True}}), ENC_REFS + [PERMS_REF]))
    r.append(mk("own:write/encrypt-permissions/default-is-all", "write.encrypt.set.permissions", base,
                {"steps": [], "save": full({"encryption": "set", "new_encryption": {"cipher": "aes256", "user": "u"}})}, out(password="u", encrypt={"P": -4}), ENC_REFS + [PERMS_REF]))
    r.append(mk("own:write/encrypt-permissions/aes-128-print-and-copy", "write.encrypt.set.permissions", base,
                {"steps": [], "save": full({"encryption": "set", "new_encryption": {"cipher": "aes128", "user": "u", "permissions": ["Print", "CopyContent"]}})},
                out(password="u", encrypt={"R": 4, "P": p_value(4 | 16), "capabilities": {"printlow": True, "extract": True}}), ENC_REFS + [PERMS_REF]))
    r.append(mk("own:write/encrypt-permissions/aes-128-none", "write.encrypt.set.permissions", base,
                {"steps": [], "save": full({"encryption": "set", "new_encryption": {"cipher": "aes128", "user": "u", "permissions": []}})},
                out(password="u", encrypt={"R": 4, "P": p_value(0)}), ENC_REFS + [PERMS_REF]))
    r.append(mk("own:write/encrypt-permissions/kept-on-keep", "write.encrypt.set.permissions", enc_doc(4, perms=p_value(4 | 2048)),
                {"open": {"password": "user"}, "steps": [], "save": full()},
                out(password="user", encrypt={"R": 4, "P": p_value(4 | 2048)}), ENC_REFS + [PERMS_REF]))
    # metadata
    for cipher, rev in (("aes128", 4), ("aes256", 6)):
        r.append(mk(f"own:write/encrypt-metadata/clear-{cipher}", "write.encrypt.set.metadata", pages_doc(2, xmp=True, info={"Title": "T"}),
                    {"steps": [], "save": full({"encryption": "set", "new_encryption": {"cipher": cipher, "user": "u", "encrypt_metadata": False}})},
                    out(password="u", same_graph_as_input=True, encrypt={"R": rev, "metadata_clear": True}), ENC_REFS + ["ISO 32000-2 7.6.5.2 (/EncryptMetadata)"]))
        r.append(mk(f"own:write/encrypt-metadata/encrypted-{cipher}", "write.encrypt.set.metadata", pages_doc(2, xmp=True, info={"Title": "T"}),
                    {"steps": [], "save": full({"encryption": "set", "new_encryption": {"cipher": cipher, "user": "u"}})},
                    out(password="u", same_graph_as_input=True, encrypt={"R": rev, "metadata_encrypted": True}), ENC_REFS))
    return r


# ------------------------------------------------------------------------------------------------------------
# the editable view
# ------------------------------------------------------------------------------------------------------------

def edit_cases() -> list[Spec]:
    r: list[Spec] = []
    refs = ["ISO 32000-2 7.3.10 (indirect objects)", "ISO 32000-2 7.3.6 (arrays)", "ISO 32000-2 7.3.7 (dictionaries)"]
    base = pages_doc(5, info={"Title": "Plain"}, orphan=True)
    n = base.nums
    # objects
    r.append(mk("own:write/edit-objects/add-replace-remove", "write.edit.objects", base,
                {"steps": [{"do": "add_object", "value": {"dict": {"K": 1}}, "as": "x"}, edit(CAT, "dict_set", key="Extra", value={"var": "x"}),
                           {"do": "set_object", "number": n["info"], "value": {"dict": {"Title": {"text": "Replaced"}}}},
                           edit(CAT, "dict_set", key="Gone", value={"ref": [n["orphan"], 0]}), {"do": "remove_object", "number": n["orphan"]}],
                 "save": full()},
                out(pages=pg(*PAGES5), object_count=15, at=[{"path": "Root/Extra/K", "is": 1}, {"path": "Info/Title", "is": {"text": "Replaced"}}, {"path": "Root/Gone", "absent": True}]), refs))
    r.append(mk("own:write/edit-objects/incremental", "write.edit.objects", base,
                {"steps": [{"do": "add_object", "value": [1, 2, {"name": "Z"}], "as": "x"}, edit(CAT, "dict_set", key="Extra", value={"var": "x"}),
                           {"do": "set_object", "number": n["info"], "value": {"dict": {"Title": {"text": "Replaced"}}}}], "save": inc()},
                out(prefix_of_input=True, at=[{"path": "Root/Extra/0", "is": 1}, {"path": "Root/Extra/2", "is": {"name": "Z"}}, {"path": "Info/Title", "is": {"text": "Replaced"}}],
                    changed_objects=[1, n["info"], max(n.values()) + 1]), refs))
    r.append(mk("own:write/edit-objects/refused", "write.edit.objects", base,
                {"steps": [{"do": "add_object", "value": {"ref": [3, 0]}}, {"do": "set_object", "number": n["info"], "value": {"ref": [3, 0]}},
                           {"do": "set_object", "number": 99999, "value": {"dict": {}}}], "save": full()},
                {"failures": [{"step": 0, "kind": "argument"}, {"step": 1, "kind": "argument"}, {"step": 2, "kind": "argument"}], "outputs": [{"same_graph_as_input": True}]}, refs))
    # cos
    r.append(mk("own:write/edit-cos/array-and-dictionary", "write.edit.cos", base,
                {"steps": [{"do": "add_object", "value": [1, 2, 3], "as": "arr"}, {"do": "add_object", "value": {"dict": {"A": 1, "B": 2}}, "as": "d"},
                           edit(CAT, "dict_set", key="Arr", value={"var": "arr"}), edit(CAT, "dict_set", key="Dict", value={"var": "d"}),
                           edit({"var": "arr"}, "array_append", value=4), edit({"var": "arr"}, "array_insert", index=0, value=0),
                           edit({"var": "arr"}, "array_remove", index=2), edit({"var": "arr"}, "array_set", index=1, value=99),
                           edit({"var": "d"}, "dict_set", key="C", value=3), edit({"var": "d"}, "dict_remove", key="A"), edit({"var": "d"}, "dict_set", key="B", value=None)],
                 "save": full()},
                out(at=[{"path": "Root/Arr", "is": [0, 99, 3, 4]}, {"path": "Root/Dict", "is": {"dict": {"C": 3}}}]), refs))
    r.append(mk("own:write/edit-cos/array-clear", "write.edit.cos", base,
                {"steps": [{"do": "add_object", "value": [1, 2, 3], "as": "arr"}, edit(CAT, "dict_set", key="Arr", value={"var": "arr"}), edit({"var": "arr"}, "array_clear")], "save": full()},
                out(at=[{"path": "Root/Arr", "is": []}]), refs))
    r.append(mk("own:write/edit-cos/nested-in-page", "write.edit.cos", base,
                {"steps": [edit({"page": 0}, "dict_set", key="MediaBox", value=[0, 0, 300, 400]), edit({"page": 1, "path": ["MediaBox"]}, "array_set", index=2, value=250)],
                 "save": full()},
                out(pages=[{"text": "Page 1", "media": [0, 0, 300, 400]}, {"text": "Page 2", "media": [0, 0, 250, 200]}] + pg(*PAGES5[2:])), refs))
    r.append(mk("own:write/edit-cos/refused-positions", "write.edit.cos", base,
                {"steps": [{"do": "add_object", "value": [1, 2, 3], "as": "arr"}, edit({"var": "arr"}, "array_insert", index=99, value=1), edit({"var": "arr"}, "array_remove", index=-1),
                           edit({"var": "arr"}, "array_set", index=3, value=1)], "save": full()},
                {"failures": [{"step": 1, "kind": "argument"}, {"step": 2, "kind": "argument"}, {"step": 3, "kind": "argument"}], "outputs": [{}]}, refs))
    # streams
    data = b"stream bytes " * 40
    r.append(mk("own:write/edit-stream/new-streams", "write.edit.stream", base,
                {"steps": [{"do": "create_stream", "data": b(data), "compress": False, "as": "plain"}, {"do": "create_stream", "data": b(data), "compress": True, "as": "packed"},
                           edit(CAT, "dict_set", key="Plain", value={"var": "plain"}), edit(CAT, "dict_set", key="Packed", value={"var": "packed"})], "save": full()},
                out(at=[{"path": "Root/Plain", "stream_filter": [], "stream_decoded": b(data)}, {"path": "Root/Packed", "stream_filter": ["/FlateDecode"], "stream_decoded": b(data)}]),
                ["ISO 32000-2 7.3.8 (stream objects)", "ISO 32000-2 7.4.4 (FlateDecode)"]))
    new_content = b"BT /F1 12 Tf 20 100 Td (Replaced) Tj ET"
    for compress in (False, True):
        r.append(mk(f"own:write/edit-stream/set-data-{'compressed' if compress else 'plain'}", "write.edit.stream", base,
                    {"steps": [{"do": "stream_set_data", "target": {"page": 0, "path": ["Contents"]}, "data": b(new_content), "compress": compress}], "save": full()},
                    out(pages=[{"text": "Replaced"}] + pg(*PAGES5[1:]), at=[{"path": "Root/Pages/Kids/0/Contents", "stream_decoded": b(new_content), "stream_filter": ["/FlateDecode"] if compress else []}]),
                    ["ISO 32000-2 7.3.8 (stream objects)"]))
    hexed = b"48656C6C6F>"
    r.append(mk("own:write/edit-stream/set-stored-bytes", "write.edit.stream", base,
                {"steps": [{"do": "create_stream", "data": b(b""), "as": "s"}, {"do": "stream_set_stored", "target": {"var": "s"}, "data": b(hexed)},
                           edit({"var": "s"}, "dict_set", key="Filter", value={"name": "ASCIIHexDecode"}), edit(CAT, "dict_set", key="Hex", value={"var": "s"})], "save": full()},
                out(at=[{"path": "Root/Hex", "stream_filter": ["/ASCIIHexDecode"], "stream_decoded": b(b"Hello")}]), ["ISO 32000-2 7.4.2 (ASCIIHexDecode)"]))
    # constructors
    value = {"dict": {"Bool": True, "Off": False, "Int": -42, "Big": 4294967296, "Real": {"real": 1.5}, "Neg": {"real": -0.25},
                      "Str": {"string": "00ff7f"}, "Text": {"text": "caf\u00e9 \u2713"}, "Name": {"name": "A#20B"}, "Slash": {"name": "a#2Fb"},
                      "Arr": [1, {"name": "X"}, [2, 3]], "Nested": {"dict": {"Deep": {"dict": {"N": 1}}}}, "Ref": {"ref": [3, 0]}}}
    r.append(mk("own:write/edit-constructors/every-kind", "write.edit.constructors", base,
                {"steps": [edit(CAT, "dict_set", key="Made", value=value)], "save": full()},
                out(at=[{"path": "Root/Made", "is": {"dict": {**value["dict"], "Ref": {"ref": "any"}}}}]), refs + ["ISO 32000-2 7.3 (objects)", "ISO 32000-2 7.9.2.2 (text strings)"]))
    r.append(mk("own:write/edit-constructors/incremental", "write.edit.constructors", base,
                {"steps": [edit(CAT, "dict_set", key="Made", value=value)], "save": inc()},
                out(prefix_of_input=True, at=[{"path": "Root/Made", "is": {"dict": {**value["dict"], "Ref": {"ref": "any"}}}}]), refs))
    # info and xmp
    keys = {"Title": "T\u00e9st", "Author": "An Author", "Subject": "S", "Keywords": "k1, k2", "Creator": "C", "Producer": "P"}
    r.append(mk("own:write/edit-info/set-entries", "write.edit.info", base, {"steps": [info(k, v) for k, v in keys.items()], "save": full()},
                out(at=[{"path": f"Info/{k}", "is": {"text": v}} for k, v in keys.items()]), ["ISO 32000-2 14.3.3 (document information dictionary)", "ISO 32000-2 7.9.2.2 (text strings)"]))
    r.append(mk("own:write/edit-info/remove-entry", "write.edit.info", base, {"steps": [info("Title", None)], "save": full()},
                out(at=[{"path": "Info/Title", "absent": True}]), ["ISO 32000-2 14.3.3 (document information dictionary)"]))
    r.append(mk("own:write/edit-info/created-when-missing", "write.edit.info", pages_doc(2),
                {"steps": [info("Title", "Made")], "save": full()}, out(at=[{"path": "Info/Title", "is": {"text": "Made"}}]), ["ISO 32000-2 14.3.3 (document information dictionary)"]))
    r.append(mk("own:write/edit-info/created-in-incremental-update", "write.edit.info", pages_doc(2),
                {"steps": [info("Title", "Made")], "save": inc()}, out(prefix_of_input=True, at=[{"path": "Info/Title", "is": {"text": "Made"}}]), ["ISO 32000-2 14.3.3", "ISO 32000-2 7.5.6"]))
    packet = (b"<?xpacket begin='\xef\xbb\xbf' id='W5M0MpCehiHzreSzNTczkc9d'?>\n<x:xmpmeta xmlns:x='adobe:ns:meta/'><rdf:RDF xmlns:rdf='http://www.w3.org/1999/02/22-rdf-syntax-ns#'>"
              b"<rdf:Description rdf:about='' xmlns:dc='http://purl.org/dc/elements/1.1/'><dc:title>Kit</dc:title></rdf:Description></rdf:RDF></x:xmpmeta>\n<?xpacket end='w'?>")
    r.append(mk("own:write/edit-info/xmp-created", "write.edit.info", pages_doc(2), {"steps": [{"do": "set_xmp", "data": b(packet)}], "save": full()},
                out(at=[{"path": "Root/Metadata", "stream_filter": [], "stream_decoded": b(packet)}, {"path": "Root/Metadata/Subtype", "is": {"name": "XML"}}]), ["ISO 32000-2 14.3.2 (metadata streams)"]))
    r.append(mk("own:write/edit-info/xmp-replaced", "write.edit.info", pages_doc(2, xmp=True), {"steps": [{"do": "set_xmp", "data": b(packet)}], "save": full()},
                out(at=[{"path": "Root/Metadata", "stream_filter": [], "stream_decoded": b(packet)}]), ["ISO 32000-2 14.3.2 (metadata streams)"]))
    # not editing
    ro = {"open": {"editing": False}}
    steps = [info("Title", "x"), {"do": "add_object", "value": {"dict": {}}}, {"do": "set_object", "number": n["info"], "value": {"dict": {}}}, {"do": "remove_object", "number": n["orphan"]},
             {"do": "insert_blank", "index": 0, "width": 10, "height": 10}, edit(CAT, "dict_set", key="X", value=1),
             {"do": "stream_set_data", "target": {"page": 0, "path": ["Contents"]}, "data": b(b"x"), "compress": False}, {"do": "report_doc"}]
    r.append(mk("own:write/open-editing/edits-refused-without-allow-editing", ["write.edit.notediting", "open.allowediting"], base,
                {**ro, "steps": steps, "save": full()},
                {"failures": [{"step": i, "kind": "state"} for i in range(7)], "steps": {"7": {"editable": False, "page_count": 5}}, "outputs": [{"same_graph_as_input": True, "pages": pg(*PAGES5)}]},
                ["ISO 32000-2 7.3 (objects)"]))
    r.append(mk("own:write/open-editing/edits-allowed", "open.allowediting", base,
                {"steps": [info("Title", "x"), {"do": "report_doc"}], "save": full()},
                {"steps": {"1": {"editable": True, "page_count": 5}}, "outputs": [{"at": [{"path": "Info/Title", "is": {"text": "x"}}]}]}, ["ISO 32000-2 7.3 (objects)"]))
    return r


def create_cases() -> list[Spec]:
    r: list[Spec] = []
    refs = ["ISO 32000-2 7.7.2 (document catalog)", "ISO 32000-2 7.7.3 (page tree)"]
    r.append(mk("own:write/create/blank-pages", "write.create", None,
                {"create": True, "steps": [{"do": "insert_blank", "index": 0, "width": 612, "height": 792}, {"do": "insert_blank", "index": 1, "width": 200, "height": 300},
                                           {"do": "insert_blank", "index": 1, "width": 100.5, "height": 50.25}, {"do": "report_doc"}], "save": full()},
                {"steps": {"3": {"page_count": 3, "editable": True}}, "outputs": [{"header_version": "1.7", "pages": [{"media": [0, 0, 612, 792], "text": ""}, {"media": [0, 0, 100.5, 50.25]}, {"media": [0, 0, 200, 300]}],
                                                                                  "at": [{"path": "Root/Pages/Kids/0/Resources", "is": {"dict": {}}}]}]}, refs, pdf=b""))
    r.append(mk("own:write/create/empty-document", "write.create", None, {"create": True, "steps": [], "save": full()}, {"outputs": [{"clean": False, "page_count": 0, "header_version": "1.7"}]}, refs, pdf=b""))
    r.append(mk("own:write/create/refused-sizes", "write.create", None,
                {"create": True, "steps": [{"do": "insert_blank", "index": 1, "width": 100, "height": 100}, {"do": "insert_blank", "index": 0, "width": 0, "height": 100},
                                           {"do": "insert_blank", "index": 0, "width": 100, "height": -5}, {"do": "insert_blank", "index": -1, "width": 100, "height": 100}], "save": full()},
                {"failures": [{"step": i, "kind": "argument"} for i in range(4)], "outputs": [{"clean": False, "page_count": 0}]}, refs, pdf=b""))
    r.append(mk("own:write/create/blank-page-in-existing", "write.create", A(),
                {"steps": [{"do": "insert_blank", "index": 2, "width": 300, "height": 300}], "save": full()},
                out(pages=pg("Page 1", "Page 2", "", "Page 3", "Page 4", "Page 5")), refs))
    r.append(mk("own:write/create/with-options", "write.create", None,
                {"create": True, "steps": [{"do": "insert_blank", "index": 0, "width": 10, "height": 10}, info("Title", "New")], "save": full({"xref": "stream", "document_id": ID_X.hex()})},
                {"outputs": [{"xref": "stream", "id": [ID_X.hex()] * 2, "at": [{"path": "Info/Title", "is": {"text": "New"}}], "page_count": 1}]}, refs, pdf=b""))
    return r


def attach_cases() -> list[Spec]:
    r: list[Spec] = []
    refs = ["ISO 32000-2 7.11.4 (embedded file streams)", "ISO 32000-2 7.11.3 (file specification dictionaries)", "ISO 32000-2 14.13 (associated files)"]
    data = b"hello attachment\n" * 20
    md5 = hashlib.md5(data).hexdigest()
    fs = "Root/Names/EmbeddedFiles/Names/1"
    base = pages_doc(2)

    def one(**kw):
        return {"do": "attach_file", "name": "hello.txt", "data": b(data), **kw}
    r.append(mk("own:write/attach/file-with-size-and-checksum", "write.attach", base, {"steps": [one()], "save": full()},
                out(attachments=["hello.txt"], at=[{"path": "Root/Names/EmbeddedFiles/Names/0", "is": {"text": "hello.txt"}},
                                                    {"path": fs + "/Type", "is": {"name": "Filespec"}}, {"path": fs + "/F", "is": {"text": "hello.txt"}},
                                                    {"path": fs + "/EF/F", "stream_decoded": b(data)}, {"path": fs + "/EF/F/Params/Size", "is": len(data)},
                                                    {"path": fs + "/EF/F/Params/CheckSum", "is": {"string": md5}, "optional": True}, {"path": "Root/AF/0/F", "is": {"text": "hello.txt"}}]), refs))
    r.append(mk("own:write/attach/description", "write.attach.description", base, {"steps": [one(description="A greeting")], "save": full()},
                out(at=[{"path": fs + "/Desc", "is": {"text": "A greeting"}}]), refs))
    r.append(mk("own:write/attach/mimetype", "write.attach.mimetype", base, {"steps": [one(mime="application/pdf")], "save": full()},
                out(at=[{"path": fs + "/EF/F/Subtype", "is": {"name": "application#2Fpdf"}}]), refs))
    r.append(mk("own:write/attach/dates", "write.attach.dates", base, {"steps": [one(created="2024-01-02T03:04:05Z", modified="2024-02-03T04:05:06Z")], "save": full()},
                out(at=[{"path": fs + "/EF/F/Params/CreationDate", "text_prefix": "D:20240102030405"}, {"path": fs + "/EF/F/Params/ModDate", "text_prefix": "D:20240203040506"}]),
                refs + ["ISO 32000-2 7.9.4 (dates)"]))
    for rel in ("Source", "Data", "Alternative", "Supplement", "FormData", "Schema", "Unspecified"):
        r.append(mk(f"own:write/attach/relationship-{rel.lower()}", "write.attach.relationship", base, {"steps": [one(relationship=rel)], "save": full()},
                    out(at=[{"path": fs + "/AFRelationship", "is": {"name": rel}}]), refs))
    r.append(mk("own:write/attach/names-sorted", "write.attach", base,
                {"steps": [{"do": "attach_file", "name": "b.txt", "data": b(b"b")}, {"do": "attach_file", "name": "a.txt", "data": b(b"a")}, {"do": "attach_file", "name": "c.txt", "data": b(b"c")}], "save": full()},
                out(attachments=["a.txt", "b.txt", "c.txt"], at=[{"path": "Root/Names/EmbeddedFiles/Names/0", "is": {"text": "a.txt"}}, {"path": "Root/Names/EmbeddedFiles/Names/2", "is": {"text": "b.txt"}},
                                                                 {"path": "Root/Names/EmbeddedFiles/Names/4", "is": {"text": "c.txt"}}]), refs + ["ISO 32000-2 7.9.6 (name trees: keys in order)"]))
    r.append(mk("own:write/attach/keeps-existing-names", "write.attach", RICH(), {"steps": [one()], "save": full()},
                out(attachments=["hello.txt"], named_dests={f"dest{i}": i for i in range(1, 6)}, pages=RICH_PAGES), refs))
    r.append(mk("own:write/attach/incremental", "write.attach", base, {"steps": [one()], "save": inc()},
                out(prefix_of_input=True, attachments=["hello.txt"], at=[{"path": fs + "/EF/F", "stream_decoded": b(data)}]), refs))
    r.append(mk("own:write/attach/empty-name-refused", "write.attach", base, {"steps": [{"do": "attach_file", "name": "", "data": b(b"x")}], "save": full()},
                {"failures": [{"step": 0, "kind": "argument"}], "outputs": [{"attachments": []}]}, refs))
    return r


def catalog_cases() -> list[Spec]:
    r: list[Spec] = []
    refs = ["ISO 32000-2 7.7.2 (document catalog)"]
    rich = RICH()
    outlines = [{"title": f"Chapter {i}", "page": i, "kids": [{"title": "Section", "page": 5, "kids": []}] if i == 2 else []} for i in range(1, 6)]
    exp = dict(pages=RICH_PAGES, outlines=outlines, labels=["i", "ii", "1", "2", "3"], named_dests={f"dest{i}": i for i in range(1, 6)},
               fields=[{"name": f"f{i}", "page": i} for i in range(1, 6)], struct={"types": ["Document"] + ["P"] * 5, "pages": [1, 2, 3, 4, 5]},
               at=[{"path": "Root/ViewerPreferences/HideToolbar", "is": True}, {"path": "Root/ViewerPreferences/DisplayDocTitle", "is": True},
                   {"path": "Root/MarkInfo/Marked", "is": True}, {"path": "Info/Author", "is": {"text": "Kit"}}, {"path": "Root/Metadata/Subtype", "is": {"name": "XML"}}])
    r.append(mk("own:write/catalog/full-save", "write.catalog", rich, {"steps": [], "save": full()}, {"outputs": [{**exp, "same_graph_as_input": True}]}, refs))
    r.append(mk("own:write/catalog/packed-save", "write.catalog", rich, {"steps": [], "save": full({"xref": "stream"})}, {"outputs": [{**exp, "same_graph_as_input": True, "objstm": "some"}]}, refs))
    r.append(mk("own:write/catalog/incremental-save", "write.catalog", rich, {"steps": [info("Title", "t")], "save": inc()}, {"outputs": [{**exp, "prefix_of_input": True}]}, refs))
    r.append(mk("own:write/catalog/old-style-destinations", "write.catalog", pages_doc(3, dests="dict", outlines=True),
                {"steps": [], "save": full()}, {"outputs": [{"named_dests": {"dest1": 1, "dest2": 2, "dest3": 3}, "same_graph_as_input": True}]}, refs))
    return r


def unused_cases() -> list[Spec]:
    r: list[Spec] = []
    refs = ["ISO 32000-2 7.5.1 (file structure)", "ISO 32000-2 7.5.6 (incremental updates)"]
    base = pages_doc(5, info={"Title": "Plain"}, orphan=True)
    n = base.nums
    r.append(mk("own:write/unused/dropped-by-full-save", "write.unused", base, {"steps": [], "save": full()}, out(object_count=14, pages=pg(*PAGES5), same_graph_as_input=True), refs))
    r.append(mk("own:write/unused/replaced-page-content-dropped", "write.unused", base,
                {"steps": [{"do": "stream_set_data", "target": {"page": 0, "path": ["Contents"]}, "data": b(b"BT ET"), "compress": False}], "save": full()},
                out(object_count=14), refs))
    r.append(mk("own:write/unused/deleted-page-objects-dropped", "write.unused", base, {"steps": [{"do": "remove_page", "index": 4}], "save": full()},
                out(object_count=12, pages=pg(*PAGES5[:4])), refs))
    return r


def cases() -> list[Spec]:
    out_: list[Spec] = []
    for f in (encrypt_cases, edit_cases, create_cases, attach_cases, catalog_cases, unused_cases):
        out_ += f()
    return out_
