package main

import (
	"encoding/json"
	"errors"
	"math"

	"recursiveai.org/go/onepdf"
)

func init() {
	register(&operation{name: "inspect", caps: []string{"inspect:diagnostics", "inspect:encryption", "inspect:metadata", "inspect:pages", "inspect:limits", "inspect:interpret"}, run: opInspect})
}

// limitFields maps the kit's limit names to the library's Limits fields.
var limitFields = []struct {
	name string
	get  func(l *onepdf.Limits) *int64
}{
	{"max_objects", func(l *onepdf.Limits) *int64 { return intRef(&l.MaxObjects) }},
	{"max_nesting_depth", func(l *onepdf.Limits) *int64 { return intRef(&l.MaxNesting) }},
	{"max_recursion_depth", func(l *onepdf.Limits) *int64 { return intRef(&l.MaxRecursion) }},
	{"max_decoded_stream_bytes", func(l *onepdf.Limits) *int64 { return &l.MaxDecodedStream }},
	{"max_expansion_ratio", func(l *onepdf.Limits) *int64 { return &l.MaxExpansionRatio }},
	{"expansion_check_threshold", func(l *onepdf.Limits) *int64 { return &l.ExpansionThreshold }},
	{"max_filter_chain_length", func(l *onepdf.Limits) *int64 { return intRef(&l.MaxFilterChain) }},
	{"max_operators_per_page", func(l *onepdf.Limits) *int64 { return intRef(&l.MaxOperators) }},
	{"max_type4_operations", func(l *onepdf.Limits) *int64 { return intRef(&l.MaxFunctionOps) }},
	{"max_image_pixels", func(l *onepdf.Limits) *int64 { return &l.MaxImagePixels }},
	{"max_metadata_bytes", func(l *onepdf.Limits) *int64 { return &l.MaxMetadata }},
	{"max_appearance_items", func(l *onepdf.Limits) *int64 { return intRef(&l.MaxAppearanceItems) }},
	{"max_appearance_text", func(l *onepdf.Limits) *int64 { return intRef(&l.MaxAppearanceText) }},
	{"max_draw_calls_per_page", func(l *onepdf.Limits) *int64 { return intRef(&l.MaxDeviceCalls) }},
	{"max_glyphs_per_page", func(l *onepdf.Limits) *int64 { return intRef(&l.MaxGlyphs) }},
}

// intRef lets the table above treat int fields and int64 fields alike: reads go through
// a copy, so setting is done by setLimit.
func intRef(p *int) *int64 { v := int64(*p); return &v }

func setLimit(l *onepdf.Limits, name string, v int64) {
	switch name {
	case "max_objects":
		l.MaxObjects = int(v)
	case "max_nesting_depth":
		l.MaxNesting = int(v)
	case "max_recursion_depth":
		l.MaxRecursion = int(v)
	case "max_decoded_stream_bytes":
		l.MaxDecodedStream = v
	case "max_expansion_ratio":
		l.MaxExpansionRatio = v
	case "expansion_check_threshold":
		l.ExpansionThreshold = v
	case "max_filter_chain_length":
		l.MaxFilterChain = int(v)
	case "max_operators_per_page":
		l.MaxOperators = int(v)
	case "max_type4_operations":
		l.MaxFunctionOps = int(v)
	case "max_image_pixels":
		l.MaxImagePixels = v
	case "max_metadata_bytes":
		l.MaxMetadata = v
	case "max_appearance_items":
		l.MaxAppearanceItems = int(v)
	case "max_appearance_text":
		l.MaxAppearanceText = int(v)
	case "max_draw_calls_per_page":
		l.MaxDeviceCalls = int(v)
	case "max_glyphs_per_page":
		l.MaxGlyphs = int(v)
	}
}

// inspectOptions reads args.open: strict, password and limits (by the kit's names, or "unrestricted").
func inspectOptions(args map[string]json.RawMessage) ([]onepdf.Option, bool) {
	var open struct {
		Strict   bool                       `json:"strict"`
		Password string                     `json:"password"`
		Limits   map[string]json.RawMessage `json:"limits"`
	}
	json.Unmarshal(args["open"], &open)
	var opts []onepdf.Option
	if open.Strict {
		opts = append(opts, onepdf.WithStrict())
	}
	if open.Password != "" {
		opts = append(opts, onepdf.WithPassword(open.Password))
	}
	if open.Limits != nil {
		var l onepdf.Limits
		for k, raw := range open.Limits {
			if k == "unrestricted" {
				var on bool
				json.Unmarshal(raw, &on)
				if on {
					for _, f := range limitFields {
						setLimit(&l, f.name, -1)
					}
				}
				continue
			}
			var v int64
			if json.Unmarshal(raw, &v) == nil {
				setLimit(&l, k, v)
			}
		}
		opts = append(opts, onepdf.WithLimits(l))
	}
	return opts, open.Strict
}

