package main

import (
	"encoding/json"
	"math"
	"strconv"

	"recursiveai.org/go/onepdf"
)

// The extract operation (docs/extraction-json.md): text extraction in the
// versioned extraction JSON plus what that form leaves out. The page-reading
// variants (via page, document, extractor...) live in op_extract_doc.go.

func init() {
	register(&operation{name: "extract", caps: []string{"extract:analyze", "extract:extractor"}, run: opExtract})
}

func opExtract(c *call) result {
	args := c.req.Args
	via := argString(args, "via")
	if via == "" {
		via = "page"
	}
	opts, err := extractOptions(args)
	if err != nil {
		return unsupported(err.Error())
	}
	jsonOpts := extractJSONOptions(args)
	var pages []*onepdf.PageText
	var extractorPageCount *int
	if via == "analyze" {
		page, err := glyphPage(args)
		if err != nil {
			return result{"status": "crash", "detail": err.Error()}
		}
		pages = append(pages, onepdf.AnalyzeGlyphs(page, opts...))
		return extractAnswer(args, pages, jsonOpts, nil)
	}
	return extractFromDocument(c, via, opts, jsonOpts, &pages, &extractorPageCount)
}

func argBool(args map[string]json.RawMessage, key string) bool {
	var b bool
	if raw, ok := args[key]; ok {
		_ = json.Unmarshal(raw, &b)
	}
	return b
}

func extractJSONOptions(args map[string]json.RawMessage) []onepdf.TextJSONOption {
	var jo struct {
		IncludeGlyphs *bool `json:"includeGlyphs"`
		Indented      *bool `json:"indented"`
	}
	if raw, ok := args["json"]; ok {
		_ = json.Unmarshal(raw, &jo)
	}
	var out []onepdf.TextJSONOption
	if jo.IncludeGlyphs != nil {
		out = append(out, onepdf.WithJSONGlyphs(*jo.IncludeGlyphs))
	}
	if jo.Indented != nil {
		out = append(out, onepdf.WithJSONIndent(*jo.Indented))
	}
	return out
}

type unsupportedOption string

func (u unsupportedOption) Error() string { return string(u) }

func extractOptions(args map[string]json.RawMessage) ([]onepdf.TextOption, error) {
	raw, ok := args["options"]
	if !ok {
		return nil, nil
	}
	var m map[string]json.RawMessage
	if err := json.Unmarshal(raw, &m); err != nil {
		return nil, err
	}
	// Keys are applied in sorted order so the result never depends on map iteration.
	keys := make([]string, 0, len(m))
	for k := range m {
		keys = append(keys, k)
	}
	sortStrings(keys)
	var out []onepdf.TextOption
	for _, k := range keys {
		v := m[k]
		var b bool
		isBool := json.Unmarshal(v, &b) == nil
		switch k {
		case "mode":
			var s string
			_ = json.Unmarshal(v, &s)
			switch s {
			case "reading":
				out = append(out, onepdf.WithTextMode(onepdf.TextReadingOrder))
			case "content":
				out = append(out, onepdf.WithTextMode(onepdf.TextContentOrder))
			case "layout":
				out = append(out, onepdf.WithTextMode(onepdf.TextLayout))
			default:
				return nil, unsupportedOption("unknown mode " + s)
			}
		case "collapseDuplicates":
			out = append(out, onepdf.WithCollapseDuplicates(b))
		case "decomposeLigatures":
			out = append(out, onepdf.WithDecomposeLigatures(b))
		case "detectHeadersAndFooters":
			out = append(out, onepdf.WithDetectHeadersAndFooters(b))
		case "excludeHeadersAndFooters":
			out = append(out, onepdf.WithExcludeHeadersAndFooters(b))
		case "foldCompatibilityForms":
			out = append(out, onepdf.WithFoldCompatibilityForms(b))
		case "includeClippedAndOffPage":
			out = append(out, onepdf.WithIncludeClippedAndOffPage(b))
		case "joinHyphenatedWords":
			out = append(out, onepdf.WithJoinHyphenatedWords(b))
		case "removeBidiControls":
			out = append(out, onepdf.WithRemoveBidiControls(b))
		case "useStructureTree":
			out = append(out, onepdf.WithUseStructureTree(b))
		case "maxDegreeOfParallelism":
			var n int
			_ = json.Unmarshal(v, &n)
			out = append(out, onepdf.WithTextParallelism(n))
		case "retainGlyphs":
			if isBool && string(v) != "null" {
				out = append(out, onepdf.WithRetainGlyphs(b))
			}
		default:
			return nil, unsupportedOption("unknown option " + k)
		}
	}
	return out, nil
}

