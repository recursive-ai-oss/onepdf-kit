package main

import (
	"encoding/json"
	"math"

	"recursiveai.org/go/onepdf"
	"recursiveai.org/go/onepdf/device"
	"recursiveai.org/go/onepdf/device/displaylist"
)

func init() {
	register(&operation{name: "interpret", caps: []string{"interpret:ocoverride", "interpret:meshes", "interpret:decoders", "interpret:registry", "interpret:fontprovider"}, run: opInterpret})
}

func opInterpret(c *call) result {
	args := c.req.Args
	if raw, ok := args["bounds_ops"]; ok {
		return boundsOps(raw)
	}
	page := int(argInt(args, "page", 0))
	opts := interpretOptions(args)
	if raw, ok := args["decoders"]; ok {
		if err := registerDecoders(raw); err != nil {
			return errorResult("other", "bad decoders: "+err.Error())
		}
	}
	doc, closeFn, err := openFrom(c.input, args)
	if err != nil {
		return fromError(err)
	}
	defer closeFn()
	pg, err := doc.Page(page)
	if err != nil {
		return fromError(err)
	}
	rec := &imageTee{Recorder: displaylist.NewRecorder()}
	if err := pg.Interpret(rec, opts...); err != nil {
		return fromError(err)
	}
	list := rec.List()
	res := result{"text": list.Text(), "item_count": list.Len()}
	diags := []map[string]any{}
	for _, d := range doc.Diagnostics() {
		sev := "warning"
		if d.Severity == onepdf.DiagError {
			sev = "error"
		}
		diags = append(diags, map[string]any{"severity": sev, "message": d.Message})
	}
	res["diagnostics"] = diags
	if argBool(args, "items") {
		items := []map[string]any{}
		for it := range list.Items() {
			items = append(items, map[string]any{"kind": it.Kind.String(), "bounds": []any{num(it.Bounds.X0), num(it.Bounds.Y0), num(it.Bounds.X1), num(it.Bounds.Y1)}})
		}
		res["items"] = items
	}
	if raw, ok := args["replay"]; ok {
		var rp struct {
			Clip []float64 `json:"clip"`
		}
		_ = json.Unmarshal(raw, &rp)
		var clip *device.Rect
		if len(rp.Clip) == 4 {
			clip = &device.Rect{X0: rp.Clip[0], Y0: rp.Clip[1], X1: rp.Clip[2], Y1: rp.Clip[3]}
		}
		second := displaylist.NewRecorder()
		list.Replay(second, clip)
		res["replay_text"] = second.List().Text()
	}
	if raw, ok := args["registry_ops"]; ok {
		res["registry_results"] = registryOps(c.input, pg, rec.names, raw)
	}
	if argBool(args, "decoder_calls") {
		res["decoder_calls"] = decoderCalls()
	}
	if argBool(args, "meshes") {
		cd := &meshDevice{}
		if err := pg.Interpret(cd, opts...); err != nil {
			return fromError(err)
		}
		res["meshes"] = cd.meshes
	}
	if argBool(args, "outlines") {
		cap := &outlineDevice{}
		if err := pg.Interpret(cap, opts...); err != nil {
			return fromError(err)
		}
		res["glyphs"] = cap.glyphs
	}
	if argBool(args, "base_device") {
		cd := &countingDevice{}
		if err := pg.Interpret(cd, opts...); err != nil {
			return fromError(err)
		}
		res["base_device"] = map[string]any{"fills": cd.fills, "text_runs": cd.runs}
	}
	return res
}

func argBool(args map[string]json.RawMessage, key string) bool {
	var b bool
	if raw, ok := args[key]; ok {
		_ = json.Unmarshal(raw, &b)
	}
	return b
}

func num(v float64) any {
	if math.IsNaN(v) || math.IsInf(v, 0) {
		return nil
	}
	return v
}

func interpretOptions(args map[string]json.RawMessage) []onepdf.InterpretOption {
	var o struct {
		Box           *string  `json:"box"`
		ApplyRotation *bool    `json:"apply_rotation"`
		ApplyUserUnit *bool    `json:"apply_user_unit"`
		Scale         *float64 `json:"scale"`
		DPI           *float64 `json:"dpi"`
		Annotations   *string  `json:"annotations"`
		Generate      *bool    `json:"generate_appearances"`
		Outlines      *bool    `json:"glyph_outlines"`
		OC            *struct {
			Show []string `json:"show"`
			Hide []string `json:"hide"`
		} `json:"oc_override"`
	}
	raw, ok := args["options"]
	if !ok || json.Unmarshal(raw, &o) != nil {
		return nil
	}
	var opts []onepdf.InterpretOption
	if o.Box != nil {
		opts = append(opts, onepdf.WithBox(device.PageBox(*o.Box)))
	}
	if o.ApplyRotation != nil {
		opts = append(opts, onepdf.WithRotation(*o.ApplyRotation))
	}
	if o.ApplyUserUnit != nil {
		opts = append(opts, onepdf.WithUserUnit(*o.ApplyUserUnit))
	}
	if o.Scale != nil {
		opts = append(opts, onepdf.WithScale(*o.Scale))
	}
	if o.DPI != nil {
		opts = append(opts, onepdf.WithDPI(*o.DPI))
	}
	if o.Annotations != nil {
		switch *o.Annotations {
		case "none":
			opts = append(opts, onepdf.WithAnnotations(onepdf.AnnotationsNone))
		case "print":
			opts = append(opts, onepdf.WithAnnotations(onepdf.AnnotationsPrint))
		default:
			opts = append(opts, onepdf.WithAnnotations(onepdf.AnnotationsView))
		}
	}
	if o.Generate != nil {
		opts = append(opts, onepdf.WithGeneratedAppearances(*o.Generate))
	}
	if o.Outlines != nil {
		opts = append(opts, onepdf.WithGlyphOutlines(*o.Outlines))
	}
	if o.OC != nil {
		show, hide := map[string]bool{}, map[string]bool{}
		for _, n := range o.OC.Show {
			show[n] = true
		}
		for _, n := range o.OC.Hide {
			hide[n] = true
		}
		opts = append(opts, onepdf.WithOptionalContent(func(g *onepdf.Dict) (bool, bool) {
			name, _ := g.String("Name")
			switch {
			case hide[string(name)]:
				return false, true
			case show[string(name)]:
				return true, true
			}
			return false, false
		}))
	}
	return opts
}

