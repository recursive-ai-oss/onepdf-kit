package main

import (
	"encoding/hex"
	"encoding/json"
	"sort"
	"time"

	"recursiveai.org/go/onepdf"
	"recursiveai.org/go/onepdf/device"
)

func init() {
	register(&operation{name: "model", run: opModel})
}

// m is a JSON object under construction.
type m = map[string]any

const dateLayout = "2006-01-02T15:04:05Z"

func utc(t time.Time) string { return t.UTC().Format(dateLayout) }

func rectJSON(r onepdf.Rect) []float64 { return []float64{r.X0, r.Y0, r.X1, r.Y1} }

func digest(b []byte) m { return m{"length": len(b), "sha256": sha(b)} }

// streamDigest is the length and hash of a stream's decoded bytes.
func streamDigest(s *onepdf.Stream) any {
	if s == nil {
		return nil
	}
	b, _ := s.Decode()
	return digest(b)
}

func opModel(c *call) result {
	view := argString(c.req.Args, "view")
	switch view {
	case "rect":
		return modelRect(c.req.Args)
	case "library":
		return result{"name": "OnePDF"}
	case "date":
		var vals []string
		json.Unmarshal(c.req.Args["values"], &vals)
		out := []any{}
		for _, v := range vals {
			if t, err := onepdf.ParseDate(v); err == nil {
				out = append(out, utc(t))
			} else {
				out = append(out, nil)
			}
		}
		return result{"results": out}
	}
	var open map[string]json.RawMessage
	json.Unmarshal(c.req.Args["open"], &open)
	if open == nil {
		open = map[string]json.RawMessage{}
	}
	doc, closeFn, err := openFrom(c.input, open)
	if err != nil {
		return fromError(err)
	}
	defer closeFn()
	switch view {
	case "pages":
		return modelPages(doc, c.req.Args)
	case "catalog":
		return modelCatalog(doc)
	case "info":
		return modelInfo(doc)
	case "xmp":
		return modelXMP(doc)
	case "labels":
		return modelLabels(doc)
	case "outline":
		items := []any{}
		for _, it := range doc.Outline() {
			items = append(items, outlineJSON(it))
		}
		return result{"items": items}
	case "named":
		return modelNamed(doc, c.req.Args)
	case "annotations":
		return modelAnnotations(doc)
	case "embedded":
		files, all := []any{}, []any{}
		for f := range doc.EmbeddedFiles() {
			files = append(files, embeddedJSON(f))
		}
		for f := range doc.Attachments() {
			all = append(all, embeddedJSON(f))
		}
		return result{"files": files, "all": all}
	case "javascript":
		scripts := []any{}
		for _, s := range doc.Scripts() {
			e := m{"script": s.Script}
			if s.Name != "" {
				e["name"] = s.Name
			}
			scripts = append(scripts, e)
		}
		return result{"scripts": scripts}
	case "ocg":
		groups := []any{}
		for _, g := range doc.OptionalContentGroups() {
			groups = append(groups, m{"object": g.Dict.Ref().Number, "name": g.Name, "visible": g.VisibleByDefault})
		}
		return result{"groups": groups}
	case "viewerprefs":
		return modelViewerPrefs(doc)
	case "form":
		return modelForm(doc, c.req.Args)
	}
	return unsupported("view " + view)
}

func modelRect(args map[string]json.RawMessage) result {
	var raw [][4]float64
	json.Unmarshal(args["rects"], &raw)
	var rects []onepdf.Rect
	for _, r := range raw {
		rects = append(rects, onepdf.NewRect(r[0], r[1], r[2], r[3]))
	}
	var inflate *float64
	if _, ok := args["inflate"]; ok {
		var f float64
		json.Unmarshal(args["inflate"], &f)
		inflate = &f
	}
	out := []any{}
	for _, r := range rects {
		e := m{"rect": rectJSON(r), "width": r.Width(), "height": r.Height(), "empty": !(r.X1 > r.X0) || !(r.Y1 > r.Y0),
			"bounds": rectJSON(r), "finite": r.IsFinite()}
		if inflate != nil {
			e["inflated"] = rectJSON(r.Inflate(*inflate))
		}
		out = append(out, e)
	}
	var pairs [][2]int
	json.Unmarshal(args["pairs"], &pairs)
	ps := []any{}
	for _, p := range pairs {
		a, b := rects[p[0]], rects[p[1]]
		e := m{"intersects": a.Intersects(b), "union": rectJSON(a.Union(b))}
		if a.Intersects(b) {
			e["intersection"] = rectJSON(a.Intersect(b))
		}
		ps = append(ps, e)
	}
	return result{"rects": out, "unbounded_is_finite": device.InfiniteRect.IsFinite(), "pairs": ps}
}

