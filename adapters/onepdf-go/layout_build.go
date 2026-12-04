package main

import (
	"fmt"
	"io"
	"recursiveai.org/go/onepdf/tag"
	"strings"

	"recursiveai.org/go/onepdf/layout"
)

// lcBuilder turns the kit's element-tree description (docs/suite-layout.md) into the library's elements.
type lcBuilder struct {
	inputs    map[string][]byte
	breaking  layout.LineBreaking
	kp        *layout.KnuthPlassOptions
	hasTOC    bool               // a table of contents element was built
	tocOff    bool               // the document option turns the table of contents off
	slotAlign []layout.Alignment // alignment a text in the current slot takes
	hasAlign  []bool
}

// lcLen reads a length: a number of points or {"mm": x}, {"cm": x}, {"inch": x}.
func lcLen(v any) float64 {
	if m := lcObj(v); m != nil {
		switch {
		case lcHas(m, "mm"):
			return lcNum(m["mm"]) * 72 / 25.4
		case lcHas(m, "cm"):
			return lcNum(m["cm"]) * 72 / 2.54
		case lcHas(m, "inch"):
			return lcNum(m["inch"]) * 72
		}
		lcFail("length %v", v)
	}
	return lcNum(v)
}

func lcInsets(a []any) layout.Insets {
	switch len(a) {
	case 1:
		return layout.All(lcLen(a[0]))
	case 2:
		h, v := lcLen(a[0]), lcLen(a[1])
		return layout.Insets{Left: h, Right: h, Top: v, Bottom: v}
	case 4:
		return layout.Insets{Top: lcLen(a[0]), Right: lcLen(a[1]), Bottom: lcLen(a[2]), Left: lcLen(a[3])}
	}
	lcFail("insets with %d values", len(a))
	return layout.Insets{}
}

func lcLineStyle(a []any, i int) layout.LineStyle {
	if len(a) <= i {
		return layout.Solid
	}
	switch lcStr(a[i]) {
	case "dashed":
		return layout.Dashed
	case "dotted":
		return layout.Dotted
	}
	return layout.Solid
}

func lcSide(a []any) layout.Side {
	return layout.Side{Width: lcLen(a[0]), Color: lcColor(a[1]), Style: lcLineStyle(a, 2)}
}

func lcGradient(m map[string]any) *layout.Gradient {
	g := &layout.Gradient{}
	switch lcStr(m["gradient"]) {
	case "linear":
		// The kit's angle counts clockwise from "up" (0 runs from the bottom to the top edge); the library's from "right".
		g.Angle = lcNum(m["angle"]) - 90
	case "horizontal":
		g.Angle = 0
	case "vertical":
		g.Angle = 90
	case "circle":
		g.Kind = layout.GradientRadial
		if lcHas(m, "center_x") || lcHas(m, "center_y") {
			cx, cy := 0.5, 0.5
			if lcHas(m, "center_x") {
				cx = lcNum(m["center_x"])
			}
			if lcHas(m, "center_y") {
				cy = lcNum(m["center_y"])
			}
			g.Center = &[2]float64{cx, cy}
		}
		switch lcStr(m["extent"]) {
		case "", "farthest_corner":
		case "closest_corner":
			g.Reach = layout.ReachClosestCorner
		case "closest_side":
			g.Reach = layout.ReachClosestSide
		case "farthest_side":
			g.Reach = layout.ReachFarthestSide
		default:
			lcFail("gradient extent %v", m["extent"])
		}
	default:
		lcFail("gradient %v", m["gradient"])
	}
	for _, s := range lcArr(m["stops"]) {
		st := lcArr(s)
		if len(st) != 2 {
			lcFail("gradient stop %v", s)
		}
		stop := layout.GradientStop{Pos: lcNum(st[0])}
		if cm := lcObj(st[1]); cm != nil && lcHas(cm, "gray") {
			gv := lcNum(cm["gray"])
			stop.Gray = &gv
		} else if cm != nil && lcHas(cm, "cmyk") {
			var k [4]float64
			for i, v := range lcArr(cm["cmyk"]) {
				k[i] = lcNum(v)
			}
			stop.CMYK = &k
		} else {
			stop.Color = lcColor(st[1])
		}
		g.Stops = append(g.Stops, stop)
	}
	return g
}

// ---- decorators ------------------------------------------------------------------------------------------

type lcWrapper func(child layout.Element) layout.Element

type lcBoxer struct {
	cur    *layout.Box
	level  int
	fields map[string]bool
	out    []lcWrapper
}

func (x *lcBoxer) flush() {
	if x.cur != nil {
		b := *x.cur
		x.out = append(x.out, func(c layout.Element) layout.Element { bb := b; bb.Child = c; return &bb })
		x.cur, x.fields, x.level = nil, nil, 0
	}
}

