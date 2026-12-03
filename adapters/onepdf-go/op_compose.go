package main

import (
	"bytes"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"math"
	"strings"

	"recursiveai.org/go/onepdf"
	"recursiveai.org/go/onepdf/device"
)

func init() {
	register(&operation{name: "compose", run: opCompose})
}

// csScript runs the steps of a compose request (docs/suite-create.md): content
// creation calls on a document or the streaming writer, then a save.
type csScript struct {
	c        *call
	args     map[string]json.RawMessage
	docs     map[string]*onepdf.Document
	vars     map[string]any
	w        *onepdf.DocumentWriter
	out      *csSink
	page     *onepdf.StreamPage
	lastPage *onepdf.StreamPage
	finished bool
	failures []map[string]any
	unsup    string
}

// csSink is the writer's output; it notes whether the library closed it.
type csSink struct {
	bytes.Buffer
	closed bool
}

func (s *csSink) Close() error { s.closed = true; return nil }

// csImage is an image taken from a page through a device.
type csImage struct {
	stream *onepdf.Stream // nil for an inline image
	inline bool
	name   string
}

type csUnsupported string

func (e csUnsupported) Error() string { return string(e) }

func opCompose(c *call) result {
	s := &csScript{c: c, args: c.req.Args, docs: map[string]*onepdf.Document{}, vars: map[string]any{}}
	var wopts json.RawMessage = c.req.Args["writer"]
	if len(wopts) > 0 && string(wopts) != "null" {
		var err error
		if s.w, s.out, err = csNewWriter(wopts); err != nil {
			return fromError(err)
		}
	} else {
		var create bool
		json.Unmarshal(c.req.Args["create"], &create)
		var d *onepdf.Document
		var err error
		if create {
			d, err = onepdf.New()
		} else {
			d, err = onepdf.OpenBytes(c.input, onepdf.WithEditing())
		}
		if err != nil {
			return fromError(err)
		}
		s.docs["main"] = d
	}
	var steps []map[string]any
	dec := json.NewDecoder(bytes.NewReader(c.req.Args["steps"]))
	dec.UseNumber()
	dec.Decode(&steps)
	reports := make([]any, 0, len(steps))
	for i, st := range steps {
		report := map[string]any{}
		err := s.step(st, report)
		if err != nil {
			var un csUnsupported
			if errors.As(err, &un) {
				return unsupported(string(un))
			}
			kind, ok := csFailureKind(err)
			if !ok {
				return result{"status": "crash", "detail": fmt.Sprintf("step %d: %v", i, err)}
			}
			s.fail(i, kind, err)
		}
		reports = append(reports, report)
	}
	outputs, res := s.saveAll(len(steps))
	if res != nil {
		return res
	}
	if s.failures == nil {
		s.failures = []map[string]any{}
	}
	return result{"steps": reports, "failures": s.failures, "outputs": outputs}
}

func csFailureKind(err error) (string, bool) {
	var fe *onepdf.FontEmbedError
	if errors.As(err, &fe) {
		if fe.Reason == onepdf.EmbedProgramForbidsEmbedding {
			return "rights", true
		}
		return "other", true
	}
	if errors.Is(err, onepdf.ErrUnsupported) {
		return "other", true
	}
	return failureKind(err)
}

func (s *csScript) fail(step int, kind string, err error) {
	msg := err.Error()
	if len(msg) > 300 {
		msg = msg[:300]
	}
	s.failures = append(s.failures, map[string]any{"step": step, "kind": kind, "message": msg})
}

func csNewWriter(raw json.RawMessage) (*onepdf.DocumentWriter, *csSink, error) {
	var o struct {
		Language     string          `json:"language"`
		Version      string          `json:"version"`
		DisplayTitle bool            `json:"display_document_title"`
		Compress     *bool           `json:"compress"`
		LeaveOpen    bool            `json:"leave_open"`
		Xref         string          `json:"xref"`
		DocumentID   string          `json:"document_id"`
		Prefs        json.RawMessage `json:"viewer_preferences"`
		Limits       *struct {
			MaxObjects int `json:"max_objects"`
		} `json:"limits"`
	}
	if err := json.Unmarshal(raw, &o); err != nil {
		return nil, nil, err
	}
	var opts []onepdf.WriterOption
	if o.Language != "" {
		opts = append(opts, onepdf.WithWriterLanguage(o.Language))
	}
	if o.Version != "" {
		ver, err := onepdf.ParseVersion(o.Version)
		if err != nil {
			return nil, nil, err
		}
		opts = append(opts, onepdf.WithMinimumVersion(ver))
	}
	if o.DisplayTitle {
		opts = append(opts, onepdf.WithWriterDisplayTitle())
	}
	if o.Compress != nil {
		opts = append(opts, onepdf.WithWriterCompression(*o.Compress))
	}
	if !o.LeaveOpen {
		opts = append(opts, onepdf.WithWriterCloseOutput())
	}
	switch o.Xref {
	case "table":
		opts = append(opts, onepdf.WithWriterXRef(onepdf.XRefTable))
	case "stream":
		opts = append(opts, onepdf.WithWriterXRef(onepdf.XRefStream))
	}
	if o.DocumentID != "" {
		id, err := hex.DecodeString(o.DocumentID)
		if err != nil {
			return nil, nil, fmt.Errorf("%w: document id", onepdf.ErrArgument)
		}
		opts = append(opts, onepdf.WithDocumentID(id))
	}
	if len(o.Prefs) > 0 && string(o.Prefs) != "null" {
		var p struct {
			HideToolbar     *bool  `json:"hide_toolbar"`
			FitWindow       *bool  `json:"fit_window"`
			CenterWindow    *bool  `json:"center_window"`
			NumCopies       *int   `json:"num_copies"`
			PrintScaling    string `json:"print_scaling"`
			DisplayDocTitle *bool  `json:"display_doc_title"`
		}
		json.Unmarshal(o.Prefs, &p)
		var vp onepdf.ViewerPreferences
		set := func(dst *onepdf.Opt[bool], v *bool) {
			if v != nil {
				*dst = onepdf.Opt[bool]{Value: *v, Valid: true}
			}
		}
		set(&vp.HideToolbar, p.HideToolbar)
		set(&vp.FitWindow, p.FitWindow)
		set(&vp.CenterWindow, p.CenterWindow)
		set(&vp.DisplayDocTitle, p.DisplayDocTitle)
		if p.NumCopies != nil {
			vp.NumCopies = onepdf.Opt[int]{Value: *p.NumCopies, Valid: true}
		}
		switch strings.ToLower(strings.ReplaceAll(p.PrintScaling, "_", "")) {
		case "none":
			vp.PrintScaling = onepdf.Opt[onepdf.PrintScaling]{Value: onepdf.PrintScalingNone, Valid: true}
		case "appdefault":
			vp.PrintScaling = onepdf.Opt[onepdf.PrintScaling]{Value: onepdf.PrintScalingAppDefault, Valid: true}
		}
		opts = append(opts, onepdf.WithWriterViewerPreferences(vp))
	}
	if o.Limits != nil {
		l := onepdf.DefaultLimits()
		l.MaxObjects = o.Limits.MaxObjects
		opts = append(opts, onepdf.WithLimits(l))
	}
	sink := &csSink{}
	return onepdf.NewDocumentWriter(sink, opts...), sink, nil
}

