package main

import (
	"encoding/base64"
	"encoding/json"
	"fmt"
	"strings"

	"recursiveai.org/go/onepdf"
)

// The page-operation steps of a script (docs/suite-pages.md): ordering, rotation, import, merge and
// split, page geometry and viewer preferences. They run on the writeScript of op_write.go.

// openSources opens the other documents of the request. A source is read-only unless it asks for editing.
func (s *writeScript) openSources(sources map[string]json.RawMessage) result {
	s.sources = map[string]*onepdf.Document{}
	names := make([]string, 0, len(sources))
	for n := range sources {
		names = append(names, n)
	}
	sortStrings(names)
	for _, name := range names {
		var cfg struct {
			Editing  bool   `json:"editing"`
			Password string `json:"password"`
		}
		json.Unmarshal(sources[name], &cfg)
		data, err := decodeInput(s.inputs[name])
		if err != nil {
			return result{"status": "crash", "detail": "source " + name + " is not base64"}
		}
		var opts []onepdf.Option
		if cfg.Editing {
			opts = append(opts, onepdf.WithEditing())
		}
		if cfg.Password != "" {
			opts = append(opts, onepdf.WithPassword(cfg.Password))
		}
		doc, err := onepdf.OpenBytes(data, opts...)
		if err != nil {
			return fromError(err)
		}
		s.sources[name] = doc
	}
	return nil
}

// source finds a document by name; "main" is the document being edited.
func (s *writeScript) source(name string) (*onepdf.Document, error) {
	if name == "main" {
		return s.doc, nil
	}
	if d, ok := s.sources[name]; ok {
		return d, nil
	}
	return nil, fmt.Errorf("%w: no source %q", onepdf.ErrArgument, name)
}

type pageStepArgs struct {
	Index     *int            `json:"index"`
	Indexes   []int           `json:"indexes"`
	Order     []int           `json:"order"`
	From      int             `json:"from"`
	To        int             `json:"to"`
	Degrees   *int            `json:"degrees"`
	Value     *float64        `json:"value"`
	Source    string          `json:"source"`
	Sources   []string        `json:"sources"`
	InsertAt  *int            `json:"insert_at"`
	Options   map[string]bool `json:"options"`
	Ranges    [][2]int        `json:"ranges"`
	PerPart   int             `json:"per_part"`
	Box       string          `json:"box"`
	Rect      []float64       `json:"rect"`
	Info      *boxInfo        `json:"info"`
	Trim      []float64       `json:"trim"`
	Bleed     json.RawMessage `json:"bleed"`
	Slug      json.RawMessage `json:"slug"`
	Marks     *marksArgs      `json:"marks"`
	ColorInfo bool            `json:"color_info"`
}

type boxInfo struct {
	Red       float64   `json:"red"`
	Green     float64   `json:"green"`
	Blue      float64   `json:"blue"`
	LineWidth *float64  `json:"line_width"`
	Style     string    `json:"style"`
	Dash      []float64 `json:"dash"`
}

type marksArgs struct {
	Crop             bool    `json:"crop"`
	Registration     bool    `json:"registration"`
	Length           float64 `json:"length"`
	Offset           float64 `json:"offset"`
	LineWidth        float64 `json:"line_width"`
	RegistrationSize float64 `json:"registration_size"`
}

func (m *marksArgs) marks() *onepdf.PrinterMarks {
	if m == nil {
		return nil
	}
	return &onepdf.PrinterMarks{Crop: m.Crop, Registration: m.Registration, Length: m.Length,
		Offset: m.Offset, LineWidth: m.LineWidth, Circle: m.RegistrationSize}
}

var boxNames = map[string]onepdf.PageBox{
	"media": onepdf.MediaBox, "crop": onepdf.CropBox, "bleed": onepdf.BleedBox, "trim": onepdf.TrimBox, "art": onepdf.ArtBox,
}

func parseBox(name string) (onepdf.PageBox, error) {
	if b, ok := boxNames[name]; ok {
		return b, nil
	}
	return "", fmt.Errorf("%w: box %q", onepdf.ErrArgument, name)
}

// margins reads a number or a left, bottom, right, top array.
func margins(raw json.RawMessage) onepdf.PrintMargins {
	if len(raw) == 0 {
		return onepdf.PrintMargins{}
	}
	var one float64
	if json.Unmarshal(raw, &one) == nil {
		return onepdf.UniformMargins(one)
	}
	var four []float64
	if json.Unmarshal(raw, &four) == nil && len(four) == 4 {
		return onepdf.PrintMargins{Left: four[0], Bottom: four[1], Right: four[2], Top: four[3]}
	}
	return onepdf.PrintMargins{Left: -1}
}