// set puts one box property into the current box when the order allows it (margin, then border, background and
// size, then padding, then alignment), else it starts a new box.
func (x *lcBoxer) set(level int, field string, f func(b *layout.Box)) {
	if x.cur != nil && (level < x.level || x.fields[field]) {
		x.flush()
	}
	if x.cur == nil {
		x.cur, x.fields = &layout.Box{}, map[string]bool{}
	}
	x.level = max(x.level, level)
	x.fields[field] = true
	f(x.cur)
}

func (x *lcBoxer) wrap(w lcWrapper) {
	x.flush()
	x.out = append(x.out, w)
}

func lcHAlign(name string) (layout.HAlign, layout.VAlign, bool) {
	switch name {
	case "align_left":
		return layout.HLeft, 0, true
	case "align_right":
		return layout.HRight, 0, true
	case "align_center":
		return layout.HCenter, 0, true
	case "align_start":
		return layout.HStart, 0, true
	case "align_end":
		return layout.HEnd, 0, true
	}
	return 0, 0, false
}

// decorate wraps inner in the decorators, outside in.
func (b *lcBuilder) decorate(inner layout.Element, decos []any) layout.Element {
	x := &lcBoxer{}
	// A language reaches every element inside, so it is the outermost wrapper whatever its place in the list.
	var langs, rest []any
	for _, d := range decos {
		if c, ok := d.([]any); ok && len(c) > 0 && lcStr(c[0]) == "language" {
			langs = append(langs, d)
		} else {
			rest = append(rest, d)
		}
	}
	decos = append(langs, rest...)
	for _, d := range decos {
		call := lcArr(d)
		if len(call) == 0 {
			if s, ok := d.(string); ok {
				call = []any{s}
			}
		}
		name := lcStr(call[0])
		args := call[1:]
		b.decorator(x, name, args)
	}
	x.flush()
	e := inner
	for i := len(x.out) - 1; i >= 0; i-- {
		e = x.out[i](e)
	}
	return e
}