// ---- readers --------------------------------------------------------------------------------------

func csHas(m map[string]any, k string) bool { v, ok := m[k]; return ok && v != nil }

func csStr(m map[string]any, k string) string {
	s, _ := m[k].(string)
	return s
}

func csNum(v any) float64 {
	switch x := v.(type) {
	case json.Number:
		f, _ := x.Float64()
		return f
	case string:
		switch x {
		case "Infinity":
			return math.Inf(1)
		case "-Infinity":
			return math.Inf(-1)
		}
		return math.NaN()
	case float64:
		return x
	}
	return 0
}

func csF(m map[string]any, k string) float64 { return csNum(m[k]) }

func csInt(m map[string]any, k string) int { return int(csF(m, k)) }

func csNums(v any) []float64 {
	a, _ := v.([]any)
	out := make([]float64, len(a))
	for i, x := range a {
		out[i] = csNum(x)
	}
	return out
}

func csBool(m map[string]any, k string, def bool) bool {
	if b, ok := m[k].(bool); ok {
		return b
	}
	return def
}

func csMap(m map[string]any, k string) map[string]any {
	x, _ := m[k].(map[string]any)
	return x
}

func csRect(v any) onepdf.Rect {
	n := csNums(v)
	for len(n) < 4 {
		n = append(n, 0)
	}
	return onepdf.Rect{X0: n[0], Y0: n[1], X1: n[2], Y1: n[3]}
}

func csEnumKey(s string) string { return strings.ToLower(strings.ReplaceAll(s, "_", "")) }

func (s *csScript) file(name string) ([]byte, error) {
	enc, ok := s.c.req.Inputs[name]
	if !ok {
		return nil, fmt.Errorf("%w: no input file %q", onepdf.ErrArgument, name)
	}
	return base64.StdEncoding.DecodeString(enc)
}

func (s *csScript) doc(m map[string]any) (*onepdf.Document, error) {
	name := "main"
	if csHas(m, "doc") {
		name = csStr(m, "doc")
	}
	d := s.docs[name]
	if d == nil {
		return nil, fmt.Errorf("%w: no document %q", onepdf.ErrArgument, name)
	}
	return d, nil
}

func (s *csScript) font(m map[string]any, k string) (onepdf.CreatedFont, error) {
	f, ok := s.vars[csStr(m, k)].(onepdf.CreatedFont)
	if !ok {
		return nil, fmt.Errorf("%w: no font %q", onepdf.ErrArgument, csStr(m, k))
	}
	return f, nil
}

func (s *csScript) store(m map[string]any, v any) {
	if csHas(m, "as") {
		s.vars[csStr(m, "as")] = v
	}
}

// ---- steps ----------------------------------------------------------------------------------------