var boxes = []struct {
	key string
	box onepdf.PageBox
}{{"crop", onepdf.CropBox}, {"media", onepdf.MediaBox}, {"bleed", onepdf.BleedBox}, {"trim", onepdf.TrimBox}, {"art", onepdf.ArtBox}}

func modelPages(doc *onepdf.Document, args map[string]json.RawMessage) result {
	var display, boxcolor bool
	json.Unmarshal(args["display"], &display)
	json.Unmarshal(args["boxcolor"], &boxcolor)
	res := result{"count": doc.PageCount(), "collection_count": doc.PageCount()}
	pages := []any{}
	for p := range doc.Pages() {
		e := m{"index": p.Index(), "object": objNum(p.Dict()), "index_of": doc.PageIndex(objNum(p.Dict()))}
		explicit := m{}
		for _, b := range boxes {
			r := p.Box(b.box)
			e[b.key] = rectJSON(r)
			e["get_"+b.key] = rectJSON(p.Box(b.box))
			explicit[b.key] = p.HasBox(b.box)
		}
		e["explicit"] = explicit
		e["rotate"] = p.Rotate()
		e["user_unit"] = p.UserUnit()
		if r := p.Resources(); r != nil {
			e["resources"] = dictBody(r)
		} else {
			e["resources"] = nil
		}
		contents := []any{}
		for _, s := range p.Contents() {
			contents = append(contents, streamDigest(s))
		}
		e["contents"] = contents
		if display {
			disp := m{}
			for _, b := range boxes {
				for _, rot := range []bool{false, true} {
					for _, uu := range []bool{false, true} {
						s := p.DisplaySize(b.box, rot, uu)
						name := b.key + "/plain/"
						if rot {
							name = b.key + "/rotate/"
						}
						if uu {
							name += "unit"
						} else {
							name += "plain"
						}
						disp[name] = m{"width": s.Width, "height": s.Height, "width_in": s.WidthInches(), "height_in": s.HeightInches(),
							"width_mm": s.WidthMillimeters(), "height_mm": s.HeightMillimeters()}
					}
				}
			}
			e["display"] = disp
		}
		if boxcolor {
			bc := m{}
			for _, b := range boxes {
				if b.box == onepdf.MediaBox {
					continue
				}
				ci, ok := p.BoxColor(b.box)
				if !ok {
					bc[b.key] = nil
					continue
				}
				style := "solid"
				if ci.Style == onepdf.BoxDashed {
					style = "dashed"
				}
				bc[b.key] = m{"color": []float64{ci.R, ci.G, ci.B}, "line_width": ci.LineWidth, "style": style, "dash": ci.Dash}
			}
			e["box_color"] = bc
		}
		if l, ok := p.Label(); ok {
			e["label"] = l
		}
		pages = append(pages, e)
	}
	res["pages"] = pages
	if raw, ok := args["lookup"]; ok {
		var nums []int
		json.Unmarshal(raw, &nums)
		lk := m{}
		for _, n := range nums {
			lk[itoa(n)] = doc.PageIndex(n)
		}
		res["lookup"] = lk
	}
	if raw, ok := args["out_of_range"]; ok {
		var nums []int
		json.Unmarshal(raw, &nums)
		oor := m{}
		for _, n := range nums {
			_, err := doc.Page(n)
			oor[itoa(n)] = err != nil
		}
		res["out_of_range"] = oor
	}
	return res
}

func objNum(d *onepdf.Dict) int {
	if r := d.Ref(); !r.IsZero() {
		return r.Number
	}
	return -1
}

func itoa(n int) string { b, _ := json.Marshal(n); return string(b) }

func modelCatalog(doc *onepdf.Document) result {
	res := result{"tagged": doc.IsTagged(), "structure_tree_root": doc.StructTreeRoot() != nil,
		// A document is redacted only by a Redact call on this instance, so one just opened never is.
		"redacted": doc.IsRedacted(), "page_count": doc.PageCount(), "catalog": dictBody(doc.Catalog())}
	if l := doc.Language(); l != "" {
		res["language"] = l
	}
	if s := doc.StructTreeRoot(); s != nil {
		res["structure_tree_root_dict"] = dictBody(s)
	}
	return res
}