func (b *lcBuilder) decorator(x *lcBoxer, name string, a []any) {
	side := func(field string, f func(*layout.Box, layout.Side)) {
		s := lcSide(a)
		x.set(1, field, func(bx *layout.Box) { f(bx, s) })
	}
	switch name {
	case "margin":
		in := lcInsets(a)
		x.set(0, "margin", func(bx *layout.Box) { bx.Margin = in })
	case "margin_top", "margin_bottom", "margin_left", "margin_right", "margin_start", "margin_end":
		v := lcLen(a[0])
		x.set(0, name, func(bx *layout.Box) {
			switch name {
			case "margin_top":
				bx.Margin.Top = v
			case "margin_bottom":
				bx.Margin.Bottom = v
			case "margin_left":
				bx.Margin.Left = v
			case "margin_right":
				bx.Margin.Right = v
			case "margin_start":
				bx.Margin.Start = v
			default:
				bx.Margin.End = v
			}
		})
	case "padding":
		in := lcInsets(a)
		x.set(2, "padding", func(bx *layout.Box) { bx.Padding = in })
	case "padding_top", "padding_bottom", "padding_left", "padding_right", "padding_start", "padding_end":
		v := lcLen(a[0])
		x.set(2, name, func(bx *layout.Box) {
			switch name {
			case "padding_top":
				bx.Padding.Top = v
			case "padding_bottom":
				bx.Padding.Bottom = v
			case "padding_left":
				bx.Padding.Left = v
			case "padding_right":
				bx.Padding.Right = v
			case "padding_start":
				bx.Padding.Start = v
			default:
				bx.Padding.End = v
			}
		})
	case "border":
		s := lcSide(a)
		x.set(1, "border", func(bx *layout.Box) {
			bx.Border = layout.Borders{Top: s, Bottom: s, Left: s, Right: s}
		})
	case "border_top":
		side("border_top", func(bx *layout.Box, s layout.Side) { bx.Border.Top = s })
	case "border_bottom":
		side("border_bottom", func(bx *layout.Box, s layout.Side) { bx.Border.Bottom = s })
	case "border_left":
		side("border_left", func(bx *layout.Box, s layout.Side) { bx.Border.Left = s })
	case "border_right":
		side("border_right", func(bx *layout.Box, s layout.Side) { bx.Border.Right = s })
	case "border_start":
		side("border_start", func(bx *layout.Box, s layout.Side) { bx.Border.Start = s })
	case "border_end":
		side("border_end", func(bx *layout.Box, s layout.Side) { bx.Border.End = s })
	case "background":
		if m := lcObj(a[0]); m != nil && lcHas(m, "gradient") {
			g := lcGradient(m)
			x.set(1, "background", func(bx *layout.Box) { bx.Gradient = g; bx.Background = nil })
		} else {
			c := lcColor(a[0])
			x.set(1, "background", func(bx *layout.Box) { bx.Background = &c; bx.Gradient = nil })
		}
	case "rounded":
		r := lcLen(a[0])
		if x.cur == nil {
			x.set(1, "rounded", func(bx *layout.Box) { bx.Radius = r })
		} else {
			x.cur.Radius = r
		}
	case "opacity":
		v := lcNum(a[0])
		x.set(1, "opacity", func(bx *layout.Box) { bx.Opacity = v })
	case "width", "height", "min_width", "max_width", "min_height", "max_height":
		v := lcLen(a[0])
		x.set(1, name, func(bx *layout.Box) {
			switch name {
			case "width":
				bx.Width = v
			case "height":
				bx.Height = v
			case "min_width":
				bx.MinWidth = v
			case "max_width":
				bx.MaxWidth = v
			case "min_height":
				bx.MinHeight = v
			default:
				bx.MaxHeight = v
			}
		})
	case "aspect_ratio":
		v := lcNum(a[0])
		x.set(1, "aspect_ratio", func(bx *layout.Box) { bx.AspectRatio = v })
	case "align_left", "align_right", "align_center", "align_start", "align_end":
		h, _, _ := lcHAlign(name)
		x.set(3, "alignh", func(bx *layout.Box) { bx.AlignH = h })
	case "align_top", "align_middle", "align_bottom":
		v := map[string]layout.VAlign{"align_top": layout.VTop, "align_middle": layout.VMiddle, "align_bottom": layout.VBottom}[name]
		x.set(3, "alignv", func(bx *layout.Box) { bx.AlignV = v })
	case "name":
		n := lcStr(a[0])
		x.set(1, "name", func(bx *layout.Box) { bx.Name = n })
	case "expand_height":
		x.set(3, "expand", func(bx *layout.Box) { bx.ExpandHeight = true })
	case "aside", "footnote", "title":
		t := map[string]tag.Role{"aside": tag.Aside, "footnote": tag.FENote, "title": tag.Title}[name]
		x.wrap(func(c layout.Element) layout.Element { return layout.Group{Role: t, Child: c} })
	case "heading":
		lvl := lcInt(a[0])
		out := len(a) > 1 && !lcBool(a[1])
		listed := ""
		if len(a) > 2 && a[2] != nil {
			listed = lcStr(a[2])
		}
		x.wrap(func(c layout.Element) layout.Element {
			return layout.Heading{Level: lvl, NoContents: out, ListedAs: listed, Child: c}
		})
	case "accumulate":
		acct := lcStr(a[0])
		amt, err := layout.AmountFromFloat(lcNum(a[1]))
		if err != nil {
			panic(lcError{err})
		}
		x.wrap(func(c layout.Element) layout.Element { return layout.Accumulate{Account: acct, Amount: amt, Child: c} })
	case "marker":
		key, text := lcStr(a[0]), lcStr(a[1])
		x.wrap(func(c layout.Element) layout.Element { return layout.Marker{Key: key, Text: text, Child: c} })
	case "toc_entry":
		title, lv := lcStr(a[0]), 1
		if len(a) > 1 {
			lv = lcInt(a[1])
		}
		x.wrap(func(c layout.Element) layout.Element { return &layout.TocEntry{Title: title, Level: lv, Child: c} })
	case "keep_together":
		x.wrap(func(c layout.Element) layout.Element { return layout.KeepTogether{Child: c} })
	case "keep_with_next":
		x.wrap(func(c layout.Element) layout.Element { return layout.KeepWithNext{Child: c} })
	case "ensure_space":
		h := lcLen(a[0])
		x.wrap(func(c layout.Element) layout.Element { return layout.EnsureSpace{Height: h, Child: c} })
	case "show_once":
		x.wrap(func(c layout.Element) layout.Element { return layout.ShowOnce{Child: c} })
	case "skip_once":
		x.wrap(func(c layout.Element) layout.Element { return layout.SkipOnce{Child: c} })
	case "show_if":
		cond := lcPagePredicate(a[0])
		x.wrap(func(c layout.Element) layout.Element { return layout.ShowIf{Cond: cond, Child: c} })
	case "shrink":
		x.wrap(func(c layout.Element) layout.Element { return layout.Shrink{Child: c} })
	case "unconstrained":
		sp := layout.ReserveNothing
		if len(a) > 0 && lcStr(a[0]) == "offered" {
			sp = layout.ReserveOffered
		}
		x.wrap(func(c layout.Element) layout.Element { return layout.Unconstrained{Child: c, Space: sp} })
	case "scale_to_fit":
		m := 0.0
		if len(a) > 0 {
			m = lcNum(a[0])
		}
		x.wrap(func(c layout.Element) layout.Element { return layout.ScaleToFit{Child: c, MinScale: m} })
	case "rotate":
		d := lcNum(a[0])
		x.wrap(func(c layout.Element) layout.Element { return layout.Rotate{Degrees: d, Child: c} })
	case "scale":
		sx := lcNum(a[0])
		sy := sx
		if len(a) > 1 {
			sy = lcNum(a[1])
		}
		x.wrap(func(c layout.Element) layout.Element { return layout.Scale{SX: sx, SY: sy, Child: c} })
	case "translate":
		dx, dy := lcNum(a[0]), lcNum(a[1])
		x.wrap(func(c layout.Element) layout.Element { return layout.Translate{DX: dx, DY: dy, Child: c} })
	case "left_to_right", "right_to_left", "direction":
		d := layout.LTR
		if name == "right_to_left" || name == "direction" && lcStr(a[0]) == "right_to_left" {
			d = layout.RTL
		}
		x.wrap(func(c layout.Element) layout.Element { return layout.WithDirection{Dir: d, Child: c} })
	case "anchor":
		n := lcStr(a[0])
		x.wrap(func(c layout.Element) layout.Element { return layout.Anchor{Name: n, Child: c} })
	case "bookmark":
		t := lcStr(a[0])
		lvl := 1
		if len(a) > 1 {
			lvl = lcInt(a[1]) + 1
		}
		x.wrap(func(c layout.Element) layout.Element { return &layout.Bookmark{Title: t, Level: lvl, Child: c} })
	case "hyperlink":
		u := lcStr(a[0])
		x.wrap(func(c layout.Element) layout.Element { return layout.Linked{Link: layout.Link{URI: u}, Child: c} })
	case "link_to_anchor":
		n := lcStr(a[0])
		x.wrap(func(c layout.Element) layout.Element { return layout.Linked{Link: layout.Link{Anchor: n}, Child: c} })
	case "artifact":
		x.wrap(func(c layout.Element) layout.Element { return layout.Artifact{Child: c} })
	case "alt_text":
		t := lcStr(a[0])
		x.wrap(func(c layout.Element) layout.Element {
			if im, ok := c.(*layout.Image); ok && im.Alt == "" {
				cp := *im
				cp.Alt = t
				return &cp
			}
			return layout.Tagged{Role: tag.Figure, Alt: t, Child: c}
		})
	case "group":
		r, _ := tag.ParseRole(lcStr(a[0])) // an unknown name is the zero role, which Group refuses
		x.wrap(func(c layout.Element) layout.Element { return layout.Group{Role: r, Child: c} })
	case "language":
		l := lcStr(a[0])
		x.wrap(func(c layout.Element) layout.Element { return layout.Language{Tag: l, Child: c} })
	default:
		lcFail("decorator %s", name)
	}
}