func (s *csScript) step(m map[string]any, rep map[string]any) error {
	op := csStr(m, "do")
	switch op {
	case "new_doc":
		d, err := onepdf.New()
		if err != nil {
			return err
		}
		s.docs[csStr(m, "as")] = d
	case "blank_page":
		d, err := s.doc(m)
		if err != nil {
			return err
		}
		idx := d.PageCount()
		if csHas(m, "index") {
			idx = csInt(m, "index")
		}
		if err := d.InsertBlankPage(idx, csF(m, "width"), csF(m, "height")); err != nil {
			return err
		}
		pg, err := d.Page(idx)
		if err != nil {
			return err
		}
		if csHas(m, "rotate") {
			if err := pg.Dict().Set("Rotate", onepdf.Int(csInt(m, "rotate"))); err != nil {
				return err
			}
		}
		if csHas(m, "user_unit") {
			if err := pg.Dict().Set("UserUnit", onepdf.Real(csF(m, "user_unit"))); err != nil {
				return err
			}
		}
		if csHas(m, "crop") {
			r := csNums(m["crop"])
			a := onepdf.NewArray()
			for _, v := range r {
				a.Append(onepdf.Real(v))
			}
			if err := pg.Dict().Set("CropBox", a); err != nil {
				return err
			}
		}
	case "std_font":
		var f onepdf.CreatedFont
		var err error
		if s.w != nil {
			var sf onepdf.StandardFont
			if sf, err = onepdf.ParseStandardFont(csStr(m, "name")); err == nil {
				f, err = s.w.AddStandardFont(sf)
			}
		} else {
			var d *onepdf.Document
			if d, err = s.doc(m); err == nil {
				var sf onepdf.StandardFont
				if sf, err = onepdf.ParseStandardFont(csStr(m, "name")); err == nil {
					f, err = d.AddStandardFont(sf)
				}
			}
		}
		if err != nil {
			return err
		}
		s.store(m, f)
		rep["base_font"], rep["ascent"], rep["descent"] = f.BaseFontName(), f.Ascent(), f.Descent()
		if csHas(m, "measure") {
			var out []float64
			for _, x := range m["measure"].([]any) {
				mm := x.(map[string]any)
				out = append(out, f.MeasureText(csStr(mm, "text"), csF(mm, "size")))
			}
			rep["measured"] = out
		}
	case "font", "font_source":
		data, err := s.file(csStr(m, "file"))
		if err != nil {
			return err
		}
		face := 0
		if csHas(m, "face_index") {
			face = csInt(m, "face_index")
		}
		ff, err := onepdf.OpenFontFile(data, face)
		if err != nil {
			return err
		}
		var opts []onepdf.EmbedOption
		if csHas(m, "subset") {
			opts = append(opts, onepdf.WithSubsetting(csBool(m, "subset", true)))
		}
		if csHas(m, "base_font_name") {
			opts = append(opts, onepdf.WithBaseFontName(csStr(m, "base_font_name")))
		}
		if csBool(m, "ignore_restrictions", false) {
			opts = append(opts, onepdf.WithIgnoreEmbeddingRestrictions())
		}
		var f onepdf.CreatedFont
		if s.w != nil {
			f, err = s.w.AddFont(ff, opts...)
		} else {
			var d *onepdf.Document
			if d, err = s.doc(m); err == nil {
				f, err = d.AddFont(ff, opts...)
			}
		}
		if err != nil {
			return err
		}
		s.store(m, f)
		rep["base_font"], rep["ascent"], rep["descent"] = f.BaseFontName(), f.Ascent(), f.Descent()
		if csHas(m, "measure") {
			var out []float64
			for _, x := range m["measure"].([]any) {
				mm := x.(map[string]any)
				out = append(out, f.MeasureText(csStr(mm, "text"), csF(mm, "size")))
			}
			rep["measured"] = out
		}
	case "jpeg", "png", "raw_image":
		return s.image(op, m, rep)
	case "gradient":
		g, err := csGradient(m)
		if err != nil {
			return err
		}
		s.store(m, g)
	case "draw":
		return s.draw(m, rep)
	case "text_stamp":
		d, err := s.doc(m)
		if err != nil {
			return err
		}
		f, err := s.font(m, "font")
		if err != nil {
			return err
		}
		return d.AddTextStamp(csStr(m, "text"), f, csF(m, "size"), append(csStampOptions(m), onepdf.WithStampPages(csPages(m)...))...)
	case "image_stamp":
		d, err := s.doc(m)
		if err != nil {
			return err
		}
		im, ok := s.vars[csStr(m, "image")].(*onepdf.CreatedImage)
		if !ok {
			return fmt.Errorf("%w: no image %q", onepdf.ErrArgument, csStr(m, "image"))
		}
		return d.AddImageStamp(im, csF(m, "width"), csF(m, "height"), append(csStampOptions(m), onepdf.WithStampPages(csPages(m)...))...)
	case "diagnostics":
		d, err := s.doc(m)
		if err != nil {
			return err
		}
		rep["diagnostics"] = csDiagnostics(d.Diagnostics())
	case "set_info":
		if s.w != nil {
			return s.w.SetInfo(csStr(m, "key"), csStr(m, "value"))
		}
	case "open_doc":
		data, err := s.file(csStr(m, "file"))
		if err != nil {
			return err
		}
		var opts []onepdf.Option
		if csBool(m, "editing", false) {
			opts = append(opts, onepdf.WithEditing())
		}
		d, err := onepdf.OpenBytes(data, opts...)
		if err != nil {
			return err
		}
		s.docs[csStr(m, "as")] = d
	case "capture_image":
		return s.captureImage(m, rep)
	case "page_state":
		p := s.page
		if p == nil {
			p = s.lastPage
		}
		if p == nil {
			return fmt.Errorf("%w: no page", onepdf.ErrNotEditable)
		}
		rep["width"], rep["height"], rep["page_index"] = p.Width(), p.Height(), p.PageIndex()
		rep["is_committed"], rep["reference"] = p.IsCommitted(), p.Reference().Number
	default:
		if ok, err := s.writerStep(op, m, rep); ok {
			return err
		}
		return fmt.Errorf("%w: unknown step %s", onepdf.ErrArgument, op)
	}
	return nil
}

func csPages(m map[string]any) []int {
	a, _ := m["pages"].([]any)
	out := make([]int, len(a))
	for i, v := range a {
		out[i] = int(csNum(v))
	}
	return out
}

func csDiagnostics(ds []onepdf.Diagnostic) []any {
	out := []any{}
	for _, d := range ds {
		out = append(out, map[string]any{"severity": d.Severity.String(), "message": d.Message})
	}
	return out
}

func csStampOptions(m map[string]any) []onepdf.StampOption {
	o := csMap(m, "options")
	if o == nil {
		return nil
	}
	so := []onepdf.StampOption{onepdf.WithStampOpacity(csF(o, "opacity")), onepdf.WithStampRotation(csF(o, "rotation"))}
	if csHas(o, "center_x") {
		so = append(so, onepdf.WithStampCenterX(csF(o, "center_x")))
	}
	if csHas(o, "center_y") {
		so = append(so, onepdf.WithStampCenterY(csF(o, "center_y")))
	}
	if csHas(o, "color") {
		c := csNums(o["color"])
		if len(c) >= 3 {
			so = append(so, onepdf.WithStampColor(c[0], c[1], c[2]))
		}
	}
	if csHas(o, "blend") {
		so = append(so, onepdf.WithStampBlend(csBlend(csStr(o, "blend"))))
	}
	if csEnumKey(csStr(o, "placement")) == "underlay" || csEnumKey(csStr(o, "placement")) == "under" {
		so = append(so, onepdf.WithStampPlacement(onepdf.PlaceUnder))
	}
	return so
}

func csBlend(name string) onepdf.BlendMode {
	k := csEnumKey(name)
	for m := onepdf.BlendNormal; m <= onepdf.BlendLuminosity; m++ {
		if strings.ToLower(m.String()) == k {
			return m
		}
	}
	return onepdf.BlendMode(255)
}

