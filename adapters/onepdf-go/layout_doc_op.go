package main

import (
	"bytes"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"os"
	"path/filepath"
	"strings"

	"recursiveai.org/go/onepdf"
	"recursiveai.org/go/onepdf/layout"
	"recursiveai.org/go/onepdf/pdfa"
	"recursiveai.org/go/onepdf/pdfua"
)

func init() {
	register(&operation{name: "layout_doc", run: opLayoutDoc})
}

// lcDocSpec is one description with the document-level calls of the case applied.
type lcDocSpec struct {
	desc   map[string]any
	after  []any
	args   map[string]any
	inputs map[string][]byte
	// probe is the probe of the layout being made; probes collects every layout's.
	probe  *lcProbe
	probes []int64
	// pages is what the last render-into-a-writer route reported.
	pages int
}

func (s *lcDocSpec) compose() *lcDoc {
	lcCurrentProbe = &lcProbe{}
	s.probe = lcCurrentProbe
	d := lcCompose(s.desc, s.inputs)
	for _, call := range s.after {
		ca := lcArr(call)
		if len(ca) == 0 {
			lcFail("document call %v", call)
		}
		name, a := lcStr(ca[0]), ca[1:]
		switch name {
		case "title":
			d.opts = append(d.opts, layout.WithTitle(lcStr(a[0])))
			d.desc("title", lcStr(a[0]))
		case "author":
			d.opts = append(d.opts, layout.WithAuthor(lcStr(a[0])))
			d.desc("author", lcStr(a[0]))
		case "subject":
			d.opts = append(d.opts, layout.WithSubject(lcStr(a[0])))
			d.desc("subject", lcStr(a[0]))
		case "keywords":
			d.opts = append(d.opts, layout.WithKeywords(lcStr(a[0])))
			d.desc("keywords", lcStr(a[0]))
		case "set_keywords":
			var ks []string
			for _, k := range lcArr(a[0]) {
				if t := strings.TrimSpace(lcStr(k)); t != "" {
					ks = append(ks, t)
				}
			}
			d.opts = append(d.opts, layout.WithKeywords(strings.Join(ks, ", ")))
			d.desc("keywords", strings.Join(ks, ", "))
		case "language":
			d.opts = append(d.opts, layout.WithLanguage(lcStr(a[0])))
			d.desc("language", lcStr(a[0]))
		case "direction":
			d.doc.Direction = lcDirection(lcStr(a[0]))
			d.desc("direction", lcStr(a[0]))
		case "viewer_preferences":
			d.opts = append(d.opts, layout.WithViewerPreferences(lcViewerPreferences(lcObj(a[0]))))
		default:
			lcFail("document call %s", name)
		}
	}
	return d
}

// desc records a document setting for the read-back model.
func (d *lcDoc) desc(k string, v any) {
	if d.set == nil {
		d.set = map[string]any{}
	}
	d.set[k] = v
}

func lcWriterOptions(w map[string]any, id []byte) []onepdf.WriterOption {
	var o []onepdf.WriterOption
	hasID := false
	for _, k := range sortedKeys(w) {
		v := w[k]
		switch k {
		case "compress_streams":
			o = append(o, onepdf.WithWriterCompression(lcBool(v)))
		case "document_id":
			b, err := hex.DecodeString(lcStr(v))
			if err != nil {
				lcFail("document id %v", v)
			}
			o = append(o, onepdf.WithDocumentID(b))
			hasID = true
		case "display_document_title":
			if lcBool(v) {
				o = append(o, onepdf.WithWriterDisplayTitle())
			}
		case "language":
			o = append(o, onepdf.WithWriterLanguage(lcStr(v)))
		case "version":
			o = append(o, onepdf.WithMinimumVersion(lcVersion(v)))
		case "xref_format":
			if lcStr(v) == "stream" {
				o = append(o, onepdf.WithWriterXRef(onepdf.XRefStream))
			} else {
				o = append(o, onepdf.WithWriterXRef(onepdf.XRefTable))
			}
		case "viewer_preferences":
			o = append(o, onepdf.WithWriterViewerPreferences(lcViewerPreferences(lcObj(v))))
		default:
			lcFail("writer option %s", k)
		}
	}
	if !hasID {
		if id == nil {
			id = lcDocumentID
		}
		o = append(o, onepdf.WithDocumentID(id))
	}
	return o
}

