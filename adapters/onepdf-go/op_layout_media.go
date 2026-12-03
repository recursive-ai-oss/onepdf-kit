package main

import (
	"bytes"
	"encoding/base64"
	"errors"
	"fmt"
	"strings"

	"recursiveai.org/go/onepdf"
	"recursiveai.org/go/onepdf/layout"
)

func init() {
	register(&operation{name: "layout_media", run: opLayoutMedia})
}

// lcMediaWriter is the document writer the pictures of a document are created on, set while a document with
// created pictures is rendered.
var lcMediaWriter *onepdf.DocumentWriter

// opLayoutMedia is the layout operation plus the element kinds of dynamic content, pictures, SVG and barcodes.
// A document that places pictures created on a writer is rendered into that writer.
func opLayoutMedia(c *call) result {
	raw := string(c.req.Args["document"])
	if !strings.Contains(raw, "\"created\"") {
		return opLayout(c)
	}
	return lcRun(func() result {
		a := lcArgs(c)
		inputs := lcInputs(c)
		doc := lcObj(a["document"])
		var res result
		func() {
			defer func() {
				lcMediaWriter = nil
				if r := recover(); r != nil {
					if e, ok := r.(lcError); ok {
						res = lcErrorResult(e.err)
						return
					}
					panic(r)
				}
			}()
			var outs [2][]byte
			var msgs []string
			for i := range outs {
				var buf bytes.Buffer
				w := onepdf.NewDocumentWriter(&buf, onepdf.WithWriterDocumentID(lcDocumentID))
				lcMediaWriter = w
				d := lcCompose(doc, inputs)
				diags, err := d.doc.RenderPDF(w, d.opts...)
				if err == nil {
					err = w.Finish()
				}
				if err != nil {
					res = lcErrorResult(err)
					return
				}
				outs[i] = buf.Bytes()
				if i == 0 {
					msgs = []string{}
					for _, x := range diags {
						msgs = append(msgs, x.Message)
					}
				}
			}
			res = result{"pdf": base64.StdEncoding.EncodeToString(outs[0]), "pdf_again": base64.StdEncoding.EncodeToString(outs[1]), "diagnostics": msgs}
		}()
		return res
	})
}

// mediaKind builds the element kinds of this operation; ok is false for any other kind.
func (b *lcBuilder) mediaKind(k string, v any) (layout.Element, bool) {
	spec := lcObj(v)
	switch k {
	case "image", "picture":
		return b.image(spec), true
	case "svg":
		return b.svg(spec), true
	case "qr":
		return b.barcode(spec, layout.QRCode), true
	case "barcode":
		return b.barcode(spec, lcSymbology(lcStr(spec["symbology"]))), true
	case "toc":
		return b.toc(spec), true
	case "page_number_text":
		return b.pageNumberText(spec), true
	case "dynamic_text":
		return b.dynamicText(spec), true
	case "rich_text":
		return b.richText(spec), true
	case "element":
		switch lcStr(spec["class"]) {
		case "Barcode":
			return b.barcodeProps(lcObj(spec["props"])), true
		case "PageNumber":
			return b.pageNumberElement(lcObj(spec["props"])), true
		}
		lcFail("element class %s", lcStr(spec["class"]))
	}
	return nil, false
}

// calls applies the element's "calls" list: [name, args...] entries.
func lcCalls(spec map[string]any, f func(name string, a []any)) {
	for _, call := range lcArr(spec["calls"]) {
		ca := lcArr(call)
		if len(ca) == 0 {
			continue
		}
		f(lcStr(ca[0]), ca[1:])
	}
}

func lcPictureAlign(a []any) (layout.HAlign, layout.VAlign) {
	var h layout.HAlign
	var v layout.VAlign
	switch lcStr(a[0]) {
	case "start":
		h = layout.HStart
	case "end":
		h = layout.HEnd
	case "left":
		h = layout.HLeft
	case "right":
		h = layout.HRight
	case "center":
		h = layout.HCenter
	default:
		lcFail("horizontal alignment %v", a[0])
	}
	if len(a) > 1 {
		switch lcStr(a[1]) {
		case "top":
			v = layout.VTop
		case "middle":
			v = layout.VMiddle
		case "bottom":
			v = layout.VBottom
		default:
			lcFail("vertical alignment %v", a[1])
		}
	}
	return h, v
}

func (b *lcBuilder) pictureBytes(spec map[string]any) []byte {
	data, ok := b.inputs[lcStr(spec["input"])]
	if !ok {
		lcFail("picture input %q is not supplied", lcStr(spec["input"]))
	}
	return data
}

