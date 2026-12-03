package main

import (
	"bytes"
	"errors"
	"strings"

	"recursiveai.org/go/onepdf"
	"recursiveai.org/go/onepdf/layout"
)

// lcDocumentID is the fixed document ID of every layout output, so two layouts of one description are the same bytes.
var lcDocumentID = []byte{1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16}

var lcPageSlots = []string{"header", "footer", "first_page_header", "first_page_footer", "even_page_header", "even_page_footer",
	"background", "foreground", "content"}

// lcDoc is a composed document with the PDF options its description sets.
type lcDoc struct {
	doc  *layout.Document
	opts []layout.PDFOption
	w    []onepdf.WriterOption
	set  map[string]any
}

// lcCompose builds the library's document from a description.
func lcCompose(desc map[string]any, inputs map[string][]byte) *lcDoc {
	b := &lcBuilder{inputs: inputs}
	reg, err := lcFonts(lcObj(desc["fonts"]), inputs, false)
	if err != nil {
		panic(lcError{err})
	}
	d := &layout.Document{Fonts: reg}
	out := &lcDoc{doc: d}
	for _, k := range sortedKeys(desc) {
		v := desc[k]
		if k != "pages" && k != "default_text_style" && k != "widows_and_orphans" && k != "fonts" && k != "options" && k != "viewer_preferences" && k != "print" {
			// A list is the argument list of the call: {"debug": [true]}, {"keywords": [["a", "b"]]}.
			if a, ok := v.([]any); ok && len(a) == 1 {
				v = a[0]
			}
		}
		switch k {
		case "fonts", "pages", "viewer_preferences":
		case "print":
			lcFail("print geometry")
		case "direction":
			d.Direction = lcDirection(lcStr(v))
		case "default_text_style":
			d.DefaultStyle = b.styleList(v)
		case "tagged":
			if !lcBool(v) {
				d.Options.Untagged = true
			}
		case "title":
			out.opts = append(out.opts, layout.WithTitle(lcStr(v)))
		case "author":
			out.opts = append(out.opts, layout.WithAuthor(lcStr(v)))
		case "subject":
			out.opts = append(out.opts, layout.WithSubject(lcStr(v)))
		case "keywords":
			out.opts = append(out.opts, layout.WithKeywords(lcKeywords(v)))
		case "language":
			out.opts = append(out.opts, layout.WithLanguage(lcStr(v)))
		case "widows_and_orphans":
			a := lcArr(v)
			d.Options.Widows, d.Options.Orphans = lcInt(a[0]), lcInt(a[1])
		case "max_pages":
			d.Options.MaxPages = lcInt(v)
		case "debug":
			d.Options.Debug = lcBool(v)
		case "line_breaking":
			if lcStr(v) == "knuth_plass" {
				b.breaking = layout.BreakKnuthPlass
			}
		case "options":
			out.options(b, d, lcObj(v))
		default:
			lcFail("document setting %s", k)
		}
	}
	for _, p := range lcArr(desc["pages"]) {
		d.Sections = append(d.Sections, b.section(lcObj(p)))
	}
	return out
}

func (o *lcDoc) options(b *lcBuilder, d *layout.Document, m map[string]any) {
	for _, k := range sortedKeys(m) {
		v := m[k]
		switch k {
		case "tagged":
			d.Options.Untagged = !lcBool(v)
		case "debug":
			d.Options.Debug = lcBool(v)
		case "max_pages":
			d.Options.MaxPages = lcInt(v)
		case "widows":
			d.Options.Widows = lcInt(v)
		case "orphans":
			d.Options.Orphans = lcInt(v)
		case "line_break_mode":
			if lcStr(v) == "knuth_plass" {
				b.breaking = layout.BreakKnuthPlass
			}
		case "knuth_plass":
			kp := lcKnuthPlass(lcObj(v))
			b.kp = &kp
		case "table_of_contents":
			d.ResolveContents = lcBool(v)
		case "color_palette":
			d.Options.ColorPalette = lcPalette(v)
		case "fonts":
			lcFail("a separate font registry in the options")
		default:
			lcFail("document option %s", k)
		}
	}
}

func (b *lcBuilder) styleList(v any) layout.TextStyle {
	var st layout.TextStyle
	for _, call := range lcArr(v) {
		ca := lcArr(call)
		if len(ca) == 0 {
			ca = []any{call}
		}
		b.styleCall(&st, lcStr(ca[0]), ca[1:])
	}
	return st
}

func lcNumberStyleOf(s string) layout.NumberStyle { return lcNumberStyle(s) }

