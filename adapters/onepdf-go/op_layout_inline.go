package main

import (
	"math"
	"recursiveai.org/go/onepdf/device"

	"recursiveai.org/go/onepdf/layout"
)

// lcPaintOps draws the calls of a canvas on a box: the box's own coordinates start at its bottom-left corner and
// run up, as in a PDF content stream.
func lcPaintOps(ops []any) func(c layout.Canvas, r layout.Frame) {
	return func(c layout.Canvas, r layout.Frame) {
		fill, stroke := layout.Color{}, layout.Color{}
		lw := 1.0
		var p *device.Path
		pt := func(x, y float64) (float64, float64) { return r.X + x, r.Y + r.H - y }
		num := func(a []any, i int) float64 {
			if i < len(a) {
				return lcNum(a[i])
			}
			return 0
		}
		for _, op := range ops {
			a := lcArr(op)
			name, args := lcStr(a[0]), a[1:]
			switch name {
			case "set_fill_rgb":
				fill = layout.Color{R: lcUnit(num(args, 0)), G: lcUnit(num(args, 1)), B: lcUnit(num(args, 2))}
			case "set_stroke_rgb":
				stroke = layout.Color{R: lcUnit(num(args, 0)), G: lcUnit(num(args, 1)), B: lcUnit(num(args, 2))}
			case "set_line_width":
				lw = num(args, 0)
			case "move_to", "line_to":
				if p == nil {
					p = &device.Path{}
				}
				x, y := pt(num(args, 0), num(args, 1))
				if name == "move_to" {
					p.Move(x, y)
				} else {
					p.Line(x, y)
				}
			case "rectangle":
				if p == nil {
					p = &device.Path{}
				}
				x, y, w, h := num(args, 0), num(args, 1), num(args, 2), num(args, 3)
				for i, q := range [][2]float64{{x, y}, {x + w, y}, {x + w, y + h}, {x, y + h}} {
					px, py := pt(q[0], q[1])
					if i == 0 {
						p.Move(px, py)
					} else {
						p.Line(px, py)
					}
				}
				p.Close()
			case "ellipse":
				if p == nil {
					p = &device.Path{}
				}
				x, y, w, h := num(args, 0), num(args, 1), num(args, 2), num(args, 3)
				k := 0.5522847498307936
				cx, cy, rx, ry := x+w/2, y+h/2, w/2, h/2
				q := func(ux, uy float64) (float64, float64) { return pt(cx+ux*rx, cy+uy*ry) }
				x0, y0 := q(1, 0)
				p.Move(x0, y0)
				for _, seg := range [][6]float64{{1, k, k, 1, 0, 1}, {-k, 1, -1, k, -1, 0}, {-1, -k, -k, -1, 0, -1}, {k, -1, 1, -k, 1, 0}} {
					ax, ay := q(seg[0], seg[1])
					bx, by := q(seg[2], seg[3])
					ex, ey := q(seg[4], seg[5])
					p.Cubic(ax, ay, bx, by, ex, ey)
				}
				p.Close()
			case "fill":
				if p != nil {
					col := fill
					c.DrawPath(p, &layout.PathStyle{Fill: &col})
					p = nil
				}
			case "stroke":
				if p != nil {
					col := stroke
					c.DrawPath(p, &layout.PathStyle{Stroke: &col, Width: lw})
					p = nil
				}
			default:
				lcFail("canvas call %s", name)
			}
		}
	}
}

// canvas builds {"canvas": {"height", "width", "ops"}}.
func (b *lcBuilder) canvas(spec map[string]any) layout.Element {
	d := &layout.Drawing{Height: lcLen(spec["height"])}
	if lcHas(spec, "width") {
		d.Width = lcLen(spec["width"])
	}
	ops := lcArr(spec["ops"])
	lcPaintOps(ops) // fail early on an unknown call
	d.Paint = lcPaintOps(ops)
	return d
}

// lcInlineElem is an inline element that is laid out when the text is.
type lcInlineElem struct {
	index int
	elem  layout.Element
	maxW  float64
	obj   layout.InlineObject // the settings; size and paint come from the layout
	link  *layout.Link
	style layout.TextStyle
}

// lcInlineText is a text block with inline elements: they are laid out against the context before the paragraph
// is shaped, through layout.InlineElement.
type lcInlineText struct {
	tb    *layout.TextBlock
	elems []*lcInlineElem
	done  map[*layout.Context]*layout.TextBlock
}