func lcPagePredicate(v any) func(layout.PageInfo) bool {
	switch p := v.(type) {
	case bool:
		return func(layout.PageInfo) bool { return p }
	case map[string]any:
		if lcHas(p, "page") {
			switch lcStr(p["page"]) {
			case "first":
				return func(i layout.PageInfo) bool { return i.Index == 0 }
			case "not_first":
				return func(i layout.PageInfo) bool { return i.Index != 0 }
			case "even":
				return func(i layout.PageInfo) bool { return i.Number%2 == 0 }
			case "odd":
				return func(i layout.PageInfo) bool { return i.Number%2 != 0 }
			}
		}
		if lcHas(p, "index_at_least") {
			n := lcInt(p["index_at_least"])
			return func(i layout.PageInfo) bool { return i.Index >= n }
		}
		if lcHas(p, "index_below") {
			n := lcInt(p["index_below"])
			return func(i layout.PageInfo) bool { return i.Index < n }
		}
	}
	lcFail("page predicate %v", v)
	return nil
}

// ---- nodes -----------------------------------------------------------------------------------------------

// node builds the element of a node: the one kind it holds, then its decorators.
func (b *lcBuilder) node(m map[string]any) layout.Element {
	decos := lcArr(m["decorate"])
	// The alignment decorators of the slot are also the alignment of a text placed in it.
	var al layout.Alignment
	hasAl := false
	for _, d := range decos {
		c := lcArr(d)
		if len(c) == 0 {
			continue
		}
		if h, _, ok := lcHAlign(lcStr(c[0])); ok {
			hasAl = true
			al = map[layout.HAlign]layout.Alignment{layout.HLeft: layout.AlignLeft, layout.HRight: layout.AlignRight,
				layout.HCenter: layout.AlignCenter, layout.HStart: layout.AlignStart, layout.HEnd: layout.AlignEnd}[h]
		}
	}
	b.slotAlign = append(b.slotAlign, al)
	b.hasAlign = append(b.hasAlign, hasAl)
	defer func() { b.slotAlign, b.hasAlign = b.slotAlign[:len(b.slotAlign)-1], b.hasAlign[:len(b.hasAlign)-1] }()
	var inner layout.Element
	found := false
	for _, k := range sortedKeys(m) {
		switch k {
		case "decorate", "width_item", "primary", "marker", "cell":
			continue
		}
		if found {
			lcFail("a node with two elements")
		}
		found = true
		inner = b.kind(k, m[k], m)
	}
	if !found {
		lcFail("a node with no element")
	}
	return b.decorate(inner, decos)
}

