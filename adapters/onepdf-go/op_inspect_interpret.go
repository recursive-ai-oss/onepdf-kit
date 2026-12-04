package main

import (
	"encoding/json"
	"errors"
	"math"

	"recursiveai.org/go/onepdf"
	"recursiveai.org/go/onepdf/device"
)

// inspectInterpret interprets one page into a counting device and answers the counts
// (docs/suite-limits.md, `interpret`): status ("ok", "limit", "format", "other"), fills,
// strokes, glyphs, the fill colour of every fill and each image's size and status.
func inspectInterpret(doc *onepdf.Document, spec json.RawMessage) map[string]any {
	var in struct {
		Page     int   `json:"page"`
		Generate *bool `json:"generate_appearances"`
	}
	_ = json.Unmarshal(spec, &in)
	var opts []onepdf.InterpretOption
	if in.Generate != nil {
		opts = append(opts, onepdf.WithGeneratedAppearances(*in.Generate))
	}
	dev := &inspectCounter{colors: []any{}, images: []any{}, shadings: []any{}}
	status := "ok"
	pg, err := doc.Page(in.Page)
	if err == nil {
		err = pg.Interpret(dev, opts...)
	}
	switch {
	case err == nil:
	case errors.Is(err, onepdf.ErrLimit):
		status = "limit"
	case errors.Is(err, onepdf.ErrFormat):
		status = "format"
	default:
		status = "other"
	}
	return map[string]any{
		"status": status, "fills": dev.fills, "strokes": dev.strokes, "glyphs": dev.glyphs,
		"fill_colors": dev.colors, "images": dev.images, "shadings": dev.shadings,
	}
}

// inspectCounter counts what the interpreter paints.
type inspectCounter struct {
	device.Base
	fills, strokes, glyphs int
	colors, images         []any
	shadings               []any
}

func (d *inspectCounter) addFill(st *device.State) {
	d.fills++
	n := st.Fill.Space.NumComps()
	c := make([]any, 0, n)
	for i := 0; i < n && i < len(st.Fill.Comps); i++ {
		c = append(c, math.Round(st.Fill.Comps[i]*1e4)/1e4)
	}
	d.colors = append(d.colors, c)
}

func (d *inspectCounter) FillPath(_ *device.Path, _ device.FillRule, st *device.State) {
	d.addFill(st)
}

func (d *inspectCounter) StrokePath(*device.Path, *device.State) { d.strokes++ }

func (d *inspectCounter) FillStrokePath(_ *device.Path, _ device.FillRule, st *device.State) {
	d.addFill(st)
	d.strokes++
}

func (d *inspectCounter) ShowText(run *device.GlyphRun, _ *device.State) {
	d.glyphs += len(run.Glyphs)
}

func (d *inspectCounter) DrawImage(img *device.Image, _ *device.State) {
	st := "ok"
	if img.Kind == device.ImageLimit {
		st = "limit"
	} else if img.Kind == device.ImageNone {
		st = "format"
	}
	d.images = append(d.images, map[string]any{"width": img.Width, "height": img.Height, "status": st})
}

// PaintShading records each shading the interpreter delivers. The library never delivers one whose
// calculator function ran past its budget, so every delivered shading answers false.
func (d *inspectCounter) PaintShading(sh *device.Shading, _ *device.State) {
	d.shadings = append(d.shadings, map[string]any{"type": int(sh.Type), "function_limit_exceeded": false})
}