type outlineDevice struct {
	device.Base
	glyphs []map[string]any
}

func (d *outlineDevice) ShowText(run *device.GlyphRun, _ *device.State) {
	for _, g := range run.Glyphs {
		path := []any{}
		if g.Outline != nil {
			i := 0
			for v, pts := range g.Outline.Segments() {
				name := [...]string{"M", "L", "C", "Z"}[v]
				seg := []any{name}
				for _, p := range pts {
					seg = append(seg, p.X, p.Y)
				}
				path = append(path, seg)
				i++
			}
		}
		gid := -1
		if g.HasGID {
			gid = int(g.GID)
		}
		d.glyphs = append(d.glyphs, map[string]any{"code": g.Code, "gid": gid, "path": path})
	}
}

type countingDevice struct {
	device.Base
	fills, runs int
}

func (d *countingDevice) FillPath(*device.Path, device.FillRule, *device.State) { d.fills++ }
func (d *countingDevice) ShowText(*device.GlyphRun, *device.State)              { d.runs++ }

func boundsOps(raw json.RawMessage) result {
	var ops []struct {
		Op     string            `json:"op"`
		A      []json.RawMessage `json:"a"`
		B      []json.RawMessage `json:"b"`
		Amount float64           `json:"amount"`
	}
	if json.Unmarshal(raw, &ops) != nil {
		return errorResult("other", "bad bounds_ops")
	}
	rect := func(a []json.RawMessage) device.Rect {
		var v [4]float64
		for i := 0; i < 4 && i < len(a); i++ {
			var f float64
			if json.Unmarshal(a[i], &f) == nil {
				v[i] = f
				continue
			}
			var s string
			_ = json.Unmarshal(a[i], &s)
			switch s {
			case "nan":
				v[i] = math.NaN()
			case "inf":
				v[i] = math.Inf(1)
			default:
				v[i] = math.Inf(-1)
			}
		}
		return device.Rect{X0: v[0], Y0: v[1], X1: v[2], Y1: v[3]}
	}
	out := []any{}
	for _, op := range ops {
		a := rect(op.A)
		switch op.Op {
		case "union":
			u := a.Union(rect(op.B))
			out = append(out, []any{u.X0, u.Y0, u.X1, u.Y1})
		case "intersects":
			out = append(out, a.Intersects(rect(op.B)))
		case "inflate":
			u := a.Inflate(op.Amount)
			out = append(out, []any{u.X0, u.Y0, u.X1, u.Y1})
		case "finite":
			out = append(out, a.IsFinite())
		case "size":
			out = append(out, []any{a.Width(), a.Height()})
		}
	}
	return result{"bounds_results": out}
}

// meshDevice collects the decoded mesh of every shading the page paints.
type meshDevice struct {
	device.Base
	meshes []map[string]any
}

func (d *meshDevice) PaintShading(sh *device.Shading, _ *device.State) {
	m := sh.Mesh
	if m == nil {
		return
	}
	nc := sh.Space.NumComps()
	if sh.Function != nil {
		nc = 1
	}
	verts := make([]any, 0, len(m.Vertices)*(2+nc))
	for _, v := range m.Vertices {
		verts = append(verts, v.X, v.Y)
		for i := 0; i < nc; i++ {
			verts = append(verts, v.V[i])
		}
	}
	tris := make([]any, len(m.Triangles))
	for i, t := range m.Triangles {
		tris[i] = t
	}
	pp := make([]any, len(m.PatchPoints))
	for i, v := range m.PatchPoints {
		pp[i] = v
	}
	pa := make([]any, len(m.PatchParameters))
	for i, v := range m.PatchParameters {
		pa[i] = v
	}
	d.meshes = append(d.meshes, map[string]any{
		"stride": 2 + nc, "vertex_count": m.NumVertices(), "triangle_count": m.NumTriangles(),
		"patch_count": m.Patches, "patch_divisions": m.Div, "truncated": m.Truncated,
		"vertices": verts, "triangles": tris, "patch_points": pp, "patch_parameters": pa,
	})
}