func (b *lcBuilder) items(v any) []layout.Element {
	var out []layout.Element
	for _, it := range lcArr(v) {
		out = append(out, b.node(lcObj(it)))
	}
	return out
}

func (b *lcBuilder) kind(k string, v any, node map[string]any) layout.Element {
	spec := lcObj(v)
	switch k {
	case "text":
		return b.text(spec)
	case "spacer":
		s := layout.Spacer{H: lcLen(spec["height"])}
		if lcHas(spec, "width") {
			s.W = lcLen(spec["width"])
		}
		return s
	case "page_break":
		return layout.PageBreak{}
	case "column":
		col := &layout.Column{}
		for _, key := range sortedKeys(spec) {
			switch key {
			case "items":
			case "spacing":
				col.Spacing = lcLen(spec[key])
			case "item_alignment":
				col.ItemAlign = lcItemAlign(lcStr(spec[key]))
			default:
				lcFail("column setting %s", key)
			}
		}
		col.Items = b.items(spec["items"])
		return col
	case "row":
		row := &layout.Row{}
		for _, key := range sortedKeys(spec) {
			switch key {
			case "items":
			case "spacing":
				row.Spacing = lcLen(spec[key])
			case "align":
				row.Align = map[string]layout.VAlign{"top": layout.VTop, "middle": layout.VMiddle, "bottom": layout.VBottom}[lcStr(spec[key])]
			default:
				lcFail("row setting %s", key)
			}
		}
		for _, it := range lcArr(spec["items"]) {
			im := lcObj(it)
			ri := layout.RowItem{Element: b.node(im), Kind: layout.WidthAuto}
			if wi := lcObj(im["width_item"]); wi != nil {
				if lcHas(wi, "constant") {
					ri.Kind, ri.Width = layout.WidthConstant, lcLen(wi["constant"])
				} else if lcHas(wi, "relative") {
					ri.Kind, ri.Width = layout.WidthRelative, lcNum(wi["relative"])
				}
			}
			row.Items = append(row.Items, ri)
		}
		return row
	case "layers":
		l := &layout.Layers{}
		for i, it := range lcArr(spec["items"]) {
			im := lcObj(it)
			l.Items = append(l.Items, b.node(im))
			if lcBool(im["primary"]) {
				l.Primary = i
			}
		}
		return l
	case "list":
		return b.list(spec)
	case "multi_column":
		return b.multiColumn(spec)
	case "table":
		return b.table(spec)
	case "row_object":
		return b.rowObject(spec)
	case "box":
		return layout.Spacer{}
	case "toc_doc":
		b.hasTOC = true
		if b.tocOff {
			return layout.Spacer{}
		}
		return &layout.TableOfContents{}
	case "probe":
		return lcProbeElem{h: lcLen(spec["height"]), p: lcCurrentProbe}
	case "canvas":
		return b.canvas(spec)
	}
	if e, ok := b.mediaKind(k, v); ok {
		return e
	}
	lcFail("element kind %s", k)
	return nil
}

func lcItemAlign(s string) layout.HAlign {
	switch s {
	case "left":
		return layout.HLeft
	case "right":
		return layout.HRight
	case "center":
		return layout.HCenter
	case "start":
		return layout.HStart
	case "end":
		return layout.HEnd
	}
	lcFail("item alignment %q", s)
	return 0
}

// rowObject is a lower-layer Row of texts: {"compact": true, "spacing": 4, "items": [{"text": "AB", "width": 30}]}.
func (b *lcBuilder) rowObject(spec map[string]any) layout.Element {
	row := &layout.Row{Compact: lcBool(spec["compact"])}
	if lcHas(spec, "spacing") {
		row.Spacing = lcLen(spec["spacing"])
	}
	for _, it := range lcArr(spec["items"]) {
		im := lcObj(it)
		tb := layout.Text(lcStr(im["text"]))
		tb.Paragraph.Style = layout.TextStyle{Size: 10, LineHeight: 1}
		ri := layout.RowItem{Element: tb, Kind: layout.WidthAuto}
		switch w := im["width"].(type) {
		case float64:
			ri.Kind, ri.Width = layout.WidthConstant, w
		case map[string]any:
			ri.Kind, ri.Width = layout.WidthRelative, lcNum(w["relative"])
		}
		row.Items = append(row.Items, ri)
	}
	return row
}