func csGradient(m map[string]any) (*onepdf.Gradient, error) {
	var stops []onepdf.GradientStop
	for _, x := range m["stops"].([]any) {
		st := x.(map[string]any)
		v := csNums(st["color"])
		for len(v) < 4 {
			v = append(v, 0)
		}
		var c onepdf.GradientColor
		switch csStr(st, "space") {
		case "gray":
			c = onepdf.GrayColor(v[0])
		case "rgb":
			c = onepdf.RGBColor(v[0], v[1], v[2])
		case "cmyk":
			c = onepdf.CMYKColor(v[0], v[1], v[2], v[3])
		default:
			return nil, fmt.Errorf("%w: colour space", onepdf.ErrArgument)
		}
		stops = append(stops, onepdf.GradientStop{Position: csF(st, "position"), Color: c})
	}
	ext := onepdf.WithGradientExtend(csBool(m, "extend_start", true), csBool(m, "extend_end", true))
	if csStr(m, "kind") == "radial" {
		return onepdf.NewRadialGradient(csF(m, "x0"), csF(m, "y0"), csF(m, "r0"), csF(m, "x1"), csF(m, "y1"), csF(m, "r1"), stops, ext)
	}
	return onepdf.NewAxialGradient(csF(m, "x0"), csF(m, "y0"), csF(m, "x1"), csF(m, "y1"), stops, ext)
}

func (s *csScript) image(op string, m map[string]any, rep map[string]any) error {
	var img *onepdf.CreatedImage
	var err error
	add := struct {
		jpeg func([]byte) (*onepdf.CreatedImage, error)
		png  func([]byte) (*onepdf.CreatedImage, error)
		raw  func(int, int, onepdf.ImageColor, []byte, []byte) (*onepdf.CreatedImage, error)
	}{}
	if s.w != nil {
		add.jpeg, add.png, add.raw = s.w.AddJPEGImage, s.w.AddPNGImage, s.w.AddRawImage
	} else {
		d, derr := s.doc(m)
		if derr != nil {
			return derr
		}
		add.jpeg, add.png, add.raw = d.AddJPEGImage, d.AddPNGImage, d.AddRawImage
	}
	if op == "raw_image" {
		samples, _ := hex.DecodeString(csStr(m, "samples"))
		var alpha []byte
		if csHas(m, "alpha") {
			alpha, _ = hex.DecodeString(csStr(m, "alpha"))
		}
		color := onepdf.ImageRGB
		switch csStr(m, "color") {
		case "gray":
			color = onepdf.ImageGray
		case "cmyk":
			color = onepdf.ImageCMYK
		}
		img, err = add.raw(csInt(m, "width"), csInt(m, "height"), color, samples, alpha)
	} else {
		data, ferr := s.file(csStr(m, "file"))
		if ferr != nil {
			return ferr
		}
		if op == "jpeg" {
			img, err = add.jpeg(data)
		} else {
			img, err = add.png(data)
		}
	}
	if err != nil {
		return err
	}
	s.store(m, img)
	rep["width"], rep["height"], rep["has_alpha"] = img.Width(), img.Height(), img.HasAlpha()
	return nil
}

type csCapture struct {
	device.Base
	images []string
}

func (c *csCapture) DrawImage(img *device.Image, _ *device.State) {
	c.images = append(c.images, img.Name)
}

func (s *csScript) captureImage(m map[string]any, rep map[string]any) error {
	d, err := s.doc(m)
	if err != nil {
		return err
	}
	pg, err := d.Page(csInt(m, "page"))
	if err != nil {
		return fmt.Errorf("%w: %v", onepdf.ErrArgument, err)
	}
	cap := &csCapture{}
	if err := pg.Interpret(cap); err != nil {
		return err
	}
	idx := 0
	if csHas(m, "index") {
		idx = csInt(m, "index")
	}
	rep["count"] = len(cap.images)
	if idx < len(cap.images) {
		name := cap.images[idx]
		im := &csImage{name: name, inline: name == ""}
		if name != "" {
			if res := pg.Resources(); res != nil {
				if xo := res.Dict("XObject"); xo != nil {
					im.stream = xo.Stream(name)
				}
			}
		}
		s.vars[csStr(m, "as")] = im
		rep["inline"], rep["name"] = im.inline, name
	}
	return nil
}

// ---- draw -----------------------------------------------------------------------------------------

type csDrawTarget struct {
	b      *onepdf.ContentBuilder
	commit func() error // nil for the writer's page, which commits through the page
	form   *onepdf.FormContent
	close  func()
	page   *onepdf.StreamPage
}