func lcBox(s string) onepdf.PageBox {
	switch s {
	case "media_box":
		return onepdf.MediaBox
	case "crop_box":
		return onepdf.CropBox
	case "bleed_box":
		return onepdf.BleedBox
	case "trim_box":
		return onepdf.TrimBox
	case "art_box":
		return onepdf.ArtBox
	}
	lcFail("page box %q", s)
	return ""
}

func lcViewerPreferences(m map[string]any) onepdf.ViewerPreferences {
	var p onepdf.ViewerPreferences
	b := func(v any) onepdf.Opt[bool] { return onepdf.Opt[bool]{Value: lcBool(v), Valid: true} }
	for _, k := range sortedKeys(m) {
		v := m[k]
		switch k {
		case "hide_toolbar":
			p.HideToolbar = b(v)
		case "hide_menubar":
			p.HideMenubar = b(v)
		case "hide_window_ui":
			p.HideWindowUI = b(v)
		case "fit_window":
			p.FitWindow = b(v)
		case "center_window":
			p.CenterWindow = b(v)
		case "display_doc_title":
			p.DisplayDocTitle = b(v)
		case "pick_tray_by_pdf_size":
			p.PickTrayByPDFSize = b(v)
		case "print_scaling":
			n := map[string]onepdf.PrintScaling{"app_default": onepdf.PrintScalingAppDefault, "none": onepdf.PrintScalingNone}[lcStr(v)]
			p.PrintScaling = onepdf.Opt[onepdf.PrintScaling]{Value: n, Valid: true}
		case "duplex":
			n := map[string]onepdf.Duplex{"simplex": onepdf.DuplexSimplex, "duplex_flip_short_edge": onepdf.DuplexFlipShortEdge, "duplex_flip_long_edge": onepdf.DuplexFlipLongEdge}[lcStr(v)]
			p.Duplex = onepdf.Opt[onepdf.Duplex]{Value: n, Valid: true}
		case "num_copies":
			p.NumCopies = onepdf.Opt[int]{Value: lcInt(v), Valid: true}
		case "print_page_range":
			for _, r := range lcArr(v) {
				a := lcArr(r)
				p.PrintPageRange = append(p.PrintPageRange, [2]int{lcInt(a[0]), lcInt(a[1])})
			}
		case "view_area":
			p.ViewArea = onepdf.Opt[onepdf.PageBox]{Value: lcBox(lcStr(v)), Valid: true}
		case "view_clip":
			p.ViewClip = onepdf.Opt[onepdf.PageBox]{Value: lcBox(lcStr(v)), Valid: true}
		case "print_area":
			p.PrintArea = onepdf.Opt[onepdf.PageBox]{Value: lcBox(lcStr(v)), Valid: true}
		case "print_clip":
			p.PrintClip = onepdf.Opt[onepdf.PageBox]{Value: lcBox(lcStr(v)), Valid: true}
		default:
			lcFail("viewer preference %s", k)
		}
	}
	return p
}

// produce writes one layout of the spec through the chosen route.
func (s *lcDocSpec) produce(route string, id []byte) ([]byte, []layout.Diagnostic, error) {
	d := s.compose()
	wo := lcWriterOptions(lcObj(s.args["writer"]), id)
	opts := append([]layout.PDFOption{}, d.opts...)
	if vp := lcObj(s.desc["viewer_preferences"]); vp != nil {
		opts = append(opts, layout.WithViewerPreferences(lcViewerPreferences(vp)))
	}
	opts = append(opts, layout.WithWriterOptions(wo...))
	save := lcSaveOptions(lcObj(s.args["save"]))
	switch route {
	case "pdf_document", "pdf_document_save":
		doc, diags, err := d.doc.PDF(opts...)
		if err != nil {
			return nil, diags, err
		}
		var buf bytes.Buffer
		if route == "pdf_document_save" {
			err = doc.Save(&buf, save...)
		} else {
			err = doc.Save(&buf, onepdf.WithDocumentID(lcDocumentID))
		}
		return buf.Bytes(), diags, err
	case "render_document":
		target, err := onepdf.New(onepdf.WithEditing())
		if err != nil {
			return nil, nil, err
		}
		if err := target.InsertBlankPage(0, 100, 100); err != nil {
			return nil, nil, err
		}
		before := target.PageCount()
		diags, err := d.doc.AppendToDocument(target, opts...)
		if err != nil {
			return nil, diags, err
		}
		s.pages = target.PageCount() - before
		var buf bytes.Buffer
		err = target.Save(&buf, onepdf.WithDocumentID(lcDocumentID))
		return buf.Bytes(), diags, err
	case "save_options":
		opts = append(opts, layout.WithSaveOptions(save...))
		route = "bytes"
	}
	if len(save) > 0 {
		opts = append(opts, layout.WithSaveOptions(save...))
	}
	switch route {
	case "bytes", "stream", "path":
		var buf bytes.Buffer
		diags, err := d.doc.WritePDF(&lcCount{&buf, s.probe}, opts...)
		s.probes = append(s.probes, s.probe.rec...)
		if err != nil {
			return nil, diags, err
		}
		if route == "path" {
			dir, derr := os.MkdirTemp("", "kit-layout-")
			if derr != nil {
				return nil, diags, derr
			}
			defer os.RemoveAll(dir)
			p := filepath.Join(dir, "out.pdf")
			if werr := os.WriteFile(p, buf.Bytes(), 0o600); werr != nil {
				return nil, diags, werr
			}
			b, rerr := os.ReadFile(p)
			return b, diags, rerr
		}
		return buf.Bytes(), diags, nil
	case "render_writer":
		var buf bytes.Buffer
		w := onepdf.NewDocumentWriter(&buf, wo...)
		diags, err := d.doc.RenderPDF(w, opts...)
		if err != nil {
			return nil, diags, err
		}
		s.pages = w.PageCount()
		if err := w.Finish(); err != nil {
			return nil, diags, err
		}
		return buf.Bytes(), diags, nil
	}
	lcFail("output route %s", route)
	return nil, nil, nil
}