func (b *lcBuilder) createdImage(spec map[string]any) any {
	w := lcMediaWriter
	if w == nil {
		lcFail("no writer for a created image")
	}
	var im *onepdf.CreatedImage
	var err error
	switch lcStr(spec["kind"]) {
	case "png":
		im, err = w.AddPNGImage(b.pictureBytes(spec))
	case "jpeg":
		im, err = w.AddJPEGImage(b.pictureBytes(spec))
	case "raw":
		var col onepdf.ImageColor
		switch lcStr(spec["color"]) {
		case "gray":
			col = onepdf.ImageGray
		case "rgb":
			col = onepdf.ImageRGB
		case "cmyk":
			col = onepdf.ImageCMYK
		default:
			lcFail("raw colour %v", spec["color"])
		}
		samples, _ := base64.StdEncoding.DecodeString(lcStr(spec["samples_b64"]))
		var alpha []byte
		if lcHas(spec, "alpha_b64") {
			alpha, _ = base64.StdEncoding.DecodeString(lcStr(spec["alpha_b64"]))
		}
		im, err = w.AddRawImage(lcInt(spec["width"]), lcInt(spec["height"]), col, samples, alpha)
	default:
		lcFail("created image kind %v", spec["kind"])
	}
	if err != nil {
		panic(lcError{err})
	}
	return im
}

func (b *lcBuilder) image(spec map[string]any) layout.Element {
	var src any
	if lcHas(spec, "created") {
		src = b.createdImage(lcObj(spec["created"]))
	} else {
		src = b.pictureBytes(spec)
	}
	dpi := 0.0
	lcCalls(spec, func(name string, a []any) {
		if name == "dpi" {
			dpi = lcNum(a[0])
		}
	})
	im, err := layout.NewImage(src, dpi)
	if err != nil {
		panic(lcError{err})
	}
	lcCalls(spec, func(name string, a []any) {
		switch name {
		case "dpi":
		case "fit_width":
			im.Fit = layout.FitWidth
		case "fit_height":
			im.Fit = layout.FitHeight
		case "contain":
			im.Fit = layout.Contain
		case "cover":
			im.Fit = layout.Cover
		case "stretch":
			im.Fit = layout.Stretch
		case "align":
			im.Align, im.VAlign = lcPictureAlign(a)
		case "alt_text":
			im.Alt = lcStr(a[0])
		case "artifact":
			im.Decorative = true
		default:
			lcFail("image setting %s", name)
		}
	})
	return im
}

func lcSvgLimit(l *layout.SvgLimits, name string, v int) {
	switch name {
	case "max_document_bytes":
		l.MaxBytes = v
	case "max_elements":
		l.MaxElements = v
	case "max_depth":
		l.MaxDepth = v
	case "max_attributes_per_element":
		l.MaxAttributesPerElement = v
	case "max_name_length":
		l.MaxNameLength = v
	case "max_namespace_bindings":
		l.MaxNamespaceBindings = v
	case "max_instances":
		l.MaxInstances = v
	case "max_reference_depth":
		l.MaxUseNesting = v
	case "max_layer_depth":
		l.MaxLayerDepth = v
	case "max_path_segments":
		l.MaxPathSegments = v
	case "max_css_bytes":
		l.MaxCSSBytes = v
	case "max_css_rules":
		l.MaxCSSRules = v
	case "max_css_match_steps":
		l.MaxCSSMatchSteps = v
	case "max_image_bytes":
		l.MaxImageBytes = v
	case "max_total_image_bytes":
		l.MaxTotalImageBytes = v
	case "max_text_characters":
		l.MaxTextCharacters = v
	default:
		lcFail("SVG limit %s", name)
	}
}