func importOptions(o map[string]bool, at *int) []onepdf.ImportOption {
	var opts []onepdf.ImportOption
	if v, ok := o["outlines"]; ok {
		opts = append(opts, onepdf.WithImportOutlines(v))
	}
	if v, ok := o["fields"]; ok {
		opts = append(opts, onepdf.WithImportFields(v))
	}
	if v, ok := o["structure"]; ok {
		opts = append(opts, onepdf.WithImportStructure(v))
	}
	if at != nil {
		opts = append(opts, onepdf.WithImportAt(*at))
	}
	return opts
}

func rectOf(v []float64) (onepdf.Rect, error) {
	if len(v) != 4 {
		return onepdf.Rect{}, fmt.Errorf("%w: a rectangle needs four numbers", onepdf.ErrArgument)
	}
	return onepdf.Rect{X0: v[0], Y0: v[1], X1: v[2], Y1: v[3]}, nil
}

func (s *writeScript) pageStep(a *stepArgs, raw json.RawMessage, report map[string]any) error {
	var p pageStepArgs
	if err := json.Unmarshal(raw, &p); err != nil {
		return err
	}
	doc := s.doc
	idx := func() (int, error) {
		if p.Index == nil {
			return 0, fmt.Errorf("%w: index", onepdf.ErrArgument)
		}
		return *p.Index, nil
	}
	page := func() (*onepdf.Page, error) {
		i, err := idx()
		if err != nil {
			return nil, err
		}
		if !doc.Editable() {
			return nil, onepdf.ErrNotEditable
		}
		pg, err := doc.Page(i)
		if err != nil {
			return nil, fmt.Errorf("%w: page index %d", onepdf.ErrArgument, i)
		}
		return pg, nil
	}
	switch a.Do {
	case "reorder":
		return doc.ReorderPages(p.Order)
	case "move_page":
		return doc.MovePage(p.From, p.To)
	case "remove_pages":
		return doc.RemovePages(p.Indexes...)
	case "duplicate":
		i, err := idx()
		if err != nil {
			return err
		}
		return doc.DuplicatePage(i)
	case "rotate_page", "set_page_rotation":
		i, err := idx()
		if err != nil {
			return err
		}
		if p.Degrees == nil {
			return fmt.Errorf("%w: degrees", onepdf.ErrArgument)
		}
		if a.Do == "rotate_page" {
			return doc.RotatePage(i, *p.Degrees)
		}
		pg, err := doc.Page(i)
		if err != nil {
			return err
		}
		return pg.SetRotate(*p.Degrees)
	case "import":
		src, err := s.source(p.Source)
		if err != nil {
			return err
		}
		return doc.ImportPages(src, p.Indexes, importOptions(p.Options, p.InsertAt)...)
	case "merge":
		var docs []*onepdf.Document
		for _, n := range p.Sources {
			d, err := s.source(n)
			if err != nil {
				return err
			}
			docs = append(docs, d)
		}
		merged, err := onepdf.Merge(docs, importOptions(p.Options, nil)...)
		if err != nil {
			return err
		}
		s.doc = merged
	case "split":
		var parts []*onepdf.Document
		var err error
		if p.Ranges != nil {
			ranges := make([]onepdf.PageRange, len(p.Ranges))
			for i, r := range p.Ranges {
				ranges[i] = onepdf.PageRange{Start: r[0], Count: r[1]}
			}
			parts, err = onepdf.Split(doc, ranges...)
		} else {
			parts, err = onepdf.SplitEvery(doc, p.PerPart)
		}
		if err != nil {
			return err
		}
		s.parts = parts
	case "page_box":
		pg, err := page()
		if err != nil {
			return err
		}
		b, err := parseBox(p.Box)
		if err != nil {
			return err
		}
		if p.Rect == nil {
			return pg.ClearBox(b)
		}
		r, err := rectOf(p.Rect)
		if err != nil {
			return err
		}
		return pg.SetBox(b, r)
	case "box_color":
		pg, err := page()
		if err != nil {
			return err
		}
		b, err := parseBox(p.Box)
		if err != nil {
			return err
		}
		if p.Info == nil {
			return pg.ClearBoxColor(b)
		}
		c := onepdf.BoxColor{R: p.Info.Red, G: p.Info.Green, B: p.Info.Blue, LineWidth: 1, Dash: p.Info.Dash}
		if p.Info.LineWidth != nil {
			c.LineWidth = *p.Info.LineWidth
		}
		if foldASCII(p.Info.Style) == "dashed" {
			c.Style = onepdf.BoxDashed
		}
		return pg.SetBoxColor(b, c)
	case "page_rotate":
		pg, err := page()
		if err != nil {
			return err
		}
		if p.Degrees == nil {
			return pg.ClearRotate()
		}
		return pg.SetRotate(*p.Degrees)
	case "page_user_unit":
		pg, err := page()
		if err != nil {
			return err
		}
		if p.Value == nil {
			return pg.ClearUserUnit()
		}
		return pg.SetUserUnit(*p.Value)
	case "page_print_geometry":
		pg, err := page()
		if err != nil {
			return err
		}
		trim, err := rectOf(p.Trim)
		if err != nil {
			return err
		}
		return pg.SetPrintGeometry(trim, margins(p.Bleed), margins(p.Slug), p.Marks.marks())
	case "doc_print_geometry":
		return doc.SetPrintGeometry(margins(p.Bleed), margins(p.Slug), p.Marks.marks())
	case "viewer_prefs", "print_prefs":
		return s.viewerPrefs(raw, a.Do == "print_prefs")
	case "report_pages":
		report["pages"] = s.reportPages(p.ColorInfo)
	case "report_viewer_prefs":
		report["prefs"] = s.reportPrefs()
	default:
		return errUnsupportedStep(a.Do)
	}
	return nil
}