func opInspect(c *call) result {
	opts, strict := inspectOptions(c.req.Args)
	var doc *onepdf.Document
	var err error
	if src, ok := c.req.Args["source"]; ok {
		// A named source (path, stream, non-seekable) opens through the shared opener.
		open := map[string]json.RawMessage{"source": src}
		var o struct {
			Password string `json:"password"`
		}
		json.Unmarshal(c.req.Args["open"], &o)
		if o.Password != "" {
			open["password"], _ = json.Marshal(o.Password)
		}
		var closeFn func()
		doc, closeFn, err = openFrom(c.input, open)
		if err == nil {
			defer closeFn()
		}
	} else {
		doc, err = onepdf.OpenBytes(c.input, opts...)
		if err == nil {
			defer doc.Close()
		}
	}
	if err != nil {
		return fromError(err)
	}
	res := result{"encrypted": doc.Encrypted(), "trailer": dictBody(doc.Trailer())}
	if v := doc.Version(); v != (onepdf.Version{}) {
		res["version"] = v.String()
	} else {
		res["version"] = nil
	}
	// fail answers an error that matters: in strict mode any damage, always a limit.
	fail := func(err error) result {
		if err != nil && (strict && errors.Is(err, onepdf.ErrFormat) || errors.Is(err, onepdf.ErrLimit)) {
			return fromError(err)
		}
		return nil
	}

	var probe []int
	if json.Unmarshal(c.req.Args["probe"], &probe) == nil && len(probe) == 2 {
		objs := []any{}
		for n := probe[0]; n <= probe[1]; n++ {
			obj, err := doc.Object(n)
			if r := fail(err); r != nil {
				return r
			}
			entry, ok := doc.XRef(n)
			if obj == nil || !ok || entry.Kind == onepdf.EntryFree {
				continue
			}
			e := map[string]any{"number": n, "generation": entry.Generation, "offset": -1, "container": -1, "value": canon(obj)}
			if entry.Kind == onepdf.EntryInUse {
				e["offset"] = entry.Offset
			} else {
				e["container"] = entry.Container
			}
			objs = append(objs, e)
		}
		// A stream whose stored bytes are over the size bound is a limit error for the whole answer.
		for _, o := range objs {
			v := o.(map[string]any)["value"]
			if m, ok := v.(map[string]any); ok {
				if st, ok := m["stream"].(map[string]any); ok {
					if raw, ok := st["raw"].(map[string]any); ok && raw["error"] == "limit" {
						return errorResult("limit", "a stream is larger than the limit")
					}
				}
			}
		}
		res["objects"] = objs
	}
	var resolve []struct {
		Object int    `json:"object"`
		Key    string `json:"key"`
	}
	if json.Unmarshal(c.req.Args["resolve"], &resolve) == nil && resolve != nil {
		out := []any{}
		for _, r := range resolve {
			obj, err := doc.Object(r.Object)
			if rr := fail(err); rr != nil {
				return rr
			}
			var v onepdf.Object
			switch o := obj.(type) {
			case *onepdf.Dict:
				v = doc.Resolve(o.Raw(r.Key))
			case *onepdf.Stream:
				v = doc.Resolve(o.Dict().Raw(r.Key))
			}
			out = append(out, map[string]any{"object": r.Object, "key": r.Key, "value": canon(v)})
		}
		res["resolved"] = out
	}
	var want bool
	if json.Unmarshal(c.req.Args["catalog"], &want); want {
		if cat := doc.Catalog(); cat != nil {
			res["catalog"] = dictBody(cat)
		}
	}
	want = false
	if json.Unmarshal(c.req.Args["pages"], &want); want {
		list := []any{}
		for p := range doc.Pages() {
			m, c := p.MediaBox(), p.CropBox()
			list = append(list, map[string]any{"media_box": []float64{m.X0, m.Y0, m.X1, m.Y1}, "crop_box": []float64{c.X0, c.Y0, c.X1, c.Y1}, "rotate": p.Rotate()})
		}
		pages := list
		if strict {
			if err := doc.StrictError(); err != nil {
				return fromError(err)
			}
		}
		lost := []any{}
		for _, l := range doc.LostPages() {
			e := map[string]any{"index": l.Index, "reason": l.Reason.String(), "object": nil, "parent": nil}
			if l.Object > 0 {
				e["object"] = l.Object
			}
			if l.Parent > 0 {
				e["parent"] = l.Parent
			}
			lost = append(lost, e)
		}
		res["page_count"], res["pages"], res["lost_pages"] = len(pages), list, lost
	}
	want = false
	if json.Unmarshal(c.req.Args["limits"], &want); want {
		l := doc.Limits()
		out := map[string]any{}
		for _, f := range limitFields {
			v := *f.get(&l)
			if v < 0 {
				v = math.MaxInt64
			}
			out[f.name] = v
		}
		res["limits"] = out
	}
	if spec, ok := c.req.Args["interpret"]; ok {
		res["interpret"] = inspectInterpret(doc, spec)
	}
	want = false
	if json.Unmarshal(c.req.Args["metadata"], &want); want {
		m := map[string]any{"present": false, "bytes": 0}
		// The library's XMP reader applies the metadata bound; a packet past it reads as absent.
		if x := doc.XMP(); x != nil {
			m["present"], m["bytes"] = true, len(x.Raw)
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
	if strict {
		if err := doc.StrictError(); err != nil {
			return fromError(err)
		}
	}
	diags := []any{}
	for _, d := range doc.Diagnostics() {
		e := map[string]any{"severity": d.Severity.String(), "message": d.Message, "object": nil, "offset": nil}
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