func (b *lcBuilder) list(spec map[string]any) layout.Element {
	l := &layout.List{}
	for _, key := range sortedKeys(spec) {
		v := spec[key]
		switch key {
		case "items":
		case "bulleted":
			if s, ok := v.(string); ok {
				l.Bullet = s
			}
		case "numbered":
			l.Numbered = true
			if s, ok := v.(string); ok {
				l.Style = lcNumberStyle(s)
			}
		case "bullet":
			l.Bullet = lcStr(v)
		case "start":
			l.Start = lcInt(v)
		case "suffix":
			l.Suffix = lcStr(v)
			l.NoSuffix = l.Suffix == ""
		case "spacing":
			l.Spacing = lcLen(v)
		case "marker_gap":
			l.MarkerGap = lcLen(v)
			if l.MarkerGap == 0 {
				l.MarkerGap = 1e-9 // zero means 6 pt in the library; a tiny gap is none
			}
		case "marker_width":
			l.MarkerWidth = lcLen(v)
		case "marker_size":
			l.MarkerStyle.Size = lcNum(v)
		case "marker_color":
			l.MarkerStyle.Color = lcColorPtr(v)
		case "marker_font":
			l.MarkerStyle.Families = []string{lcStr(v)}
		case "marker_format":
			tpl := lcStr(lcObj(v)["template"])
			l.MarkerFormat = func(n int) string { return strings.ReplaceAll(tpl, "{n}", fmt.Sprint(n)) }
		default:
			lcFail("list setting %s", key)
		}
	}
	for _, it := range lcArr(spec["items"]) {
		im := lcObj(it)
		li := layout.ListItem{Content: b.node(im)}
		if lcHas(im, "marker") {
			li.Marker = lcStr(im["marker"])
		}
		l.Items = append(l.Items, li)
	}
	return l
}

func lcNumberStyle(s string) layout.NumberStyle {
	switch strings.ReplaceAll(s, "_", "") {
	case "", "decimal", "arabic":
		return layout.Decimal
	case "loweralpha", "lowerletters":
		return layout.LowerAlpha
	case "upperalpha", "upperletters":
		return layout.UpperAlpha
	case "lowerroman":
		return layout.LowerRoman
	case "upperroman":
		return layout.UpperRoman
	}
	lcFail("number style %q", s)
	return 0
}

func (b *lcBuilder) multiColumn(spec map[string]any) layout.Element {
	m := &layout.MultiColumn{}
	for _, key := range sortedKeys(spec) {
		v := spec[key]
		switch key {
		case "items":
		case "count":
			m.Count = lcInt(v)
			if m.Count == 0 {
				// The library's zero value means "the default"; a requested zero is refused as invalid.
				m.Count = -1
			}
		case "gap":
			m.Gap = lcLen(v)
			if m.Gap == 0 {
				m.Gap = 1e-9 // the library's zero means 12 pt; a tiny gap is none
			}
		case "spacing":
			m.Spacing = lcLen(v)
		case "sequential":
			m.Sequential = lcBool(v)
		case "balanced":
			m.Sequential = !lcBool(v)
		case "rule":
			a := lcArr(v)
			m.RuleWidth, m.RuleColor = lcLen(a[0]), lcColor(a[1])
		default:
			lcFail("multi-column setting %s", key)
		}
	}
	for _, it := range lcArr(spec["items"]) {
		im := lcObj(it)
		if lcHas(im, "column_break") {
			m.Items = append(m.Items, layout.ColumnBreak{})
		} else {
			m.Items = append(m.Items, b.node(im))
		}
	}
	return m
}

func (b *lcBuilder) table(spec map[string]any) layout.Element {
	t := &layout.Table{}
	for _, key := range sortedKeys(spec) {
		v := spec[key]
		switch key {
		case "columns":
			for _, c := range lcArr(v) {
				col := layout.TableColumn{Kind: layout.WidthAuto}
				if m := lcObj(c); m != nil {
					if lcHas(m, "constant") {
						col.Kind, col.Width = layout.WidthConstant, lcLen(m["constant"])
					} else if lcHas(m, "relative") {
						col.Kind, col.Width = layout.WidthRelative, lcNum(m["relative"])
					}
				}
				t.Columns = append(t.Columns, col)
			}
		case "header":
			t.Header = b.rows(v)
		case "rows":
			t.Rows = b.rows(v)
		case "footer":
			t.Footer = b.rows(v)
		case "cell_padding":
			a, ok := v.([]any)
			if !ok {
				a = []any{v}
			}
			t.CellPadding = lcInsets(a)
		case "cell_border":
			s := lcSide(lcArr(v))
			t.CellBorder = layout.Borders{Top: s, Bottom: s, Left: s, Right: s}
		case "measured_rows":
			t.MeasuredRows = lcInt(v)
		case "row_background":
			m := lcObj(v)
			var even, odd *layout.Color
			if lcHas(m, "even") {
				even = lcColorPtr(m["even"])
			}
			if lcHas(m, "odd") {
				odd = lcColorPtr(m["odd"])
			}
			t.RowBackground = func(i int) *layout.Color {
				if i%2 == 0 {
					return even
				}
				return odd
			}
		default:
			lcFail("table setting %s", key)
		}
	}
	return t
}