func modelInfo(doc *onepdf.Document) result {
	info := doc.Info()
	res := result{"present": info != nil}
	entries := m{}
	for k, v := range info.Entries() {
		entries[k] = v
	}
	res["entries"] = entries
	for _, f := range [][2]string{{"title", "Title"}, {"author", "Author"}, {"subject", "Subject"}, {"keywords", "Keywords"},
		{"creator", "Creator"}, {"producer", "Producer"}, {"trapped", "Trapped"}} {
		if s, ok := info.Get(f[1]); ok {
			res[f[0]] = s
		}
	}
	if t, ok := info.CreationDate(); ok {
		res["creation_date"] = utc(t)
	}
	if t, ok := info.ModDate(); ok {
		res["modification_date"] = utc(t)
	}
	return res
}

func modelXMP(doc *onepdf.Document) result {
	x := doc.XMP()
	if x == nil {
		return result{"present": false}
	}
	res := result{"present": true, "well_formed": x.WellFormed, "raw": digest(x.Raw)}
	if !x.WellFormed {
		return res
	}
	str := func(k, v string) {
		if v != "" {
			res[k] = v
		}
	}
	str("title", x.Title)
	res["creators"], res["subjects"] = nonNil(x.Creators), nonNil(x.Subjects)
	str("description", x.Description)
	str("keywords", x.Keywords)
	str("producer", x.Producer)
	str("creator_tool", x.CreatorTool)
	for k, t := range map[string]time.Time{"create_date": x.CreateDate, "modify_date": x.ModifyDate, "metadata_date": x.MetadataDate} {
		if !t.IsZero() {
			res[k] = utc(t)
		}
	}
	if x.PDFAPart != 0 {
		res["pdfa_part"] = x.PDFAPart
	}
	str("pdfa_conformance", x.PDFAConformance)
	if x.PDFUAPart != 0 {
		res["pdfua_part"] = x.PDFUAPart
	}
	if x.PDFUARevision != 0 {
		res["pdfua_revision"] = x.PDFUARevision
	}
	return res
}

func nonNil(s []string) []string {
	if s == nil {
		return []string{}
	}
	return s
}

func modelLabels(doc *onepdf.Document) result {
	l := doc.PageLabels()
	res := result{"present": l != nil}
	ranges := []any{}
	for _, r := range l.Ranges() {
		style := "none"
		if r.Style != onepdf.LabelNone {
			style = string(rune(r.Style))
		}
		ranges = append(ranges, m{"first_page": r.FirstPage, "style": style, "prefix": r.Prefix, "start": r.Start})
	}
	res["ranges"] = ranges
	labels, pageLabels := []any{}, []any{}
	for i := 0; i < doc.PageCount(); i++ {
		if l == nil {
			labels = append(labels, nil)
		} else {
			labels = append(labels, l.Label(i))
		}
		p, _ := doc.Page(i)
		if s, ok := p.Label(); ok {
			pageLabels = append(pageLabels, s)
		} else {
			pageLabels = append(pageLabels, nil)
		}
	}
	res["labels"], res["page_labels"] = labels, pageLabels
	return res
}

func optNum(o onepdf.Opt[float64], key string, e m) {
	if o.Valid {
		e[key] = o.Value
	}
}

func destJSON(d *onepdf.Destination) any {
	if d == nil {
		return nil
	}
	e := m{"page": d.Page, "remote": d.Remote, "structure": d.Structure}
	if d.Fit != "" {
		e["fit"] = d.Fit
	}
	if d.Name != "" {
		e["name"] = d.Name
	}
	if d.StructElem != nil && !d.StructElem.Ref().IsZero() {
		e["structure_element"] = d.StructElem.Ref().Number
	}
	optNum(d.Left, "left", e)
	optNum(d.Bottom, "bottom", e)
	optNum(d.Right, "right", e)
	optNum(d.Top, "top", e)
	optNum(d.Zoom, "zoom", e)
	return e
}

func actionJSON(a *onepdf.Action) any {
	if a == nil {
		return nil
	}
	e := m{"type": a.Type}
	for k, v := range map[string]string{"uri": a.URI, "file": a.File, "named": a.Named, "javascript": a.JavaScript} {
		if v != "" {
			e[k] = v
		}
	}
	if a.Destination != nil {
		e["destination"] = destJSON(a.Destination)
	}
	if len(a.Next) > 0 {
		next := []any{}
		for _, n := range a.Next {
			next = append(next, actionJSON(n))
		}
		e["next"] = next
	}
	return e
}