func (b *lcBuilder) svg(spec map[string]any) layout.Element {
	var data []byte
	if lcHas(spec, "text") {
		data = []byte(lcStr(spec["text"]))
	} else {
		data = b.pictureBytes(spec)
	}
	var limits *layout.SvgLimits
	if lim := lcObj(spec["limits"]); lim != nil {
		l := layout.DefaultSvgLimits()
		for _, k := range sortedKeys(lim) {
			lcSvgLimit(&l, k, lcInt(lim[k]))
		}
		limits = &l
	}
	img, err := layout.ParseSVG(data, limits)
	if err != nil {
		panic(lcError{err})
	}
	s := &layout.SVG{Image: img}
	dpi := 96.0
	lcCalls(spec, func(name string, a []any) {
		if name == "dpi" {
			dpi = lcNum(a[0])
		}
	})
	s.DPI = dpi
	lcCalls(spec, func(name string, a []any) {
		switch name {
		case "dpi":
		case "fit_width":
			s.Fit = layout.FitWidth
		case "fit_height":
			s.Fit = layout.FitHeight
		case "contain":
			s.Fit = layout.Contain
		case "cover":
			s.Fit = layout.Cover
		case "stretch":
			s.Fit = layout.Stretch
		case "align":
			s.Align, s.VAlign = lcPictureAlign(a)
		case "alt_text":
			s.Alt = lcStr(a[0])
		case "artifact":
			s.Decorative = true
		default:
			lcFail("SVG setting %s", name)
		}
	})
	return s
}

func lcSymbology(s string) layout.Symbology {
	switch s {
	case "qr_code":
		return layout.QRCode
	case "code128":
		return layout.Code128
	case "gs1128":
		return layout.GS1128
	case "ean13":
		return layout.EAN13
	case "ean8":
		return layout.EAN8
	case "upca":
		return layout.UPCA
	case "code39":
		return layout.Code39
	}
	lcFail("symbology %q", s)
	return 0
}

// barcodeProps builds a barcode from the property bag of a stored element.
func (b *lcBuilder) barcodeProps(p map[string]any) layout.Element {
	calls := []any{}
	add := func(name string, args ...any) { calls = append(calls, append([]any{name}, args...)) }
	var fg, bg any
	for _, k := range sortedKeys(p) {
		v := p[k]
		switch k {
		case "symbology", "value", "font_name", "text_size", "weight":
		case "foreground":
			fg = v
		case "background":
			bg = v
		case "human_readable_text", "min_version", "max_version", "module_size", "bar_height", "quiet_zone", "error_correction",
			"code39_check_digit", "character_set", "alt_text":
			add(k, v)
		default:
			lcFail("barcode property %s", k)
		}
	}
	if fg != nil || bg != nil {
		if fg == nil {
			fg = "#000000"
		}
		if bg != nil {
			add("colors", fg, bg)
		} else {
			add("colors", fg)
		}
	}
	spec := map[string]any{"value": p["value"], "calls": calls}
	e := b.barcode(spec, lcSymbology(lcStr(p["symbology"]))).(*layout.Barcode)
	if lcHas(p, "font_name") {
		e.Text.Families = []string{lcStr(p["font_name"])}
	}
	if lcHas(p, "text_size") {
		e.Text.Size = lcNum(p["text_size"])
	}
	if lcHas(p, "weight") {
		e.Text.Weight = lcInt(p["weight"])
	}
	return e
}

func (b *lcBuilder) barcode(spec map[string]any, sym layout.Symbology) layout.Element {
	bc := &layout.Barcode{Symbology: sym, Value: lcStr(spec["value"])}
	lcCalls(spec, func(name string, a []any) {
		switch name {
		case "error_correction":
			switch lcStr(a[0]) {
			case "low":
				bc.Level = layout.QRLow
			case "medium":
				bc.Level = layout.QRMedium
			case "quartile":
				bc.Level = layout.QRQuartile
			case "high":
				bc.Level = layout.QRHigh
			default:
				lcFail("error correction %v", a[0])
			}
		case "module_size":
			bc.ModuleSize = lcNum(a[0])
		case "bar_height":
			bc.Height = lcNum(a[0])
		case "quiet_zone":
			if n := lcInt(a[0]); n > 0 {
				bc.QuietZone = n
			} else {
				bc.NoQuietZone = true
			}
		case "contain":
			bc.Contain = true
		case "colors":
			bc.Color = lcColor(a[0])
			if len(a) > 1 {
				bg := lcColor(a[1])
				bc.Background = &bg
			}
		case "human_readable_text":
			if len(a) == 0 || lcBool(a[0]) {
				bc.HumanReadable = true
			} else {
				bc.HideText = true
			}
		case "text_font":
			bc.Text.Families = []string{lcStr(a[0])}
			bc.Text.Size = lcNum(a[1])
		case "code39_check_digit":
			bc.Code39CheckDigit = len(a) == 0 || lcBool(a[0])
		case "character_set":
			switch lcStr(a[0]) {
			case "utf8":
				bc.CharacterSet = layout.QRUTF8
			case "latin1":
				bc.CharacterSet = layout.QRLatin1
			case "utf8_with_eci":
				bc.CharacterSet = layout.QRUTF8WithECI
			default:
				lcFail("character set %v", a[0])
			}
		case "version":
			bc.MinVersion, bc.MaxVersion = lcInt(a[0]), lcInt(a[0])
		case "min_version":
			bc.MinVersion = lcInt(a[0])
		case "max_version":
			bc.MaxVersion = lcInt(a[0])
		case "alt_text":
			bc.Alt = lcStr(a[0])
		case "artifact":
			bc.Decorative = true
		default:
			lcFail("barcode setting %s", name)
		}
	})
	return bc
}

