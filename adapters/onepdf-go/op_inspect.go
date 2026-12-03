package main

import (
	"encoding/json"

	"recursiveai.org/go/onepdf"
)

func init() {
	register(&operation{name: "inspect", caps: []string{"inspect:diagnostics", "inspect:encryption", "inspect:metadata"}, run: opInspect})
}

// opInspect opens the file with args.open and reports what the library reads: version, trailer,
// the objects in args.probe, the metadata stream, the encryption parameters, access and
// permissions, and the diagnostics (docs/suite-decrypt.md).
func opInspect(c *call) result {
	open := map[string]json.RawMessage{}
	json.Unmarshal(c.req.Args["open"], &open)
	if open == nil {
		open = map[string]json.RawMessage{}
	}
	if src, ok := c.req.Args["source"]; ok {
		open["source"] = src
	}
	doc, closeFn, err := openFrom(c.input, open)
	if err != nil {
		return fromError(err)
	}
	defer closeFn()
	res := result{"encrypted": doc.Encrypted(), "trailer": dictBody(doc.Trailer())}
	if v := doc.Version(); v != "" {
		res["version"] = v
	} else {
		res["version"] = nil
	}
	var probe []int
	json.Unmarshal(c.req.Args["probe"], &probe)
	if len(probe) == 2 {
		res["objects"] = objectsIn(doc, nil, probe[0], probe[1])
	} else {
		res["objects"] = []any{}
	}
	var want bool
	if json.Unmarshal(c.req.Args["metadata"], &want); want {
		m := map[string]any{"present": false, "bytes": 0}
		if cat := doc.Catalog(); cat != nil {
			if s := cat.Stream("Metadata"); s != nil {
				b, _ := s.Decode()
				m["present"], m["bytes"] = true, len(b)
			}
		}
		res["metadata"] = m
	}
	if e, ok := doc.Encryption(); ok {
		enc := map[string]any{
			"version": e.Version, "revision": e.Revision, "key_bits": e.KeyBits,
			"cipher": e.Cipher.String(), "encrypt_metadata": e.EncryptMetadata,
			"raw_permissions": e.RawPermissions, "perms_valid": nil,
		}
		if e.HasPerms {
			enc["perms_valid"] = e.PermsValid
		}
		res["encryption"] = enc
	}
	p := doc.Permissions()
	res["access"] = doc.Access().String()
	res["permissions"] = map[string]any{
		"print": p.Has(onepdf.PermPrint), "modify": p.Has(onepdf.PermModify), "copy": p.Has(onepdf.PermCopy),
		"annotate": p.Has(onepdf.PermAnnotate), "fill_forms": p.Has(onepdf.PermFillForms),
		"accessibility": p.Has(onepdf.PermAccessibility), "assemble": p.Has(onepdf.PermAssemble),
		"print_high": p.Has(onepdf.PermPrintHighQuality),
	}
	diags := []any{}
	for _, d := range doc.Diagnostics() {
		e := map[string]any{"severity": "warning", "object": nil, "offset": nil, "message": d.Message}
		if d.Severity == onepdf.DiagError {
			e["severity"] = "error"
		}
		if d.Object > 0 {
			e["object"] = d.Object
		}
		if d.Offset >= 0 {
			e["offset"] = d.Offset
		}
		diags = append(diags, e)
	}
	res["diagnostics"] = diags
	return res
}