// glyphPage reads the glyphs of `via: analyze`.
func glyphPage(args map[string]json.RawMessage) (onepdf.GlyphPage, error) {
	var in struct {
		Index  int     `json:"index"`
		Width  float64 `json:"width"`
		Height float64 `json:"height"`
		Glyphs []struct {
			Text           string     `json:"text"`
			Matrix         [6]float64 `json:"matrix"`
			Advance        float64    `json:"advance"`
			Vertical       bool       `json:"vertical"`
			RenderMode     int        `json:"renderMode"`
			Visible        *bool      `json:"visible"`
			Clipped        bool       `json:"clipped"`
			FillColor      *int32     `json:"fillColor"`
			MCID           *int       `json:"mcid"`
			FontID         *int       `json:"fontId"`
			Font           *string    `json:"font"`
			ActualTextSpan int        `json:"actualTextSpan"`
			ActualText     *string    `json:"actualText"`
			Ascent         *float64   `json:"ascent"`
			Descent        *float64   `json:"descent"`
		} `json:"glyphs"`
	}
	if err := json.Unmarshal(args["page"], &in); err != nil {
		return onepdf.GlyphPage{}, err
	}
	pg := onepdf.GlyphPage{Index: in.Index, Width: in.Width, Height: in.Height}
	for _, g := range in.Glyphs {
		tg := onepdf.TextGlyph{
			Text: g.Text, Advance: g.Advance, Vertical: g.Vertical, RenderMode: g.RenderMode, Clipped: g.Clipped,
			Color: -1, MCID: -1, FontID: -1, Span: g.ActualTextSpan,
		}
		tg.Matrix.A, tg.Matrix.B, tg.Matrix.C, tg.Matrix.D, tg.Matrix.E, tg.Matrix.F = g.Matrix[0], g.Matrix[1], g.Matrix[2], g.Matrix[3], g.Matrix[4], g.Matrix[5]
		if g.Visible != nil {
			tg.Invisible = !*g.Visible
		}
		if g.FillColor != nil {
			tg.Color = *g.FillColor
		}
		if g.MCID != nil {
			tg.MCID = *g.MCID
		}
		if g.FontID != nil {
			tg.FontID = *g.FontID
		}
		if g.Font != nil {
			tg.Font = *g.Font
		}
		if g.ActualText != nil {
			tg.ActualText, tg.HasActualText = *g.ActualText, true
		}
		if g.Ascent != nil {
			tg.Ascent = *g.Ascent
		}
		if g.Descent != nil {
			tg.Descent = *g.Descent
		}
		pg.Glyphs = append(pg.Glyphs, tg)
	}
	return pg, nil
}

func round3(v float64) float64 {
	r := math.RoundToEven(v*1000) / 1000
	if r == 0 {
		return 0
	}
	return r
}

func extractAnswer(args map[string]json.RawMessage, pages []*onepdf.PageText, jsonOpts []onepdf.TextJSONOption, extractorPageCount *int) result {
	res := result{}
	text := onepdf.TextJSON(pages, jsonOpts...)
	// The indented form spans lines; the protocol carries one line per answer, so it is re-emitted compactly.
	compact := onepdf.TextJSON(pages, append(append([]onepdf.TextJSONOption(nil), jsonOpts...), onepdf.WithJSONIndent(false))...)
	res["extraction"] = json.RawMessage(compact)
	if argBool(args, "raw") {
		res["jsonFormat"] = onepdf.TextJSONFormat
		res["jsonVersion"] = onepdf.TextJSONVersion
		res["jsonText"] = string(text)
		res["jsonWritten"] = string(text)
	}
	if extractorPageCount != nil {
		res["extractorPageCount"] = *extractorPageCount
	}
	withText := argBool(args, "withText")
	var plist []map[string]any
	for _, p := range pages {
		gl := p.Glyphs()
		entry := map[string]any{"glyphCount": len(gl), "text": p.Text(), "wordCount": countWords(p)}
		var gout []map[string]any
		for _, g := range gl {
			m := map[string]any{"span": g.Span, "ascent": round3(g.Ascent), "descent": round3(g.Descent), "size": round3(g.Size())}
			if g.HasActualText {
				m["actualText"] = g.ActualText
			} else {
				m["actualText"] = nil
			}
			ax, ay := g.Matrix.Apply(0.25, 0.5)
			m["applied"] = []float64{round3(ax), round3(ay)}
			if withText {
				cp := g.WithText("*")
				m["copyText"] = cp.Text
				m["copySameMatrix"] = cp.Matrix == g.Matrix && cp.Advance == g.Advance && cp.RenderMode == g.RenderMode
			}
			m["clipped"] = g.Clipped
			m["fillColor"] = g.Color
			ox, oy := g.Origin()
			m["origin"] = []float64{round3(ox), round3(oy)}
			q := g.Quad()
			quad := make([]float64, 0, 8)
			for _, pt := range q {
				quad = append(quad, round3(pt.X), round3(pt.Y))
			}
			m["quad"] = quad
			gout = append(gout, m)
		}
		if gout == nil {
			gout = []map[string]any{}
		}
		entry["glyphs"] = gout
		plist = append(plist, entry)
	}
	res["pages"] = plist
	if raw, ok := args["texts"]; ok {
		var modes []string
		_ = json.Unmarshal(raw, &modes)
		var tl []map[string]string
		for _, p := range pages {
			m := map[string]string{}
			for _, name := range modes {
				switch name {
				case "reading":
					m[name] = p.TextIn(onepdf.TextReadingOrder)
				case "content":
					m[name] = p.TextIn(onepdf.TextContentOrder)
				case "layout":
					m[name] = p.TextIn(onepdf.TextLayout)
				default:
					return unsupported("unknown text mode " + strconv.Quote(name))
				}
			}
			tl = append(tl, m)
		}
		res["texts"] = tl
	}
	if argBool(args, "readGlyphs") {
		var rl []map[string]any
		for _, p := range pages {
			gl, err := p.ReadGlyphs()
			if err != nil {
				return fromError(err)
			}
			var sb []byte
			for _, g := range gl {
				sb = append(sb, g.Text...)
			}
			rl = append(rl, map[string]any{"count": len(gl), "text": string(sb)})
		}
		res["readGlyphs"] = rl
	}
	return res
}

func countWords(p *onepdf.PageText) int {
	n := 0
	for range p.Words() {
		n++
	}
	return n
}