func (b *lcBuilder) toc(spec map[string]any) layout.Element {
	t := &layout.TableOfContents{}
	b.hasTOC = true
	lcCalls(spec, func(name string, a []any) {
		switch name {
		case "levels":
			t.MinLevel, t.MaxLevel = lcInt(a[0]), lcInt(a[1])
		case "indent":
			t.Indent = lcNum(a[0])
			if t.Indent == 0 {
				t.Indent = -1
			}
		case "gap":
			t.Gap = lcNum(a[0])
		case "spacing":
			t.Spacing = lcNum(a[0])
			if t.Spacing == 0 {
				t.Spacing = -1
			}
		case "leader":
			switch s := ""; {
			case len(a) == 0 || a[0] == nil:
				t.Leader = ' '
			default:
				s = lcStr(a[0])
				if s == "" {
					t.Leader = ' '
				} else {
					t.Leader = []rune(s)[0]
				}
			}
		default:
			lcFail("table of contents setting %s", name)
		}
	})
	if st := lcObj(spec["style"]); st != nil {
		t.Style = lcTocStyle(st)
	}
	if ls := lcObj(spec["level_styles"]); ls != nil {
		styles := map[int]layout.TextStyle{}
		before := map[int]float64{}
		for _, k := range sortedKeys(ls) {
			n := 0
			fmt.Sscanf(k, "%d", &n)
			o := lcObj(ls[k])
			styles[n] = lcTocStyleOver(t.Style, o)
			if lcHas(o, "space_before") {
				before[n] = lcNum(o["space_before"])
			}
		}
		t.LevelSpaceBefore = func(level int) float64 { return before[level] }
		t.LevelStyle = func(level int) layout.TextStyle {
			if s, ok := styles[level]; ok {
				return s
			}
			return t.Style
		}
	}
	return t
}

func lcTocStyle(m map[string]any) layout.TextStyle {
	return lcTocStyleOver(layout.TextStyle{}, m)
}

func lcTocStyleOver(st layout.TextStyle, m map[string]any) layout.TextStyle {
	for _, k := range sortedKeys(m) {
		switch k {
		case "size":
			st.Size = lcNum(m[k])
		case "weight":
			st.Weight = lcInt(m[k])
		case "italic":
			st.Italic = lcBool(m[k])
		case "color":
			st.Color = lcColorPtr(m[k])
		case "line_spacing":
			st.LineHeight = lcNum(m[k])
		case "space_before":
		default:
			lcFail("table of contents style %s", k)
		}
	}
	return st
}

func (b *lcBuilder) pageNumberText(spec map[string]any) layout.Element {
	p := &layout.PageNumberText{Format: lcStr(spec["format"])}
	lcCalls(spec, func(name string, a []any) {
		switch name {
		case "align_left", "align_right", "align_center", "align_start", "align_end":
			h, _, _ := lcHAlign(name)
			// The zero Alignment of a page number means the end edge, so an explicit start is the left edge here.
			p.Align = map[layout.HAlign]layout.Alignment{layout.HLeft: layout.AlignLeft, layout.HRight: layout.AlignRight,
				layout.HCenter: layout.AlignCenter, layout.HStart: layout.AlignLeft, layout.HEnd: layout.AlignEnd}[h]
		case "reserved_digits":
			p.ReservedDigits = lcInt(a[0])
		default:
			b.styleCall(&p.Style, name, a)
		}
	})
	return p
}

