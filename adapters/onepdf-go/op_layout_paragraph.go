package main

import (
	"errors"
	"strings"
	"unicode/utf8"

	"recursiveai.org/go/onepdf/layout"
)

func init() {
	register(&operation{name: "layout_paragraph", run: opLayoutParagraph})
}

// lcU16 maps byte offsets of s to UTF-16 code unit offsets, which the kit counts in.
func lcU16(s string) []int {
	m := make([]int, len(s)+1)
	n := 0
	for i, r := range s {
		m[i] = n
		w := 1
		if r >= 0x10000 {
			w = 2
		}
		for j := i + 1; j < len(s) && !utf8.RuneStart(s[j]); j++ {
			m[j] = n
		}
		n += w
	}
	m[len(s)] = n
	return m
}

func lcLines(pl *layout.ParagraphLayout, text string) []any {
	out := []any{}
	m := lcU16(text)
	for _, l := range pl.Lines {
		out = append(out, map[string]any{"start": m[l.Start], "end": m[l.End], "top": l.Top, "height": l.Height, "baseline": l.Baseline,
			"width": l.Width, "x": l.X, "ends_with_hyphen": l.Hyphen, "paragraph_end": l.ParagraphEnd, "overflows": l.Overflows})
	}
	return out
}

func opLayoutParagraph(c *call) result {
	return lcRun(func() result {
		a := map[string]any{}
		for k, v := range c.req.Args {
			a[k] = lcDecode(v)
		}
		reg, err := lcFonts(lcObj(a["fonts"]), lcInputs(c), lcBool(a["empty_registry"]))
		if err != nil {
			return errorResult("other", err.Error())
		}
		var p layout.Paragraph
		pm := lcObj(a["paragraph"])
		// A span that gives no style takes the paragraph's default style; a span that gives one is the whole style.
		var defStyle layout.TextStyle
		if ds := lcObj(pm["default_style"]); ds != nil {
			defStyle = lcStyle(ds)
		}
		for _, s := range lcArr(a["spans"]) {
			m := lcObj(s)
			text := lcStr(m["text"])
			if lcHas(m, "repeat") {
				text = strings.Repeat(text, lcInt(m["repeat"]))
			}
			sp := layout.Span{Text: text, Style: defStyle}
			if st := lcObj(m["style"]); st != nil {
				sp.Style = lcStyle(st)
			}
			p.Spans = append(p.Spans, sp)
		}
		for _, k := range sortedKeys(pm) {
			v := pm[k]
			switch k {
			case "alignment":
				p.Align = lcAlignment(lcStr(v))
			case "default_style":
			case "direction":
				p.Direction = lcDirection(lcStr(v))
			case "first_line_indent":
				p.FirstLineIndent = lcNum(v)
			case "hyphenator":
				p.Hyphenator = lcHyphenator(v)
			case "justify_with_letter_spacing":
				p.JustifyWithLetterSpacing = lcBool(v)
			case "knuth_plass":
				o := lcKnuthPlass(lcObj(v))
				p.KnuthPlass = &o
			case "line_break_mode":
				if lcStr(v) == "knuth_plass" {
					p.Breaking = layout.BreakKnuthPlass
				}
			default:
				lcFail("no paragraph member %s", k)
			}
		}
		eng := layout.NewEngine(reg)
		sh, err := eng.Shape(&p)
		if err != nil {
			return errorResult("other", err.Error())
		}
		pl := sh.Layout(lcNum(a["width"]))
		warn := sh.Warnings
		if warn == nil {
			warn = []string{}
		}
		res := result{"text": sh.Text(), "warnings": warn, "min_content": sh.MinContent(), "max_content": sh.MaxContent(),
			"height": pl.Height, "width": pl.Width, "lines": lcLines(pl, sh.Text())}
		if lcHas(a, "split") {
			f, r := pl.Split(lcInt(a["split"]))
			res["split"] = map[string]any{"first": lcLines(f, sh.Text()), "rest": lcLines(r, sh.Text()), "height_of_all": pl.HeightOf(0, len(pl.Lines))}
		}
		_ = errors.Is
		return res
	})
}
