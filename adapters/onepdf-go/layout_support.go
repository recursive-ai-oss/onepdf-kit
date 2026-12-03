package main

import (
	"encoding/base64"
	"encoding/json"
	"fmt"
	"strconv"
	"strings"

	"recursiveai.org/go/onepdf/fonts"
	"recursiveai.org/go/onepdf/layout"
)

// lcUnsupported is raised (as a panic value) where a case asks for something the library has no way to do.
type lcUnsupported string

func lcFail(format string, a ...any) { panic(lcUnsupported(fmt.Sprintf(format, a...))) }

// lcRun runs f and turns an unsupported request or a layout error into the kit's answer.
func lcRun(f func() result) (res result) {
	defer func() {
		if r := recover(); r != nil {
			if u, ok := r.(lcUnsupported); ok {
				res = unsupported(string(u))
				return
			}
			panic(r)
		}
	}()
	return f()
}

func lcDecode(raw json.RawMessage) any {
	var v any
	d := json.NewDecoder(strings.NewReader(string(raw)))
	if d.Decode(&v) != nil {
		return nil
	}
	return v
}

func lcObj(v any) map[string]any {
	m, _ := v.(map[string]any)
	return m
}

func lcArr(v any) []any {
	a, _ := v.([]any)
	return a
}

func lcStr(v any) string {
	s, _ := v.(string)
	return s
}

func lcNum(v any) float64 {
	switch n := v.(type) {
	case float64:
		return n
	case json.Number:
		f, _ := n.Float64()
		return f
	case string:
		f, _ := strconv.ParseFloat(n, 64)
		return f
	}
	lcFail("expected a number, got %v", v)
	return 0
}

func lcInt(v any) int { return int(lcNum(v)) }

func lcBool(v any) bool { b, _ := v.(bool); return b }

func lcHas(m map[string]any, k string) bool { _, ok := m[k]; return ok }

// lcInputs decodes the request's named inputs.
func lcInputs(c *call) map[string][]byte {
	out := map[string][]byte{}
	for k, v := range c.req.Inputs {
		if b, err := base64.StdEncoding.DecodeString(v); err == nil {
			out[k] = b
		}
	}
	return out
}

// lcFonts builds the font registry of a document or paragraph description: the Liberation faces and aliases
// (unless empty), then the faces, aliases, default and fallbacks the case lists.
func lcFonts(spec map[string]any, inputs map[string][]byte, empty bool) (*layout.Fonts, error) {
	var reg *layout.Fonts
	if empty {
		reg = layout.NewFonts()
	} else {
		reg = fonts.LayoutFonts()
	}
	for _, f := range lcArr(spec["add"]) {
		m := lcObj(f)
		data, ok := inputs[lcStr(m["input"])]
		if !ok {
			lcFail("font input %q is not supplied", lcStr(m["input"]))
		}
		fs := layout.FontSpec{Family: lcStr(m["family"])}
		if lcHas(m, "weight") {
			fs.Weight = lcInt(m["weight"])
		}
		fs.Italic = lcBool(m["italic"])
		if lcHas(m, "width") {
			fs.Width = lcInt(m["width"])
		} else {
			fs.Width = 5
		}
		if lcHas(m, "face_index") {
			fs.Index = lcInt(m["face_index"])
		}
		if _, err := reg.Add(data, fs); err != nil {
			return nil, err
		}
	}
	if al := lcObj(spec["aliases"]); al != nil {
		for _, k := range sortedKeys(al) {
			reg.AddAlias(k, lcStr(al[k]))
		}
	}
	if lcHas(spec, "use_system_fonts") {
		lcFail("system font providers are not part of the layout package")
	}
	if lcHas(spec, "default_family") {
		reg.Default = lcStr(spec["default_family"])
	}
	for _, f := range lcArr(spec["fallback_families"]) {
		reg.Fallback = append(reg.Fallback, lcStr(f))
	}
	return reg, nil
}

func sortedKeys(m map[string]any) []string {
	ks := make([]string, 0, len(m))
	for k := range m {
		ks = append(ks, k)
	}
	sortStrings(ks)
	return ks
}

var lcNamedColors = map[string]layout.Color{
	"black": {R: 0, G: 0, B: 0}, "white": {R: 255, G: 255, B: 255}, "red": {R: 255, G: 0, B: 0}, "green": {R: 0, G: 128, B: 0},
	"blue": {R: 0, G: 0, B: 255}, "yellow": {R: 255, G: 255, B: 0}, "grey": {R: 128, G: 128, B: 128}, "gray": {R: 128, G: 128, B: 128},
	"lightgrey": {R: 211, G: 211, B: 211}, "lightgray": {R: 211, G: 211, B: 211}, "darkgrey": {R: 169, G: 169, B: 169},
	"orange": {R: 255, G: 165, B: 0}, "purple": {R: 128, G: 0, B: 128}, "cyan": {R: 0, G: 255, B: 255}, "magenta": {R: 255, G: 0, B: 255},
	"lime": {R: 0, G: 255, B: 0}, "navy": {R: 0, G: 0, B: 128}, "teal": {R: 0, G: 128, B: 128}, "maroon": {R: 128, G: 0, B: 0},
}