func (s *writeScript) viewerPrefs(raw json.RawMessage, printOnly bool) error {
	var a struct {
		CenterWindow    *bool    `json:"center_window"`
		DisplayDocTitle *bool    `json:"display_doc_title"`
		FitWindow       *bool    `json:"fit_window"`
		HideMenubar     *bool    `json:"hide_menubar"`
		HideToolbar     *bool    `json:"hide_toolbar"`
		HideWindowUI    *bool    `json:"hide_window_ui"`
		PickTray        *bool    `json:"pick_tray"`
		ForPrint        bool     `json:"for_print"`
		Duplex          string   `json:"duplex"`
		PrintScaling    string   `json:"print_scaling"`
		NumCopies       *int     `json:"num_copies"`
		Copies          *int     `json:"copies"`
		PageRanges      [][2]int `json:"page_ranges"`
		PrintArea       string   `json:"print_area"`
		PrintClip       string   `json:"print_clip"`
		ViewArea        string   `json:"view_area"`
		ViewClip        string   `json:"view_clip"`
	}
	if err := json.Unmarshal(raw, &a); err != nil {
		return err
	}
	var v onepdf.ViewerPreferences
	setBool := func(dst *onepdf.Opt[bool], src *bool) {
		if src != nil {
			*dst = onepdf.Opt[bool]{Value: *src, Valid: true}
		}
	}
	setBool(&v.CenterWindow, a.CenterWindow)
	setBool(&v.DisplayDocTitle, a.DisplayDocTitle)
	setBool(&v.FitWindow, a.FitWindow)
	setBool(&v.HideMenubar, a.HideMenubar)
	setBool(&v.HideToolbar, a.HideToolbar)
	setBool(&v.HideWindowUI, a.HideWindowUI)
	setBool(&v.PickTrayByPDFSize, a.PickTray)
	scaling := map[string]onepdf.PrintScaling{"none": onepdf.PrintScalingNone, "app_default": onepdf.PrintScalingAppDefault}
	duplex := map[string]onepdf.Duplex{"simplex": onepdf.DuplexSimplex, "flip_short": onepdf.DuplexFlipShortEdge, "flip_long": onepdf.DuplexFlipLongEdge}
	bad := func(what, val string) error { return fmt.Errorf("%w: %s %q", onepdf.ErrArgument, what, val) }
	switch {
	case a.PrintScaling != "":
		n, ok := scaling[foldASCII(a.PrintScaling)]
		if !ok {
			return bad("print scaling", a.PrintScaling)
		}
		v.PrintScaling = onepdf.Opt[onepdf.PrintScaling]{Value: n, Valid: true}
	case a.ForPrint:
		v.PrintScaling = onepdf.Opt[onepdf.PrintScaling]{Value: onepdf.PrintScalingAppDefault, Valid: true}
	}
	if a.Duplex != "" {
		n, ok := duplex[foldASCII(a.Duplex)]
		if !ok {
			return bad("duplex", a.Duplex)
		}
		v.Duplex = onepdf.Opt[onepdf.Duplex]{Value: n, Valid: true}
	}
	copies := a.NumCopies
	if copies == nil {
		copies = a.Copies
	}
	if copies != nil {
		v.NumCopies = onepdf.Opt[int]{Value: *copies, Valid: true}
	}
	if a.PageRanges != nil {
		v.PrintPageRange = a.PageRanges
	}
	for _, e := range []struct {
		name string
		dst  *onepdf.Opt[onepdf.PageBox]
	}{{a.PrintArea, &v.PrintArea}, {a.PrintClip, &v.PrintClip}, {a.ViewArea, &v.ViewArea}, {a.ViewClip, &v.ViewClip}} {
		if e.name == "" {
			continue
		}
		b, err := parseBox(foldASCII(e.name))
		if err != nil {
			return err
		}
		*e.dst = onepdf.Opt[onepdf.PageBox]{Value: b, Valid: true}
	}
	return s.doc.SetViewerPreferences(v)
}