func (b *lcBuilder) rows(v any) []*layout.TableRow {
	var out []*layout.TableRow
	for _, r := range lcArr(v) {
		rm := lcObj(r)
		row := &layout.TableRow{}
		for _, key := range sortedKeys(rm) {
			switch key {
			case "cells":
			case "keep_together":
				row.KeepTogether = lcBool(rm[key])
			case "background":
				if m := lcObj(rm[key]); m != nil && lcHas(m, "gradient") {
					row.Gradient = lcGradient(m)
				} else {
					row.Background = lcColorPtr(rm[key])
				}
			default:
				lcFail("row setting %s", key)
			}
		}
		for _, c := range lcArr(rm["cells"]) {
			cm := lcObj(c)
			cell := &layout.TableCell{Content: b.node(cm), ColSpan: 1, RowSpan: 1}
			for _, call := range lcArr(cm["cell"]) {
				ca := lcArr(call)
				if len(ca) == 0 {
					ca = []any{call}
				}
				b.cellCall(cell, lcStr(ca[0]), ca[1:])
			}
			row.Cells = append(row.Cells, cell)
		}
		out = append(out, row)
	}
	return out
}

func (b *lcBuilder) cellCall(c *layout.TableCell, name string, a []any) {
	borders := func() *layout.Borders {
		if c.Border == nil {
			c.Border = &layout.Borders{}
		}
		return c.Border
	}
	switch name {
	case "span":
		c.ColSpan, c.RowSpan = lcInt(a[0]), lcInt(a[1])
	case "row_header":
		c.Header = true
	case "cell_padding":
		in := lcInsets(a)
		c.Padding = &in
	case "cell_background":
		if m := lcObj(a[0]); m != nil && lcHas(m, "gradient") {
			c.Gradient = lcGradient(m)
		} else {
			c.Background = lcColorPtr(a[0])
		}
	case "cell_align":
		c.VAlign = map[string]layout.VAlign{"top": layout.VTop, "middle": layout.VMiddle, "bottom": layout.VBottom}[lcStr(a[0])]
	case "cell_border":
		s := lcSide(a)
		*borders() = layout.Borders{Top: s, Bottom: s, Left: s, Right: s}
	case "cell_border_top":
		borders().Top = lcSide(a)
	case "cell_border_bottom":
		borders().Bottom = lcSide(a)
	case "cell_border_start":
		borders().Start = lcSide(a)
	case "cell_border_end":
		borders().End = lcSide(a)
	case "cell_border_left":
		borders().Left = lcSide(a)
	case "cell_border_right":
		borders().Right = lcSide(a)
	default:
		lcFail("cell setting %s", name)
	}
}

// ---- text ------------------------------------------------------------------------------------------------

func (b *lcBuilder) text(spec map[string]any) layout.Element {
	tb := &layout.TextBlock{}
	var inl []*lcInlineElem
	tb.Paragraph.Breaking = b.breaking
	tb.Paragraph.KnuthPlass = b.kp
	if n := len(b.hasAlign); n > 0 && b.hasAlign[n-1] {
		tb.Paragraph.Align = b.slotAlign[n-1]
	}
	if lcHas(spec, "spans") {
		for _, s := range lcArr(spec["spans"]) {
			sm := lcObj(s)
			if sp, el, ok := b.inlineSpan(sm); ok {
				if el != nil {
					el.index = len(tb.Paragraph.Spans)
					inl = append(inl, el)
				}
				tb.Paragraph.Spans = append(tb.Paragraph.Spans, sp)
				continue
			}
			var sp layout.Span
			if lcHas(sm, "line") {
				sp.Text = lcStr(sm["line"]) + "\n"
			} else {
				sp.Text = lcStr(sm["span"])
			}
			b.formatSpan(&sp.Style, sm["format"])
			tb.Paragraph.Spans = append(tb.Paragraph.Spans, sp)
		}
	} else {
		tb.Paragraph.Spans = []layout.Span{{Text: lcStr(spec["content"])}}
	}
	// The text's own format calls style the paragraph and its alignment.
	var link *layout.Link
	var alt string
	artifact := false
	for _, call := range lcArr(spec["format"]) {
		ca := lcArr(call)
		if len(ca) == 0 {
			ca = []any{call}
		}
		name, a := lcStr(ca[0]), ca[1:]
		switch name {
		case "align_left", "align_right", "align_center", "align_start", "align_end":
			h, _, _ := lcHAlign(name)
			tb.Paragraph.Align = map[layout.HAlign]layout.Alignment{layout.HLeft: layout.AlignLeft, layout.HRight: layout.AlignRight,
				layout.HCenter: layout.AlignCenter, layout.HStart: layout.AlignStart, layout.HEnd: layout.AlignEnd}[h]
		case "justify":
			tb.Paragraph.Align = layout.AlignJustify
		case "first_line_indent":
			tb.Paragraph.FirstLineIndent = lcLen(a[0])
		case "hyphenator":
			tb.Paragraph.Hyphenator = lcHyphenator(a[0])
		case "greedy_line_breaks":
			tb.Paragraph.Breaking = layout.BreakGreedy
		case "optimal_line_breaks":
			tb.Paragraph.Breaking = layout.BreakKnuthPlass
			if len(a) > 0 {
				o := lcKnuthPlass(lcObj(a[0]))
				tb.Paragraph.KnuthPlass = &o
			}
		case "hyperlink":
			link = &layout.Link{URI: lcStr(a[0])}
		case "link_to_anchor":
			link = &layout.Link{Anchor: lcStr(a[0])}
		case "alt_text":
			alt = lcStr(a[0])
		case "artifact":
			artifact = true
		default:
			b.styleCall(&tb.Paragraph.Style, name, a)
		}
	}
	_ = alt
	if link != nil {
		tb.Paragraph.Style.Link = link
	}
	var res layout.Element = tb
	if len(inl) > 0 {
		res = &lcInlineText{tb: tb, elems: inl}
	}
	if artifact {
		return layout.Artifact{Child: res}
	}
	return res
}