func (s *csScript) draw(m map[string]any, rep map[string]any) error {
	t := csMap(m, "target")
	var tg csDrawTarget
	switch {
	case csHas(t, "page"):
		d, err := s.doc(t)
		if err != nil {
			return err
		}
		place := onepdf.PlaceOver
		if k := csEnumKey(csStr(t, "placement")); k == "underlay" || k == "under" {
			place = onepdf.PlaceUnder
		}
		pc, err := d.BeginContent(csInt(t, "page"), place)
		if err != nil {
			return err
		}
		tg = csDrawTarget{b: pc.ContentBuilder, commit: pc.Commit, close: pc.Close}
	case csHas(t, "form") || csHas(t, "writer_form"):
		var fc *onepdf.FormContent
		var err error
		if csHas(t, "writer_form") {
			if name, ok := t["writer_form"].(string); ok {
				f, _ := s.vars[name].(*onepdf.FormXObject)
				fc, err = s.w.BeginReservedForm(f)
			} else {
				fc, err = s.w.BeginForm(csRect(t["writer_form"]))
			}
		} else {
			var d *onepdf.Document
			if d, err = s.doc(t); err == nil {
				fc, err = d.BeginForm(csRect(t["form"]))
			}
		}
		if err != nil {
			return err
		}
		if g := csMap(t, "group"); g != nil {
			fc.SetTransparencyGroup(csBool(g, "isolated", false), csBool(g, "knockout", false))
		}
		tg = csDrawTarget{b: fc.ContentBuilder, form: fc, close: fc.Close}
	case csHas(t, "writer_page"):
		if s.page == nil {
			return fmt.Errorf("%w: no open page", onepdf.ErrNotEditable)
		}
		tg = csDrawTarget{b: s.page.ContentBuilder, page: s.page, close: func() { s.page.Close() }}
	default:
		return fmt.Errorf("%w: target", onepdf.ErrArgument)
	}
	var results []any
	var callErr error
	for _, c := range m["calls"].([]any) {
		v, err := s.call(tg.b, c.(map[string]any), m)
		if err == nil {
			err = tg.b.Err()
		}
		if err != nil {
			callErr = err
			break
		}
		results = append(results, v)
	}
	rep["results"] = csOrEmpty(results)
	if callErr != nil {
		tg.close()
		return callErr
	}
	if csBool(m, "commit", true) {
		switch {
		case tg.form != nil:
			f, err := tg.form.Commit()
			if err != nil {
				return err
			}
			s.store(m, f)
			rep["form"] = fmt.Sprint(f.Ref().Number)
			bb := f.BoundingBox()
			rep["bbox"] = []float64{bb.X0, bb.Y0, bb.X1, bb.Y1}
			md := s.docs["main"]
			rep["form_document_is_main"] = md != nil && tg.b.Document() == md
		case tg.page != nil:
			if err := tg.page.Commit(); err != nil {
				return err
			}
			s.lastPage, s.page = tg.page, nil
		default:
			if err := tg.commit(); err != nil {
				return err
			}
		}
	}
	rep["closed"] = tg.b.IsClosed()
	return nil
}

func csOrEmpty(v []any) []any {
	if v == nil {
		return []any{}
	}
	return v
}