func (s *writeScript) reportPages(colors bool) []any {
	var out []any
	for pg := range s.doc.Pages() {
		e := map[string]any{}
		rect := func(r onepdf.Rect) []float64 { return []float64{r.X0, r.Y0, r.X1, r.Y1} }
		e["media"], e["crop"], e["bleed"], e["trim"], e["art"] = rect(pg.MediaBox()), rect(pg.CropBox()), rect(pg.BleedBox()), rect(pg.TrimBox()), rect(pg.ArtBox())
		e["rotate"], e["user_unit"] = pg.Rotate(), pg.UserUnit()
		explicit := []string{}
		for _, n := range []string{"media", "crop", "bleed", "trim", "art"} {
			if pg.HasBox(boxNames[n]) {
				explicit = append(explicit, n)
			}
		}
		e["explicit"] = explicit
		if colors {
			for _, n := range []string{"crop", "bleed", "trim", "art"} {
				if c, ok := pg.BoxColor(boxNames[n]); ok {
					style := "Solid"
					if c.Style == onepdf.BoxDashed {
						style = "Dashed"
					}
					e["color_"+n] = map[string]any{"red": c.R, "green": c.G, "blue": c.B, "line_width": c.LineWidth, "style": style, "dash": c.Dash}
				}
			}
		}
		out = append(out, e)
	}
	if out == nil {
		out = []any{}
	}
	return out
}

func (s *writeScript) reportPrefs() map[string]any {
	out := map[string]any{}
	vp := s.doc.ViewerPreferences()
	if vp == nil {
		return out
	}
	for _, e := range []struct {
		k string
		v onepdf.Opt[bool]
	}{{"HideToolbar", vp.HideToolbar}, {"HideMenubar", vp.HideMenubar}, {"HideWindowUI", vp.HideWindowUI}, {"FitWindow", vp.FitWindow},
		{"CenterWindow", vp.CenterWindow}, {"DisplayDocTitle", vp.DisplayDocTitle}, {"PickTrayByPDFSize", vp.PickTrayByPDFSize}} {
		if e.v.Valid {
			out[e.k] = e.v.Value
		}
	}
	if vp.PrintScaling.Valid {
		out["PrintScaling"] = vp.PrintScaling.Value
	}
	if vp.Duplex.Valid {
		out["Duplex"] = vp.Duplex.Value
	}
	if vp.NumCopies.Valid {
		out["NumCopies"] = vp.NumCopies.Value
	}
	if vp.PrintPageRange != nil {
		flat := []int{}
		for _, r := range vp.PrintPageRange {
			flat = append(flat, r[0], r[1])
		}
		out["PrintPageRange"] = flat
	}
	for _, e := range []struct {
		k string
		v onepdf.Opt[onepdf.PageBox]
	}{{"ViewArea", vp.ViewArea}, {"ViewClip", vp.ViewClip}, {"PrintArea", vp.PrintArea}, {"PrintClip", vp.PrintClip}} {
		if e.v.Valid {
			out[e.k] = strings.TrimSuffix(e.v.Value.String(), "Box")
		}
	}
	return out
}

func decodeInput(b64 string) ([]byte, error) { return base64.StdEncoding.DecodeString(b64) }