// outlineJSON renders an outline tree without recursion on its depth: the tree is flattened into
// explicit work items and the JSON objects are linked as they are made.
func outlineJSON(root *onepdf.OutlineItem) any {
	type work struct {
		it  *onepdf.OutlineItem
		out m
	}
	make1 := func(it *onepdf.OutlineItem) m {
		e := m{"title": it.Title, "open": it.Open, "bold": it.Bold, "italic": it.Italic, "children": []any{}}
		if it.HasColor {
			e["color"] = it.Color[:]
		}
		if it.Destination != nil {
			e["destination"] = destJSON(it.Destination)
		}
		if it.Action != nil {
			e["action"] = actionJSON(it.Action)
		}
		return e
	}
	top := make1(root)
	stack := []work{{root, top}}
	for len(stack) > 0 {
		w := stack[len(stack)-1]
		stack = stack[:len(stack)-1]
		kids := []any{}
		for _, k := range w.it.Children {
			ke := make1(k)
			kids = append(kids, ke)
			stack = append(stack, work{k, ke})
		}
		w.out["children"] = kids
	}
	return top
}

func modelNamed(doc *onepdf.Document, args map[string]json.RawMessage) result {
	names := []string{}
	for n := range doc.NamedDestinations() {
		names = append(names, n)
	}
	sort.Strings(names)
	var resolve []string
	json.Unmarshal(args["resolve"], &resolve)
	resolved := m{}
	for _, n := range resolve {
		if d, ok := doc.NamedDestination(n); ok {
			resolved[n] = destJSON(d)
		} else {
			resolved[n] = nil
		}
	}
	return result{"names": names, "resolved": resolved}
}

func annotJSON(a *onepdf.Annotation) any {
	e := m{"object": objNum(a.Dict), "subtype": a.Subtype, "rect": rectJSON(a.Rect), "flags": a.Flags,
		"quad_points": nonNilF(a.QuadPoints), "page": a.Page.Index(), "has_appearance": a.HasAppearance()}
	for _, f := range [][2]string{{"contents", "Contents"}, {"title", "T"}, {"name", "NM"}} {
		if s, ok := a.Dict.Get(f[1]).(onepdf.String); ok {
			e[f[0]] = s.Text()
		}
	}
	if a.Color != nil {
		e["color"] = a.Color
	}
	if !a.Modified.IsZero() {
		e["modified"] = utc(a.Modified)
	}
	if a.Popup != nil {
		e["popup"] = objNum(a.Popup)
	}
	ap := m{}
	for k, kind := range map[string]onepdf.AppearanceKind{"normal": onepdf.AppearanceNormal, "rollover": onepdf.AppearanceRollover, "down": onepdf.AppearanceDown} {
		ap[k] = streamDigest(a.AppearanceStream(kind))
	}
	e["appearance"] = ap
	if a.URI != "" {
		e["uri"] = a.URI
	}
	if a.Destination != nil {
		e["destination"] = destJSON(a.Destination)
	}
	if a.Action != nil {
		e["action"] = actionJSON(a.Action)
	}
	if a.AttachedFile != nil {
		e["attached_file"] = embeddedJSON(a.AttachedFile)
	}
	return e
}

func nonNilF(s []float64) []float64 {
	if s == nil {
		return []float64{}
	}
	return s
}

func modelAnnotations(doc *onepdf.Document) result {
	pages := []any{}
	for p := range doc.Pages() {
		annots, links := []any{}, []any{}
		for _, a := range p.Annotations() {
			annots = append(annots, annotJSON(a))
		}
		for _, a := range p.Links() {
			links = append(links, annotJSON(a))
		}
		pages = append(pages, m{"index": p.Index(), "annotations": annots, "links": links})
	}
	return result{"pages": pages}
}

func embeddedJSON(f *onepdf.EmbeddedFile) any {
	e := m{"name": f.Name, "page": f.Page, "has_content": f.HasContent()}
	if f.Description != "" {
		e["description"] = f.Description
	}
	if f.MIMEType != "" {
		e["mime_type"] = f.MIMEType
	}
	if f.Size.Valid {
		e["size"] = f.Size.Value
	}
	if f.CheckSum != nil {
		e["checksum"] = hex.EncodeToString(f.CheckSum)
	}
	if !f.Created.IsZero() {
		e["created"] = utc(f.Created)
	}
	if !f.Modified.IsZero() {
		e["modified"] = utc(f.Modified)
	}
	if f.Relationship != "" {
		e["relationship"] = f.Relationship
	}
	if f.HasContent() {
		b, _ := f.Content()
		e["content"] = digest(b)
	}
	return e
}