func opLayoutDoc(c *call) result {
	return lcRun(func() result {
		a := lcArgs(c)
		spec := &lcDocSpec{desc: lcObj(a["document"]), after: lcArr(a["after"]), args: a, inputs: lcInputs(c)}
		route := lcStr(a["output"])
		if route == "" {
			route = "bytes"
		}
		var res result
		func() {
			defer func() {
				if r := recover(); r != nil {
					if e, ok := r.(lcError); ok {
						res = lcRefused(e.err)
						return
					}
					panic(r)
				}
			}()
			first, diags, err := spec.produce(route, nil)
			if err != nil {
				res = lcRefused(err)
				return
			}
			second, _, err := spec.produce(route, nil)
			if err != nil {
				res = lcRefused(err)
				return
			}
			out := result{"pdf": base64.StdEncoding.EncodeToString(first), "pdf_again": base64.StdEncoding.EncodeToString(second),
				"pages_returned": spec.pages, "probe": spec.probes}
			if oid := lcStr(a["other_id"]); oid != "" {
				b, herr := hex.DecodeString(oid)
				if herr != nil {
					lcFail("other id")
				}
				other, _, err := spec.produce(route, b)
				if err != nil {
					res = lcRefused(err)
					return
				}
				out["pdf_other_id"] = base64.StdEncoding.EncodeToString(other)
			}
			ds := []any{}
			for _, d := range diags {
				ds = append(ds, map[string]any{"path": d.Path, "message": d.Message})
			}
			out["diagnostics"] = ds
			out["model"] = lcModel(spec)
			res = out
		}()
		return res
	})
}

// lcRefused answers a refusal with its element path and sizes.
func lcRefused(err error) result {
	var oe *layout.OverflowError
	fin := func(v float64) float64 {
		if v != v || v > 1e300 || v < -1e300 {
			return -1
		}
		return v
	}
	switch {
	case errors.As(err, &oe):
		return result{"refused": map[string]any{"kind": "layout", "path": oe.Path, "available_width": fin(oe.AvailW), "available_height": fin(oe.AvailH),
			"requested_width": fin(oe.NeedW), "requested_height": fin(oe.NeedH), "message": err.Error()}}
	case errors.Is(err, layout.ErrFontNotRegistered):
		return result{"refused": map[string]any{"kind": "font_not_registered", "message": err.Error()}}
	case errors.Is(err, layout.ErrLimit), errors.Is(err, layout.ErrNoProgress):
		return result{"refused": map[string]any{"kind": "layout", "path": "", "message": err.Error()}}
	case errors.Is(err, layout.ErrInvalid), errors.Is(err, onepdf.ErrArgument):
		return result{"refused": map[string]any{"kind": "argument", "message": err.Error()}}
	}
	return result{"refused": map[string]any{"kind": "pdf", "message": err.Error()}}
}