func (t *lcInlineText) block(ctx *layout.Context) *layout.TextBlock {
	if b, ok := t.done[ctx]; ok {
		return b
	}
	if t.done == nil {
		t.done = map[*layout.Context]*layout.TextBlock{}
	}
	cp := *t.tb
	cp.Paragraph.Spans = append([]layout.Span(nil), t.tb.Paragraph.Spans...)
	for _, e := range t.elems {
		obj, err := layout.InlineElement(ctx, e.elem, e.maxW, e.obj.Align, e.obj.Alt)
		if err != nil {
			ctx.Fail(err)
			continue
		}
		obj.Artifact, obj.BaselineOffset = e.obj.Artifact, e.obj.BaselineOffset
		if e.obj.InnerBaseline != 0 {
			obj.InnerBaseline = e.obj.InnerBaseline
		}
		obj.FixedLine, obj.KeepWithNeighbours = e.obj.FixedLine, e.obj.KeepWithNeighbours
		cp.Paragraph.Spans[e.index].Inline = obj
	}
	t.done[ctx] = &cp
	return &cp
}

func (t *lcInlineText) Layout(ctx *layout.Context, c layout.Constraint) layout.Result {
	return t.block(ctx).Layout(ctx, c)
}

func (t *lcInlineText) MinMax(ctx *layout.Context) (float64, float64) {
	return t.block(ctx).MinMax(ctx)
}

// inlineSpan reads a span holding an inline object: {"inline_canvas": {...}}, {"inline_image": {...}} or
// {"inline": node}, with the object's settings in "format".
func (b *lcBuilder) inlineSpan(sm map[string]any) (layout.Span, *lcInlineElem, bool) {
	var sp layout.Span
	obj := &layout.InlineObject{}
	var el *lcInlineElem
	var fixedW float64
	switch {
	case lcHas(sm, "inline_canvas"):
		m := lcObj(sm["inline_canvas"])
		obj.Width, obj.Height = lcLen(m["width"]), lcLen(m["height"])
		obj.Paint = lcPaintOps(lcArr(m["ops"]))
	case lcHas(sm, "inline_image"):
		m := lcObj(sm["inline_image"])
		obj.Width, obj.Height = lcLen(m["width"]), lcLen(m["height"])
		data := b.pictureBytes(m)
		if _, _, err := layout.ImageSize(data); err != nil {
			panic(lcError{err})
		}
		obj.Paint = func(c layout.Canvas, r layout.Frame) { c.Image(data, r) }
		obj.AltAsText = true
	case lcHas(sm, "page_number"):
		slot := &layout.PageNumberSlot{}
		switch lcStr(sm["page_number"]) {
		case "current":
		case "total":
			slot.Kind = layout.DocumentPages
		case "section":
			slot.Kind = layout.SectionPages
		default:
			lcFail("page number kind %v", sm["page_number"])
		}
		var rest []any
		for _, call := range lcArr(sm["calls"]) {
			if ca := lcArr(call); len(ca) > 1 && lcStr(ca[0]) == "reserved_digits" {
				slot.ReservedDigits = lcInt(ca[1])
			} else {
				rest = append(rest, call)
			}
		}
		sp.Inline = &layout.InlineObject{Number: slot}
		b.formatSpan(&sp.Style, rest)
		return sp, nil, true
	case lcHas(sm, "inline"):
		el = &lcInlineElem{elem: b.node(lcObj(sm["inline"])), obj: layout.InlineObject{}}
	default:
		return sp, nil, false
	}
	var rest []any
	for _, call := range lcArr(sm["format"]) {
		ca := lcArr(call)
		if len(ca) == 0 {
			ca = []any{call}
		}
		name, a := lcStr(ca[0]), ca[1:]
		target := obj
		if el != nil {
			target = &el.obj
		}
		switch name {
		case "alt_text":
			target.Alt = lcStr(a[0])
		case "artifact":
			target.Artifact = true
		case "align_top":
			target.Align = layout.InlineTop
		case "align_bottom":
			target.Align = layout.InlineBottom
		case "align_middle":
			target.Align = layout.InlineMiddle
		case "align_text_top":
			target.Align = layout.InlineTextTop
		case "align_text_bottom":
			target.Align = layout.InlineTextBottom
		case "baseline":
			target.Align = layout.InlineBaseline
			if len(a) > 0 {
				target.BaselineOffset = lcNum(a[0])
			}
		case "inner_baseline":
			target.InnerBaseline = lcNum(a[0])
		case "fixed_line_height":
			target.FixedLine = true
		case "keep_with_neighbours":
			target.KeepWithNeighbours = true
		case "max_width":
			if el == nil {
				lcFail("max_width on an inline picture")
			}
			el.maxW = lcLen(a[0])
		case "width":
			if el == nil {
				lcFail("width on an inline picture")
			}
			fixedW = lcLen(a[0])
		default:
			rest = append(rest, call)
		}
	}
	b.formatSpan(&sp.Style, rest)
	if el != nil {
		if fixedW > 0 {
			el.elem = &layout.Box{Width: fixedW, Child: el.elem}
		}
		sp.Inline = &layout.InlineObject{Width: 0, Height: 0}
		return sp, el, true
	}
	if obj.Alt == "" && !obj.Artifact && lcHas(sm, "inline_image") {
		obj.Note = "inline image has no alternate text"
	}
	sp.Inline = obj
	return sp, nil, true
}

var _ = math.Pi