func modelViewerPrefs(doc *onepdf.Document) result {
	v := doc.ViewerPreferences()
	if v == nil {
		return result{"present": false}
	}
	res := result{"present": true, "dictionary": dictBody(v.Dict)}
	for k, o := range map[string]onepdf.Opt[bool]{"center_window": v.CenterWindow, "fit_window": v.FitWindow, "hide_menubar": v.HideMenubar,
		"hide_toolbar": v.HideToolbar, "hide_window_ui": v.HideWindowUI, "display_doc_title": v.DisplayDocTitle, "pick_tray_by_pdf_size": v.PickTrayByPDFSize} {
		if o.Valid {
			res[k] = o.Value
		}
	}
	if v.PrintScaling.Valid {
		res["print_scaling"] = v.PrintScaling.Value.String()
	}
	if v.Duplex.Valid {
		res["duplex"] = v.Duplex.Value.String()
	}
	if v.NumCopies.Valid {
		res["num_copies"] = v.NumCopies.Value
	}
	if v.PrintPageRange != nil {
		rg := []any{}
		for _, r := range v.PrintPageRange {
			rg = append(rg, []int{r[0], r[1]})
		}
		res["print_page_range"] = rg
	}
	for k, o := range map[string]onepdf.Opt[onepdf.PageBox]{"print_area": v.PrintArea, "print_clip": v.PrintClip, "view_area": v.ViewArea, "view_clip": v.ViewClip} {
		if o.Valid {
			res[k] = o.Value.String()
		}
	}
	return res
}

var kindNames = map[onepdf.FieldKind]string{onepdf.FieldText: "text", onepdf.FieldCheckBox: "checkbox", onepdf.FieldRadioButton: "radio",
	onepdf.FieldPushButton: "pushbutton", onepdf.FieldComboBox: "combo", onepdf.FieldListBox: "list", onepdf.FieldSignature: "signature"}

func fieldJSON(root *onepdf.Field) any {
	one := func(f *onepdf.Field) m {
		kind := kindNames[f.Kind()]
		if kind == "" {
			kind = "unknown"
		}
		e := m{"object": objNum(f.Dict()), "full_name": f.FullName(), "kind": kind, "values": nonNil(f.Values()),
			"raw_value": canon(f.RawValue()), "flags": f.Flags(), "read_only": f.IsReadOnly(), "required": f.IsRequired(),
			"multiline": f.IsMultiline(), "password": f.IsPassword(), "multi_select": f.IsMultiSelect(), "signed": f.IsSigned(),
			"parent": -1, "children": []any{}}
		if f.Name() != "" {
			e["partial_name"] = f.Name()
		}
		if v, ok := f.Value(); ok {
			e["value"] = v
		}
		if v, ok := f.DefaultValue(); ok {
			e["default_value"] = v
		}
		opts := []any{}
		for _, o := range f.Options() {
			opts = append(opts, m{"export": o.Export, "display": o.Display})
		}
		e["options"] = opts
		if n, ok := f.MaxLength(); ok {
			e["max_length"] = n
		}
		if f.Parent() != nil {
			e["parent"] = objNum(f.Parent().Dict())
		}
		ws := []any{}
		for _, w := range f.Widgets() {
			ws = append(ws, objNum(w))
		}
		e["widgets"] = ws
		return e
	}
	type work struct {
		f   *onepdf.Field
		out m
	}
	top := one(root)
	stack := []work{{root, top}}
	for len(stack) > 0 {
		w := stack[len(stack)-1]
		stack = stack[:len(stack)-1]
		kids := []any{}
		for _, k := range w.f.Children() {
			ke := one(k)
			kids = append(kids, ke)
			stack = append(stack, work{k, ke})
		}
		w.out["children"] = kids
	}
	return top
}

func modelForm(doc *onepdf.Document, args map[string]json.RawMessage) result {
	f := doc.Form()
	if f == nil {
		return result{"present": false}
	}
	res := result{"present": true, "need_appearances": f.NeedAppearances(), "signature_flags": f.SignatureFlags(), "has_xfa": f.HasXFA()}
	if b, _ := f.XFA(); b != nil {
		res["xfa"] = digest(b)
	}
	fields := []any{}
	for _, fl := range f.Fields() {
		fields = append(fields, fieldJSON(fl))
	}
	res["fields"] = fields
	all, terminal := []string{}, []string{}
	for fl := range f.All() {
		all = append(all, fl.FullName())
	}
	for fl := range f.Terminal() {
		terminal = append(terminal, fl.FullName())
	}
	res["all"], res["terminal"] = all, terminal
	if raw, ok := args["find"]; ok {
		var names []string
		json.Unmarshal(raw, &names)
		find := m{}
		for _, n := range names {
			if fl := f.Find(n); fl != nil {
				find[n] = fl.FullName()
			} else {
				find[n] = nil
			}
		}
		res["find"] = find
	}
	return res
}