// lcModel reads the document back as the suite's model: what the description set, with the library's defaults.
func lcModel(s *lcDocSpec) map[string]any {
	d := lcCompose(s.desc, s.inputs)
	set := func(k string) any {
		var out any
		found := false
		for _, call := range s.after {
			ca := lcArr(call)
			switch name := lcStr(ca[0]); {
			case name == "set_keywords" && k == "keywords":
				var ks []string
				for _, x := range lcArr(ca[1]) {
					if t := strings.TrimSpace(lcStr(x)); t != "" {
						ks = append(ks, t)
					}
				}
				out, found = nil, true
				if len(ks) > 0 {
					out = strings.Join(ks, ", ")
				}
			case name == k:
				out, found = lcStr(ca[1]), true
			}
		}
		if found {
			return out
		}
		if v, ok := s.desc[k]; ok {
			if k == "keywords" {
				if a, isList := v.([]any); isList && len(a) == 1 {
					v = a[0]
				}
				if kw := lcKeywords(v); kw != "" {
					return kw
				}
				return nil
			}
			return v
		}
		return nil
	}
	dir := func(v any) any {
		switch lcStr(v) {
		case "right_to_left", "rtl":
			return "RightToLeft"
		case "left_to_right", "ltr":
			return "LeftToRight"
		}
		return nil
	}
	docDir := dir(set("direction"))
	if docDir == nil {
		docDir = "LeftToRight"
	}
	opts := lcObj(s.desc["options"])
	optNum := func(k string, def int) int {
		if v, ok := opts[k]; ok {
			return lcInt(v)
		}
		return def
	}
	widows, orphans := 2, 2
	if wo := lcArr(s.desc["widows_and_orphans"]); len(wo) == 2 {
		widows, orphans = lcInt(wo[0]), lcInt(wo[1])
	}
	widows, orphans = optNum("widows", widows), optNum("orphans", orphans)
	maxPages := 100000
	if v, ok := s.desc["max_pages"]; ok {
		maxPages = lcInt(lcUnwrap(v))
	}
	maxPages = optNum("max_pages", maxPages)
	mode := "Greedy"
	if lcStr(s.desc["line_breaking"]) == "knuth_plass" || lcStr(opts["line_break_mode"]) == "knuth_plass" {
		mode = "KnuthPlass"
	}
	tagged := true
	if v, ok := s.desc["tagged"]; ok {
		tagged = lcBool(lcUnwrap(v))
	}
	if v, ok := opts["tagged"]; ok {
		tagged = lcBool(lcUnwrap(v))
	}
	var toc any
	if v, ok := opts["table_of_contents"]; ok {
		toc = lcBool(v)
	}
	pages := []any{}
	for _, p := range lcArr(s.desc["pages"]) {
		pm := lcObj(p)
		w, h := layout.A4.W, layout.A4.H
		if sz, has := pm["size"]; has {
			ps := lcPageSize(sz)
			w, h = ps.W, ps.H
		}
		orient := "Portrait"
		if lcBool(pm["landscape"]) {
			orient = "Landscape"
			if w < h {
				w, h = h, w
			}
		} else if lcBool(pm["portrait"]) && w > h {
			w, h = h, w
		}
		if h < w && !lcBool(pm["landscape"]) {
			orient = "Portrait"
		}
		margin := []any{36.0, 36.0, 36.0, 36.0}
		if mv, has := pm["margin"]; has {
			ma, ok := mv.([]any)
			if !ok {
				ma = []any{mv}
			}
			in := lcInsets(ma)
			margin = []any{in.Top, in.Right, in.Bottom, in.Left}
		}
		var sn any
		if v, ok := pm["start_number"]; ok {
			sn = max(lcInt(v), 1)
		}
		var prefix any
		if v, ok := pm["label_prefix"]; ok {
			prefix = lcStr(v)
		}
		ns := map[string]string{"": "Arabic", "arabic": "Arabic", "lower_letters": "LowerLetters", "upper_letters": "UpperLetters",
			"lower_roman": "LowerRoman", "upper_roman": "UpperRoman"}[lcStr(pm["number_style"])]
		has := func(k string) bool { return lcHas(pm, k) }
		pages = append(pages, map[string]any{"width": w, "height": h, "orientation": orient, "margin": margin, "direction": dir(pm["direction"]),
			"start_number": sn, "number_style": ns, "label_prefix": prefix,
			"header": has("header"), "footer": has("footer"), "first_header": has("first_page_header"), "first_footer": has("first_page_footer"),
			"even_header": has("even_page_header"), "even_footer": has("even_page_footer"), "background": has("background"),
			"foreground": has("foreground"), "content": has("content"), "print": has("print")})
	}
	_ = d
	return map[string]any{
		"document": map[string]any{"title": set("title"), "author": set("author"), "subject": set("subject"), "keywords": set("keywords"),
			"language": set("language"), "direction": docDir, "print": lcHas(s.desc, "print"), "viewer_preferences": lcHas(s.desc, "viewer_preferences") || lcAfter(s, "viewer_preferences")},
		"options": map[string]any{"tagged": tagged, "max_pages": maxPages, "widows": widows, "orphans": orphans, "line_break_mode": mode,
			"debug": lcBool(lcUnwrap(s.desc["debug"])) || lcBool(opts["debug"]), "table_of_contents": toc},
		"pages": pages,
	}
}