func (b *lcBuilder) section(p map[string]any) *layout.Section {
	s := &layout.Section{}
	var style *layout.TextStyle
	landscape, portrait := false, false
	for _, k := range sortedKeys(p) {
		v := p[k]
		switch k {
		case "size":
			s.Size = lcPageSize(v)
		case "margin":
			a, ok := v.([]any)
			if !ok {
				a = []any{v}
			}
			s.Margin = lcInsets(a)
		case "direction":
			s.Direction = lcDirection(lcStr(v))
		case "landscape":
			landscape = lcBool(v)
		case "portrait":
			portrait = lcBool(v)
		case "number_style":
			s.NumberStyle = lcNumberStyleOf(lcStr(v))
		case "start_number":
			// A number below one counts as one; the engine's 0 means "continue".
			s.StartNumber = max(lcInt(v), 1)
		case "label_prefix":
			s.LabelPrefix = lcStr(v)
		case "default_text_style":
			st := b.styleList(v)
			style = &st
		case "print":
			lcFail("print geometry")
		}
	}
	if s.Size == (layout.Size{}) {
		s.Size = layout.A4
	}
	if _, ok := p["margin"]; !ok {
		s.Margin = layout.Insets{Top: 36, Right: 36, Bottom: 36, Left: 36}
	}
	if landscape && s.Size.W < s.Size.H || portrait && s.Size.W > s.Size.H {
		s.Size = layout.Size{W: s.Size.H, H: s.Size.W}
	}
	slot := func(name string) layout.Element {
		m := lcObj(p[name])
		if m == nil {
			return nil
		}
		e := b.node(m)
		if style != nil {
			e = layout.WithStyle{Style: *style, Child: e}
		}
		return e
	}
	s.Header, s.Footer = slot("header"), slot("footer")
	s.FirstHeader, s.FirstFooter = slot("first_page_header"), slot("first_page_footer")
	s.EvenHeader, s.EvenFooter = slot("even_page_header"), slot("even_page_footer")
	s.Background, s.Foreground, s.Content = slot("background"), slot("foreground"), slot("content")
	return s
}

// lcError carries an error out of lcCompose.
type lcError struct{ err error }

// lcWrite lays the document out and returns the PDF bytes.
func (d *lcDoc) write() ([]byte, []layout.Diagnostic, error) {
	var buf bytes.Buffer
	opts := append([]layout.PDFOption{layout.WithWriterOptions(onepdf.WithWriterDocumentID(lcDocumentID))}, d.opts...)
	diags, err := d.doc.WritePDF(&buf, opts...)
	return buf.Bytes(), diags, err
}

func lcErrorResult(err error) result {
	msg := err.Error()
	switch {
	case errors.Is(err, layout.ErrOverflow):
		msg = "PdfLayoutException: " + msg
	}
	return errorResult("other", msg)
}

// lcKeywords reads a keyword text or a list of keywords, written comma separated without empty entries.
func lcKeywords(v any) string {
	if a, ok := v.([]any); ok {
		var ks []string
		for _, k := range a {
			if t := strings.TrimSpace(lcStr(k)); t != "" {
				ks = append(ks, t)
			}
		}
		return strings.Join(ks, ", ")
	}
	return lcStr(v)
}

// lcPageSize reads a size: a name of the documented set or a width and height in points.
func lcPageSize(v any) layout.Size {
	if n, ok := v.(string); ok {
		sizes := map[string]layout.Size{"a0": layout.A0, "a1": layout.A1, "a2": layout.A2, "a3": layout.A3, "a4": layout.A4, "a5": layout.A5,
			"a6": layout.A6, "b4": layout.B4, "b5": layout.B5, "letter": layout.Letter, "legal": layout.Legal, "tabloid": layout.Tabloid,
			"executive": layout.Executive}
		if sz, ok := sizes[n]; ok {
			return sz
		}
		lcFail("page size %s", n)
	}
	a := lcArr(v)
	return layout.Size{W: lcLen(a[0]), H: lcLen(a[1])}
}

// lcUnwrap turns a one-element argument list into its element.
func lcUnwrap(v any) any {
	if a, ok := v.([]any); ok && len(a) == 1 {
		return a[0]
	}
	return v
}

// lcPalette reads a palette: default, light, dark or {"index": n}.
func lcPalette(v any) layout.ColorPalette {
	if m := lcObj(v); m != nil {
		return layout.PaletteIndex(lcInt(m["index"]))
	}
	switch lcStr(v) {
	case "default":
		return layout.PaletteDefault
	case "light":
		return layout.PaletteLight
	case "dark":
		return layout.PaletteDark
	}
	lcFail("palette %v", v)
	return layout.PaletteDefault
}