// call runs one builder call; the result is what the report carries (nil for most).
func (s *csScript) call(b *onepdf.ContentBuilder, c map[string]any, step map[string]any) (any, error) {
	op := csStr(c, "op")
	a := csNums(c["a"])
	need := func(n int) error {
		if len(a) < n {
			return fmt.Errorf("%w: %s needs %d numbers", onepdf.ErrArgument, op, n)
		}
		return nil
	}
	eo := csBool(c, "even_odd", false)
	rule := device.NonZero
	if eo {
		rule = device.EvenOdd
	}
	switch op {
	case "move_to", "line_to", "translate", "scale":
		if err := need(2); err != nil {
			return nil, err
		}
		switch op {
		case "move_to":
			b.MoveTo(a[0], a[1])
		case "line_to":
			b.LineTo(a[0], a[1])
		case "translate":
			b.Translate(a[0], a[1])
		default:
			b.Scale(a[0], a[1])
		}
	case "curve_to":
		if err := need(6); err != nil {
			return nil, err
		}
		b.CurveTo(a[0], a[1], a[2], a[3], a[4], a[5])
	case "transform":
		if err := need(6); err != nil {
			return nil, err
		}
		b.Transform(device.Matrix{A: a[0], B: a[1], C: a[2], D: a[3], E: a[4], F: a[5]})
	case "close_path":
		b.ClosePath()
	case "rect", "ellipse":
		if err := need(4); err != nil {
			return nil, err
		}
		if op == "rect" {
			b.Rectangle(a[0], a[1], a[2], a[3])
		} else {
			b.Ellipse(a[0], a[1], a[2], a[3])
		}
	case "end_path":
		b.EndPath()
	case "fill":
		b.Fill(rule)
	case "stroke":
		b.Stroke()
	case "fill_stroke":
		b.FillStroke(rule)
	case "clip":
		b.Clip(rule)
	case "fill_gray", "stroke_gray", "opacity", "fill_opacity", "stroke_opacity", "line_width", "miter_limit", "char_spacing", "word_spacing", "rotate":
		if err := need(1); err != nil {
			return nil, err
		}
		switch op {
		case "fill_gray":
			b.SetFillGray(a[0])
		case "stroke_gray":
			b.SetStrokeGray(a[0])
		case "opacity":
			b.SetOpacity(a[0])
		case "fill_opacity":
			b.SetFillOpacity(a[0])
		case "stroke_opacity":
			b.SetStrokeOpacity(a[0])
		case "line_width":
			b.SetLineWidth(a[0])
		case "miter_limit":
			b.SetMiterLimit(a[0])
		case "char_spacing":
			b.SetCharacterSpacing(a[0])
		case "word_spacing":
			b.SetWordSpacing(a[0])
		default:
			b.Rotate(a[0])
		}
	case "fill_rgb", "stroke_rgb":
		if err := need(3); err != nil {
			return nil, err
		}
		if op == "fill_rgb" {
			b.SetFillRGB(a[0], a[1], a[2])
		} else {
			b.SetStrokeRGB(a[0], a[1], a[2])
		}
	case "fill_cmyk", "stroke_cmyk":
		if err := need(4); err != nil {
			return nil, err
		}
		if op == "fill_cmyk" {
			b.SetFillCMYK(a[0], a[1], a[2], a[3])
		} else {
			b.SetStrokeCMYK(a[0], a[1], a[2], a[3])
		}
	case "fill_registration":
		b.SetFillRegistration()
	case "stroke_registration":
		b.SetStrokeRegistration()
	case "line_cap":
		b.SetLineCap(map[string]onepdf.LineCap{"butt": onepdf.CapButt, "round": onepdf.CapRound, "square": onepdf.CapSquare, "projectingsquare": onepdf.CapSquare}[csEnumKey(csStr(c, "mode"))])
	case "line_join":
		b.SetLineJoin(map[string]onepdf.LineJoin{"miter": onepdf.JoinMiter, "round": onepdf.JoinRound, "bevel": onepdf.JoinBevel}[csEnumKey(csStr(c, "mode"))])
	case "dash":
		b.SetDash(csNums(c["lengths"]), csF(c, "phase"))
	case "save":
		b.Save()
	case "restore":
		b.Restore()
	case "blend":
		b.SetBlendMode(csBlend(csStr(c, "mode")))
	case "soft_mask":
		f, _ := s.vars[csStr(c, "form")].(*onepdf.FormXObject)
		kind := onepdf.MaskAlpha
		if csEnumKey(csStr(c, "kind")) == "luminosity" {
			kind = onepdf.MaskLuminosity
		}
		b.SetSoftMask(f, kind)
	case "clear_soft_mask":
		b.ClearSoftMask()
	case "font":
		f, err := s.font(c, "var")
		if err != nil {
			return nil, err
		}
		b.SetFont(f, csF(c, "size"))
	case "render_mode":
		modes := map[string]onepdf.TextRenderMode{"fill": onepdf.TextFill, "stroke": onepdf.TextStroke, "fillstroke": onepdf.TextFillStroke,
			"invisible": onepdf.TextInvisible, "fillclip": onepdf.TextFillClip, "strokeclip": onepdf.TextStrokeClip,
			"fillstrokeclip": onepdf.TextFillStrokeClip, "clip": onepdf.TextClip}
		b.SetTextRenderMode(modes[csEnumKey(csStr(c, "mode"))])
	case "draw_text":
		if len(a) == 6 {
			b.DrawTextMatrix(csStr(c, "text"), device.Matrix{A: a[0], B: a[1], C: a[2], D: a[3], E: a[4], F: a[5]})
		} else if err := need(2); err != nil {
			return nil, err
		} else {
			b.DrawText(csStr(c, "text"), a[0], a[1])
		}
	case "draw_text_aligned":
		if err := need(3); err != nil {
			return nil, err
		}
		b.DrawTextAligned(csStr(c, "text"), a[0], a[1], a[2], csAlign(csStr(c, "align")))
	case "draw_text_box":
		if err := need(4); err != nil {
			return nil, err
		}
		ls := 1.2
		if csHas(c, "line_spacing") {
			ls = csF(c, "line_spacing")
		}
		return b.DrawTextBox(csStr(c, "text"), a[0], a[1], a[2], a[3], csAlign(csStr(c, "align")), ls), nil
	case "wrap_text":
		if err := need(1); err != nil {
			return nil, err
		}
		lines := b.WrapText(csStr(c, "text"), a[0])
		if lines == nil {
			lines = []string{}
		}
		return lines, b.Err()
	case "measure_text":
		return b.MeasureText(csStr(c, "text")), b.Err()
	case "glyph_run":
		if err := need(2); err != nil {
			return nil, err
		}
		var gl []onepdf.ShapedGlyph
		for _, x := range c["glyphs"].([]any) {
			g := x.(map[string]any)
			sg := onepdf.ShapedGlyph{GID: csInt(g, "gid"), Cluster: csInt(g, "cluster"), Advance: csF(g, "advance")}
			if csHas(g, "dx") {
				sg.DX = csF(g, "dx")
			}
			if csHas(g, "dy") {
				sg.DY = csF(g, "dy")
			}
			gl = append(gl, sg)
		}
		total := b.DrawGlyphRun(a[0], a[1], gl, csStr(c, "text"))
		return total, b.Err()
	case "begin_mc":
		if csHas(c, "mcid") {
			b.BeginMarkedContentID(csStr(c, "tag"), csInt(c, "mcid"))
		} else {
			b.BeginMarkedContent(csStr(c, "tag"))
		}
	case "end_mc":
		b.EndMarkedContent()
	case "artifact":
		var bb *onepdf.Rect
		if csHas(c, "bbox") {
			r := csRect(c["bbox"])
			bb = &r
		}
		t := map[string]onepdf.ArtifactType{"": onepdf.ArtifactNone, "none": onepdf.ArtifactNone, "pagination": onepdf.ArtifactPagination, "layout": onepdf.ArtifactLayout, "page": onepdf.ArtifactPage, "background": onepdf.ArtifactBackground}
		st := map[string]onepdf.ArtifactSubtype{"": onepdf.ArtifactSubtypeNone, "none": onepdf.ArtifactSubtypeNone, "header": onepdf.ArtifactHeader, "footer": onepdf.ArtifactFooter, "watermark": onepdf.ArtifactWatermark}
		b.BeginArtifact(t[csEnumKey(csStr(c, "type"))], st[csEnumKey(csStr(c, "subtype"))], bb)
	case "span":
		b.BeginSpan(onepdf.SpanOptions{ActualText: csStr(c, "actual"), Alt: csStr(c, "alt"), Lang: csStr(c, "lang"), Expansion: csStr(c, "expansion")})
	case "draw_form":
		if csHas(c, "var") {
			f, _ := s.vars[csStr(c, "var")].(*onepdf.FormXObject)
			b.DrawForm(f)
		} else {
			x := csMap(c, "existing")
			d, err := s.doc(c)
			if err != nil {
				return nil, err
			}
			pg, err := d.Page(csInt(x, "page"))
			if err != nil {
				return nil, fmt.Errorf("%w: %v", onepdf.ErrArgument, err)
			}
			var st *onepdf.Stream
			if res := pg.Resources(); res != nil && res.Dict("XObject") != nil {
				st = res.Dict("XObject").Stream(csStr(x, "name"))
			}
			b.DrawExistingForm(st)
		}
	case "draw_image":
		if err := need(4); err != nil {
			return nil, err
		}
		switch v := s.vars[csStr(c, "var")].(type) {
		case *csImage:
			b.DrawExistingImage(v.stream, a[0], a[1], a[2], a[3])
		case *onepdf.CreatedImage:
			b.DrawImage(v, a[0], a[1], a[2], a[3])
		default:
			return nil, fmt.Errorf("%w: no image %q", onepdf.ErrArgument, csStr(c, "var"))
		}
	case "fill_rectangle":
		if err := need(4); err != nil {
			return nil, err
		}
		g, _ := s.vars[csStr(c, "var")].(*onepdf.Gradient)
		b.FillRectangle(a[0], a[1], a[2], a[3], g)
	case "paint_gradient":
		g, _ := s.vars[csStr(c, "var")].(*onepdf.Gradient)
		b.PaintGradient(g)
	case "query":
		switch csStr(c, "what") {
		case "is_closed":
			return b.IsClosed(), nil
		case "mc_depth":
			return b.MarkedContentDepth(), nil
		case "font_size":
			return b.FontSize(), nil
		case "font_base":
			if f := b.Font(); f != nil {
				return f.BaseFontName(), nil
			}
			return nil, nil
		case "document_is_main":
			return b.Document() == s.docs["main"], nil
		case "dispose":
			s.disposeBuilder(b)
			return b.IsClosed(), nil
		}
		return nil, fmt.Errorf("%w: query", onepdf.ErrArgument)
	default:
		return nil, fmt.Errorf("%w: unknown call %s", onepdf.ErrArgument, op)
	}
	return nil, nil
}