// lcSaveOptions reads the core save options of a case.
func lcSaveOptions(m map[string]any) []onepdf.SaveOption {
	var o []onepdf.SaveOption
	for _, k := range sortedKeys(m) {
		v := m[k]
		switch k {
		case "pdf_a":
			var pa []pdfa.Option
			if sm := lcObj(v); sm != nil {
				if lcStr(sm["part"]) == "part3" {
					pa = append(pa, pdfa.WithPart(pdfa.Part3))
				}
				switch lcStr(sm["conformance"]) {
				case "u":
					pa = append(pa, pdfa.WithConformance(pdfa.ConformanceU))
				case "a":
					pa = append(pa, pdfa.WithConformance(pdfa.ConformanceA))
				}
				pa = append(pa, pdfa.WithLanguage(lcStr(sm["language"])))
			}
			o = append(o, pdfa.WithPDFA(pa...))
		case "pdf_ua":
			var ua []pdfua.Option
			if sm := lcObj(v); sm != nil {
				if lcStr(sm["part"]) == "part2" {
					ua = append(ua, pdfua.WithPart(pdfua.Part2))
				}
				ua = append(ua, pdfua.WithLanguage(lcStr(sm["language"])))
			}
			o = append(o, pdfua.WithPDFUA(ua...))
		case "compress_streams":
			o = append(o, onepdf.WithCompressedStreams(lcBool(v)))
		case "document_id":
			b, err := hex.DecodeString(lcStr(v))
			if err != nil {
				lcFail("document id %v", v)
			}
			o = append(o, onepdf.WithDocumentID(b))
		case "minimum_version":
			o = append(o, onepdf.WithMinimumVersion(lcVersion(v)))
		case "use_object_streams":
			o = append(o, onepdf.WithObjectStreams(lcBool(v)))
		case "xref_format":
			if lcStr(v) == "stream" {
				o = append(o, onepdf.WithXRefFormat(onepdf.XRefStream))
			} else {
				o = append(o, onepdf.WithXRefFormat(onepdf.XRefTable))
			}
		case "encryption":
			if lcStr(v) == "set" {
				ne := lcObj(m["new_encryption"])
				cipher := onepdf.CipherAES128
				switch lcStr(ne["cipher"]) {
				case "aes256":
					cipher = onepdf.CipherAES256
				case "rc4":
					cipher = onepdf.CipherRC4
				}
				var eo []onepdf.EncryptOption
				if p, has := ne["permissions"]; has && p != nil {
					raw, _ := json.Marshal(p)
					perm, err := parsePermissions(raw)
					if err != nil {
						lcFail("permissions %v", p)
					}
					eo = append(eo, onepdf.WithPermissions(perm))
				}
				if em, has := ne["encrypt_metadata"]; has && !lcBool(em) {
					eo = append(eo, onepdf.WithClearMetadata())
				}
				o = append(o, onepdf.WithEncryption(cipher, lcStr(ne["user_password"]), lcStr(ne["owner_password"]), eo...))
			} else if lcStr(v) == "remove" {
				o = append(o, onepdf.WithoutEncryption())
			}
		case "new_encryption":
		default:
			lcFail("save option %s", k)
		}
	}
	return o
}

// lcAfter reports whether a call of that name was made on the document after composing.
func lcAfter(s *lcDocSpec, name string) bool {
	for _, call := range s.after {
		if ca := lcArr(call); len(ca) > 0 && lcStr(ca[0]) == name {
			return true
		}
	}
	return false
}

// lcVersion reads a version such as "1.7" from a case.
func lcVersion(v any) onepdf.Version {
	ver, err := onepdf.ParseVersion(lcStr(v))
	if err != nil {
		lcFail("version %v", v)
	}
	return ver
}