func (b *lcBuilder) formatSpan(st *layout.TextStyle, f any) {
	for _, call := range lcArr(f) {
		ca := lcArr(call)
		if len(ca) == 0 {
			ca = []any{call}
		}
		name, a := lcStr(ca[0]), ca[1:]
		switch name {
		case "hyperlink":
			st.Link = &layout.Link{URI: lcStr(a[0])}
		case "link_to_anchor":
			st.Link = &layout.Link{Anchor: lcStr(a[0])}
		default:
			b.styleCall(st, name, a)
		}
	}
}

// styleCall applies one text style call to a style.
func (b *lcBuilder) styleCall(st *layout.TextStyle, name string, a []any) {
	switch name {
	case "font_size":
		st.Size = lcNum(a[0])
	case "font_color":
		st.Color = lcColorPtr(a[0])
	case "font_family":
		st.Families = nil
		for _, f := range a {
			st.Families = append(st.Families, lcStr(f))
		}
	case "bold":
		st.Weight = 700
	case "weight":
		st.Weight = lcInt(a[0])
	case "italic":
		st.Italic = true
	case "underline":
		st.Underline = true
	case "strike":
		st.Strike = true
	case "letter_spacing":
		st.LetterSpacing = lcNum(a[0])
	case "line_height":
		st.LineHeight = lcNum(a[0])
	case "superscript":
		st.Script = layout.Superscript
	case "subscript":
		st.Script = layout.Subscript
	case "language":
		st.Language = lcStr(a[0])
	case "palette":
		p := lcPalette(a[0])
		st.Palette = &p
	case "feature":
		st.Features = append(st.Features, lcFeature(a))
	case "kerning":
		v := uint32(1)
		if len(a) > 0 && !lcBool(a[0]) {
			v = 0
		}
		st.Features = append(st.Features, layout.Feature{Tag: "kern", Value: v})
	case "ligatures":
		v := uint32(1)
		if len(a) > 0 && !lcBool(a[0]) {
			v = 0
		}
		st.Features = append(st.Features, layout.Feature{Tag: "liga", Value: v}, layout.Feature{Tag: "clig", Value: v})
	default:
		lcFail("text format %s", name)
	}
}

// lcProbe records how many bytes the output had received when each page was drawn.
type lcProbe struct {
	n   int64
	rec []int64
}

// lcCurrentProbe is the probe the document being composed reports to.
var lcCurrentProbe *lcProbe

// lcCount counts what passes through to the output.
type lcCount struct {
	w io.Writer
	p *lcProbe
}

func (c *lcCount) Write(b []byte) (int, error) {
	n, err := c.w.Write(b)
	c.p.n += int64(n)
	return n, err
}

// lcProbeElem is an element of a given height that notes the output's size when its page is drawn.
type lcProbeElem struct {
	h float64
	p *lcProbe
}

func (e lcProbeElem) Layout(ctx *layout.Context, c layout.Constraint) layout.Result {
	p := e.p
	return layout.Result{Status: layout.Complete, H: e.h, Node: &layout.Node{H: e.h, Name: "Probe",
		Paint: func(cv layout.Canvas, d *layout.DrawState, x, y float64) {
			if p != nil {
				p.rec = append(p.rec, p.n)
			}
		}}}
}