// disposeBuilder closes a builder without committing it.
func (s *csScript) disposeBuilder(b *onepdf.ContentBuilder) {
	if s.page != nil && s.page.ContentBuilder == b {
		s.page.Close()
		s.page = nil
		return
	}
	b.Close()
}

func csAlign(name string) onepdf.TextAlignment {
	switch csEnumKey(name) {
	case "center":
		return onepdf.AlignCenter
	case "right":
		return onepdf.AlignRight
	case "justify":
		return onepdf.AlignJustify
	}
	return onepdf.AlignLeft
}

// ---- the streaming writer ----------------------------------------------------------------------------

func (s *csScript) elem(m map[string]any, k string) (*onepdf.StructNode, error) {
	e, ok := s.vars[csStr(m, k)].(*onepdf.StructNode)
	if !ok {
		return nil, fmt.Errorf("%w: no structure element %q", onepdf.ErrArgument, csStr(m, k))
	}
	return e, nil
}

func csMargins(v any) onepdf.PrintMargins {
	n := csNums(v)
	for len(n) < 4 {
		n = append(n, 0)
	}
	return onepdf.PrintMargins{Left: n[0], Bottom: n[1], Right: n[2], Top: n[3]}
}

func (s *csScript) writerStep(op string, m map[string]any, rep map[string]any) (bool, error) {
	if s.w == nil {
		switch op {
		case "begin_page", "begin_print_page", "page_box", "page_link", "tagged_content", "reserve_form", "bookmark", "named_dest",
			"label_range", "begin_struct", "end_struct", "current_struct", "map_role", "set_bookmark_element", "set_dest_element",
			"finish", "writer_state", "dispose_writer", "left_open":
			return true, fmt.Errorf("%w: no streaming writer", onepdf.ErrNotEditable)
		}
		return false, nil
	}
	w := s.w
	switch op {
	case "begin_page":
		p, err := w.BeginPage(csF(m, "width"), csF(m, "height"), csInt(m, "rotate"))
		if err != nil {
			return true, err
		}
		s.page = p
		rep["index"] = p.PageIndex()
	case "begin_print_page":
		set := onepdf.PrintSetup{Rotate: csInt(m, "rotate")}
		if csHas(m, "bleed_margins") {
			set.Bleed = csMargins(m["bleed_margins"])
		} else {
			set.Bleed = onepdf.UniformMargins(csF(m, "bleed"))
		}
		if csHas(m, "slug_margins") {
			set.Slug = csMargins(m["slug_margins"])
		} else {
			set.Slug = onepdf.UniformMargins(csF(m, "slug"))
		}
		if mk := csMap(m, "marks"); mk != nil {
			set.Marks = &onepdf.PrinterMarks{Crop: csBool(mk, "crop", true), Registration: csBool(mk, "registration", false)}
		}
		p, err := w.BeginPrintPage(csF(m, "trim_width"), csF(m, "trim_height"), set)
		if err != nil {
			return true, err
		}
		s.page = p
		rep["index"] = p.PageIndex()
	case "page_box":
		p := s.page
		if p == nil {
			return true, fmt.Errorf("%w: no open page", onepdf.ErrNotEditable)
		}
		for _, e := range []struct {
			k string
			f func(onepdf.Rect) error
		}{{"crop", p.SetCropBox}, {"trim", p.SetTrimBox}, {"bleed", p.SetBleedBox}, {"art", p.SetArtBox}} {
			if csHas(m, e.k) {
				if err := e.f(csRect(m[e.k])); err != nil {
					return true, err
				}
			}
		}
		if csHas(m, "user_unit") {
			if err := p.SetUserUnit(csF(m, "user_unit")); err != nil {
				return true, err
			}
		}
		if bc := csMap(m, "box_color"); bc != nil {
			rgb := csNums(bc["rgb"])
			for len(rgb) < 3 {
				rgb = append(rgb, 0)
			}
			lw := 1.0
			if csHas(bc, "width") {
				lw = csF(bc, "width")
			}
			box := map[string]onepdf.PageBox{"cropbox": onepdf.CropBox, "bleedbox": onepdf.BleedBox, "trimbox": onepdf.TrimBox, "artbox": onepdf.ArtBox}[csEnumKey(csStr(bc, "box"))]
			if err := p.SetBoxColorInfo(box, rgb[0], rgb[1], rgb[2], lw); err != nil {
				return true, err
			}
		}
	case "page_link":
		p := s.page
		if p == nil {
			return true, fmt.Errorf("%w: no open page", onepdf.ErrNotEditable)
		}
		var el *onepdf.StructNode
		if csHas(m, "element") {
			var err error
			if el, err = s.elem(m, "element"); err != nil {
				return true, err
			}
		}
		if csHas(m, "destination") {
			return true, p.AddLinkToDestination(csRect(m["area"]), csStr(m, "destination"), el, csStr(m, "description"))
		}
		return true, p.AddLink(csRect(m["area"]), csStr(m, "uri"), el, csStr(m, "description"))
	case "tagged_content":
		p := s.page
		if p == nil {
			return true, fmt.Errorf("%w: no open page", onepdf.ErrNotEditable)
		}
		el, err := s.elem(m, "element")
		if err != nil {
			return true, err
		}
		id, err := p.BeginTaggedContent(el, csStr(m, "tag"))
		if err != nil {
			return true, err
		}
		rep["mcid"] = id
	case "reserve_form":
		f, err := w.ReserveForm(csRect(m["bbox"]))
		if err != nil {
			return true, err
		}
		s.store(m, f)
	case "bookmark":
		return true, w.AddBookmark(csStr(m, "title"), csInt(m, "level"), csInt(m, "page"), csF(m, "top"))
	case "named_dest":
		return true, w.AddNamedDestination(csStr(m, "name"), csInt(m, "page"), csF(m, "top"))
	case "label_range":
		styles := map[string]onepdf.LabelStyle{"arabic": onepdf.LabelDecimal, "decimal": onepdf.LabelDecimal, "upperroman": onepdf.LabelUpperRoman,
			"lowerroman": onepdf.LabelLowerRoman, "upperletters": onepdf.LabelUpperAlpha, "lowerletters": onepdf.LabelLowerAlpha, "none": onepdf.LabelNone}
		start := 1
		if csHas(m, "start") {
			start = csInt(m, "start")
		}
		return true, w.AddPageLabelRange(csInt(m, "page"), styles[csEnumKey(csStr(m, "style"))], csStr(m, "prefix"), start)
	case "begin_struct":
		o := csMap(m, "options")
		so := onepdf.StructureOptions{ID: csStr(o, "id"), Title: csStr(o, "title"), ActualText: csStr(o, "actual_text"), Alt: csStr(o, "alt"),
			Lang: csStr(o, "lang"), Expansion: csStr(o, "expansion")}
		if at := csMap(o, "attributes"); at != nil {
			col, row := 1, 1
			if csHas(at, "col_span") {
				col = csInt(at, "col_span")
			}
			if csHas(at, "row_span") {
				row = csInt(at, "row_span")
			}
			switch csStr(at, "kind") {
			case "table_header":
				so.Attributes = onepdf.TableHeaderAttributes(csStr(at, "scope"), col, row)
			case "table":
				so.Attributes = onepdf.TableAttributes(col, row)
			case "list":
				so.Attributes = onepdf.ListAttributes(csStr(at, "numbering"))
			default:
				return true, fmt.Errorf("%w: attributes", onepdf.ErrArgument)
			}
		}
		var e *onepdf.StructNode
		var err error
		if csHas(m, "parent") {
			var parent *onepdf.StructNode
			if parent, err = s.elem(m, "parent"); err != nil {
				return true, err
			}
			e, err = w.BeginStructureElementUnder(parent, csStr(m, "type"), so)
		} else {
			e, err = w.BeginStructureElement(csStr(m, "type"), so)
		}
		if err != nil {
			return true, err
		}
		s.store(m, e)
	case "end_struct":
		if csHas(m, "element") {
			e, err := s.elem(m, "element")
			if err != nil {
				return true, err
			}
			return true, w.EndStructureElementFor(e)
		}
		return true, w.EndStructureElement()
	case "current_struct":
		if e := w.CurrentStructureElement(); e != nil {
			rep["type"] = e.Type()
		} else {
			rep["type"] = nil
		}
	case "map_role":
		return true, w.MapRole(csStr(m, "custom"), csStr(m, "standard"))
	case "set_bookmark_element":
		e, err := s.elem(m, "element")
		if err != nil {
			return true, err
		}
		return true, w.SetBookmarkElement(csInt(m, "index"), e)
	case "set_dest_element":
		e, err := s.elem(m, "element")
		if err != nil {
			return true, err
		}
		return true, w.SetDestinationElement(csStr(m, "name"), e)
	case "finish":
		if err := w.Finish(); err != nil {
			return true, err
		}
		s.finished = true
	case "writer_state":
		rep["bytes_written"], rep["page_count"], rep["bookmark_count"] = w.BytesWritten(), w.PageCount(), w.BookmarkCount()
		rep["stream_length"] = s.out.Len()
		rep["diagnostics"] = csDiagnostics(w.Diagnostics())
	case "dispose_writer":
	case "left_open":
		if err := w.Finish(); err != nil {
			return true, err
		}
		s.finished = true
		rep["stream_open"] = !s.out.closed
	default:
		return false, nil
	}
	return true, nil
}