func (b *lcBuilder) dynamicText(spec map[string]any) layout.Element {
	parts := lcArr(spec["parts"])
	d := layout.DynamicText{}
	if n := len(b.hasAlign); n > 0 && b.hasAlign[n-1] {
		d.Align = b.slotAlign[n-1]
	}
	d.MakeValues = func(pv layout.PageValues) string {
		var sb strings.Builder
		for _, p := range parts {
			m := lcObj(p)
			if m == nil {
				sb.WriteString(lcStr(p))
				continue
			}
			key := lcStr(m["key"])
			opt := func(v string, ok bool) string {
				if ok {
					return v
				}
				if lcHas(m, "none") {
					return lcStr(m["none"])
				}
				return ""
			}
			amount := func(a layout.Amount) string {
				if f := lcStr(m["format"]); f != "" {
					return lcFormatAmount(a, f)
				}
				return a.String()
			}
			switch lcStr(m["value"]) {
			case "page_index":
				fmt.Fprint(&sb, pv.Index)
			case "section_index":
				fmt.Fprint(&sb, pv.Section)
			case "page_number":
				fmt.Fprint(&sb, pv.Number)
			case "page_label":
				sb.WriteString(strings.TrimPrefix(pv.Label, pv.LabelPrefix))
			case "sum":
				sb.WriteString(amount(pv.Sum(key)))
			case "total":
				sb.WriteString(amount(pv.Total(key)))
			case "brought_forward":
				sb.WriteString(amount(pv.BroughtForward(key)))
			case "first":
				sb.WriteString(opt(pv.First(key)))
			case "last":
				sb.WriteString(opt(pv.Last(key)))
			case "current":
				sb.WriteString(opt(pv.Current(key)))
			case "entering":
				sb.WriteString(opt(pv.Entering(key)))
			default:
				lcFail("page value %v", m["value"])
			}
		}
		return sb.String()
	}
	lcCalls(spec, func(name string, a []any) {
		switch name {
		case "align_left", "align_right", "align_center", "align_start", "align_end":
			h, _, _ := lcHAlign(name)
			d.Align = map[layout.HAlign]layout.Alignment{layout.HLeft: layout.AlignLeft, layout.HRight: layout.AlignRight,
				layout.HCenter: layout.AlignCenter, layout.HStart: layout.AlignStart, layout.HEnd: layout.AlignEnd}[h]
		case "sample":
			d.Sample = lcStr(a[0])
		default:
			b.styleCall(&d.Style, name, a)
		}
	})
	return d
}

// lcFormatAmount writes an amount in the invariant culture's "N<places>" form: digit groups of three
// separated by commas and the given number of decimals.
func lcFormatAmount(a layout.Amount, f string) string {
	places := 2
	if len(f) > 1 {
		fmt.Sscanf(f[1:], "%d", &places)
	}
	s := a.Fixed(places)
	neg := strings.HasPrefix(s, "-")
	s = strings.TrimPrefix(s, "-")
	whole, frac, _ := strings.Cut(s, ".")
	var g []byte
	for i := range whole {
		if i > 0 && (len(whole)-i)%3 == 0 {
			g = append(g, ',')
		}
		g = append(g, whole[i])
	}
	out := string(g)
	if frac != "" {
		out += "." + frac
	}
	if neg {
		out = "-" + out
	}
	return out
}

// richText is a text whose parts are spans and page numbers.
func (b *lcBuilder) richText(spec map[string]any) layout.Element {
	var spans []any
	for _, p := range lcArr(spec["parts"]) {
		spans = append(spans, p)
	}
	return b.text(map[string]any{"spans": spans, "format": spec["format"]})
}

// pageNumberElement builds the PageNumber element from its property bag.
func (b *lcBuilder) pageNumberElement(p map[string]any) layout.Element {
	e := &layout.PageNumber{}
	for _, k := range sortedKeys(p) {
		v := p[k]
		switch k {
		case "kind":
			switch lcStr(v) {
			case "current":
			case "document_total":
				e.Kind = layout.DocumentPages
			case "section_total":
				e.Kind = layout.SectionPages
			default:
				lcFail("page number kind %v", v)
			}
		case "alignment":
			switch lcStr(v) {
			case "start":
			case "end":
				e.Align = layout.AlignEnd
			case "center":
				e.Align = layout.AlignCenter
			default:
				lcFail("page number alignment %v", v)
			}
		case "size":
			e.Style.Size = lcNum(v)
		case "weight":
			e.Style.Weight = lcInt(v)
		case "font_name":
			e.Style.Families = []string{lcStr(v)}
		case "line_spacing":
			e.Style.LineHeight = lcNum(v)
		case "reserved_digits":
			e.ReservedDigits = lcInt(v)
		case "color":
			e.Style.Color = lcColorPtr(v)
		default:
			lcFail("page number property %s", k)
		}
	}
	return e
}

var _ = errors.New