// lcColor reads "#rrggbb", a colour name or {"gray": g}.
func lcColor(v any) layout.Color {
	switch x := v.(type) {
	case string:
		if strings.HasPrefix(x, "#") && len(x) == 7 {
			n, err := strconv.ParseUint(x[1:], 16, 32)
			if err == nil {
				return layout.Color{R: uint8(n >> 16), G: uint8(n >> 8), B: uint8(n)}
			}
		}
		if c, ok := lcNamedColors[strings.ToLower(strings.ReplaceAll(strings.ReplaceAll(x, "_", ""), "-", ""))]; ok {
			return c
		}
	case map[string]any:
		if g, ok := x["gray"]; ok {
			b := uint8(lcNum(g)*255 + 0.5)
			return layout.Color{R: b, G: b, B: b}
		}
		if _, ok := x["rgb"]; ok {
			a := lcArr(x["rgb"])
			return layout.Color{R: uint8(lcNum(a[0])*255 + 0.5), G: uint8(lcNum(a[1])*255 + 0.5), B: uint8(lcNum(a[2])*255 + 0.5)}
		}
	}
	lcFail("colour %v", v)
	return layout.Color{}
}

func lcColorPtr(v any) *layout.Color { c := lcColor(v); return &c }

// lcStyle reads a text style object (the paragraph operation's `style`).
func lcStyle(m map[string]any) layout.TextStyle {
	var s layout.TextStyle
	for _, k := range sortedKeys(m) {
		v := m[k]
		switch k {
		case "families":
			for _, f := range lcArr(v) {
				s.Families = append(s.Families, lcStr(f))
			}
		case "size":
			s.Size = lcNum(v)
		case "weight":
			s.Weight = lcInt(v)
		case "width":
			s.Width = lcInt(v)
		case "italic":
			s.Italic = lcBool(v)
		case "color":
			s.Color = lcColorPtr(v)
		case "letter_spacing":
			s.LetterSpacing = lcNum(v)
		case "line_height", "line_spacing":
			s.LineHeight = lcNum(v)
		case "underline":
			s.Underline = lcBool(v)
		case "strike":
			s.Strike = lcBool(v)
		case "language":
			s.Language = lcStr(v)
		case "features":
			for _, f := range lcArr(v) {
				s.Features = append(s.Features, lcFeature(lcArr(f)))
			}
		default:
			lcFail("no text style member %s", k)
		}
	}
	return s
}

// lcFeature reads ["liga"], ["liga", false] or ["salt", 2].
func lcFeature(a []any) layout.Feature {
	f := layout.Feature{Tag: lcStr(a[0]), Value: 1}
	if len(a) > 1 {
		switch x := a[1].(type) {
		case bool:
			if !x {
				f.Value = 0
			}
		default:
			f.Value = uint32(lcInt(x))
		}
	}
	return f
}

// lcTableHyphenator answers from a table in the case: {"words": {"extraordinary": [5, 8]}}.
type lcTableHyphenator map[string][]int

func (h lcTableHyphenator) Hyphenate(word, _ string) []int { return h[word] }

func lcHyphenator(v any) layout.Hyphenator {
	h := lcTableHyphenator{}
	w := lcObj(lcObj(v)["words"])
	for k, o := range w {
		var offs []int
		for _, x := range lcArr(o) {
			offs = append(offs, lcInt(x))
		}
		h[k] = offs
	}
	return h
}

func lcKnuthPlass(m map[string]any) layout.KnuthPlassOptions {
	o := layout.DefaultKnuthPlass()
	for _, k := range sortedKeys(m) {
		v := m[k]
		switch k {
		case "tolerance":
			o.Tolerance = lcInt(v)
		case "pre_tolerance":
			o.PreTolerance = lcInt(v)
		case "line_penalty":
			o.LinePenalty = lcInt(v)
		case "hyphen_penalty":
			o.HyphenPenalty = lcInt(v)
		case "explicit_hyphen_penalty":
			o.ExplicitHyphenPenalty = lcInt(v)
		case "consecutive_hyphen_demerits":
			o.ConsecutiveHyphenDemerits = lcInt(v)
		case "final_hyphen_demerits":
			o.FinalHyphenDemerits = lcInt(v)
		case "adjacent_fitness_demerits":
			o.AdjacentFitnessDemerits = lcInt(v)
		case "looseness":
			o.Looseness = lcInt(v)
		case "emergency_stretch":
			o.EmergencyStretch = lcNum(v)
		default:
			lcFail("no Knuth-Plass option %s", k)
		}
	}
	return o
}

func lcAlignment(s string) layout.Alignment {
	switch s {
	case "start":
		return layout.AlignStart
	case "end":
		return layout.AlignEnd
	case "left":
		return layout.AlignLeft
	case "right":
		return layout.AlignRight
	case "center":
		return layout.AlignCenter
	case "justify":
		return layout.AlignJustify
	}
	lcFail("alignment %q", s)
	return 0
}

func lcDirection(s string) layout.Direction {
	switch s {
	case "auto":
		return layout.Auto
	case "left_to_right", "ltr":
		return layout.LTR
	case "right_to_left", "rtl":
		return layout.RTL
	}
	lcFail("direction %q", s)
	return 0
}