// ---- saving ---------------------------------------------------------------------------------------

func (s *csScript) saveAll(stepCount int) ([]string, result) {
	outputs := []string{}
	var save struct {
		Mode       string          `json:"mode"`
		Options    json.RawMessage `json:"options"`
		Times      int             `json:"times"`
		Unfinished bool            `json:"unfinished"`
	}
	json.Unmarshal(s.args["save"], &save)
	if s.w != nil {
		if !s.finished && !save.Unfinished {
			if err := s.w.Finish(); err != nil {
				kind, ok := csFailureKind(err)
				if !ok {
					return nil, result{"status": "crash", "detail": "finish: " + err.Error()}
				}
				s.fail(stepCount, kind, err)
			} else {
				s.finished = true
			}
		}
		if s.finished {
			outputs = append(outputs, base64.StdEncoding.EncodeToString(s.out.Bytes()))
		}
		return outputs, nil
	}
	if save.Mode == "none" {
		return outputs, nil
	}
	if save.Times <= 0 {
		save.Times = 1
	}
	main := s.docs["main"]
	for k := 0; k < save.Times; k++ {
		opts, err := saveOptions(save.Options)
		if err == nil {
			var buf bytes.Buffer
			if err = main.Save(&buf, opts...); err == nil {
				outputs = append(outputs, base64.StdEncoding.EncodeToString(buf.Bytes()))
				continue
			}
		}
		kind, ok := csFailureKind(err)
		if !ok {
			return nil, result{"status": "crash", "detail": "save: " + err.Error()}
		}
		s.fail(stepCount, kind, err)
		break
	}
	return outputs, nil
}
