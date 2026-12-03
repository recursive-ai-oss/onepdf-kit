package main

import (
	"bytes"
	"context"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"

	"recursiveai.org/go/onepdf"
)

// tag_work and struct_work (docs/suite-tagging.md, docs/suite-structure.md): one script engine. The kit sends
// steps as data (extraction, tagging plans, the happy path, reading and editing the structure tree, removing tags)
// and a save; the engine performs them, reports what the library did, including the calls it refused, and the kit
// judges the saved bytes. Nothing is judged here.

func init() {
	register(&operation{name: "tag_work", run: opTagWork})
	register(&operation{name: "struct_work", run: opTagWork})
}

// tagScript is the state of one script.
type tagScript struct {
	doc    *onepdf.Document
	others map[string]*onepdf.Document
	text   map[string][]*onepdf.PageText
	plan   *onepdf.TagPlan
	elems  map[string]*onepdf.TagElement
	tree   *onepdf.StructTree
	labels []string
}

func opTagWork(c *call) result {
	args := c.req.Args
	var open struct {
		Editing *bool `json:"editing"`
	}
	json.Unmarshal(args["open"], &open)
	opts, _ := inspectOptions(args)
	if open.Editing == nil || *open.Editing {
		opts = append(opts, onepdf.WithEditing())
	}
	doc, err := onepdf.OpenBytes(c.input, opts...)
	if err != nil {
		return fromError(err)
	}
	defer doc.Close()
	s := &tagScript{doc: doc, others: map[string]*onepdf.Document{}, text: map[string][]*onepdf.PageText{}, elems: map[string]*onepdf.TagElement{}}
	for name, b64 := range c.req.Inputs {
		raw, err := base64.StdEncoding.DecodeString(b64)
		if err != nil {
			return result{"status": "crash", "detail": "an extra input is not base64"}
		}
		od, err := onepdf.OpenBytes(raw, onepdf.WithEditing())
		if err != nil {
			return fromError(err)
		}
		defer od.Close()
		s.others[name] = od
	}
	var steps []map[string]json.RawMessage
	json.Unmarshal(args["steps"], &steps)
	answers := make([]any, 0, len(steps))
	for i, step := range steps {
		ans := map[string]any{"do": argString(step, "do")}
		if err := s.step(step, ans); err != nil {
			var un errUnsupportedStep
			if errors.As(err, &un) {
				return unsupported(un.Error())
			}
			ans["error"] = tagErrorAnswer(err)
			_ = i
		}
		answers = append(answers, ans)
	}
	out := result{"steps": answers}
	var save struct {
		Mode       string `json:"mode"`
		DocumentID string `json:"document_id"`
	}
	json.Unmarshal(args["save"], &save)
	if save.Mode == "none" {
		return out
	}
	var sopts []onepdf.SaveOption
	if save.DocumentID != "" {
		id, err := hex.DecodeString(save.DocumentID)
		if err != nil {
			return result{"status": "crash", "detail": "document_id is not hex"}
		}
		sopts = append(sopts, onepdf.WithDocumentID(id))
	}
	if opts := tagConformanceSave(args["save"]); opts != nil {
		return unsupported("a PDF/UA or PDF/A save waits on the PDF/UA support")
	}
	var buf bytes.Buffer
	if save.Mode == "incremental" {
		err = doc.SaveIncremental(&buf, sopts...)
	} else {
		err = doc.Save(&buf, sopts...)
	}
	if err != nil {
		out["save_error"] = map[string]any{"error": tagErrorAnswer(err)}
		return out
	}
	out["output"] = base64.StdEncoding.EncodeToString(buf.Bytes())
	return out
}

// tagErrorAnswer names an error the way the suites' cases do.
func tagErrorAnswer(err error) map[string]any {
	e := map[string]any{"message": err.Error()}
	var te *onepdf.TagError
	switch {
	case errors.As(err, &te):
		e["type"] = "PdfTaggingException"
		e["reason"] = te.Reason.String()
		e["page"] = te.Page
	case errors.Is(err, context.Canceled):
		e["type"] = "OperationCanceledException"
	case errors.Is(err, onepdf.ErrLimit):
		e["type"] = "PdfLimitException"
	case errors.Is(err, onepdf.ErrNotEditable):
		e["type"] = "InvalidOperationException"
	case errors.Is(err, onepdf.ErrArgument):
		e["type"] = "ArgumentException"
	case errors.Is(err, onepdf.ErrFormat), errors.Is(err, onepdf.ErrPassword), errors.Is(err, onepdf.ErrEncryption):
		e["type"] = "PdfFormatException"
	default:
		e["type"] = "Exception"
	}
	return e
}

func (s *tagScript) docOf(name string) *onepdf.Document {
	if name == "" || name == "main" {
		return s.doc
	}
	return s.others[name]
}

func strOr(step map[string]json.RawMessage, key, def string) string {
	if v := argString(step, key); v != "" {
		return v
	}
	return def
}

func hasKey(step map[string]json.RawMessage, key string) bool {
	_, ok := step[key]
	return ok
}

func flag(step map[string]json.RawMessage, key string, def bool) bool {
	raw, ok := step[key]
	if !ok {
		return def
	}
	var b bool
	if json.Unmarshal(raw, &b) != nil {
		return def
	}
	return b
}

func (s *tagScript) step(step map[string]json.RawMessage, ans map[string]any) error {
	kind := argString(step, "do")
	if ok, err := s.tagStep(kind, step, ans); ok {
		return err
	}
	return s.structStep(kind, step, ans)
}

func (s *tagScript) structStep(kind string, step map[string]json.RawMessage, ans map[string]any) error {
	switch kind {
	case "is_tagged":
		ans["is_tagged"] = s.doc.IsTagged()
	case "tree":
		s.tree = s.doc.Structure()
		ans["tree"] = s.writeTree(false)
	case "refresh":
		old := s.tree
		if old == nil {
			old = s.doc.Structure()
		}
		s.tree = s.doc.RefreshStructure()
		stale := old != nil && old.IsStale()
		throws := false
		if old != nil {
			_, err := old.Items()
			throws = err != nil
		}
		ans["old_is_stale"], ans["old_children_throw"] = stale, throws
		ans["tree"] = s.writeTree(false)
	case "find_missing":
		t, err := s.theTree()
		if err != nil {
			return err
		}
		miss, err := t.FindMissingContent()
		if err != nil {
			return err
		}
		list := []any{}
		for _, m := range miss {
			list = append(list, map[string]any{"mcid": m.MCID, "page_index": m.Page, "stream": streamNum(m.Stream)})
		}
		ans["missing"] = list
	case "set_type":
		n, err := s.node(step)
		if err != nil {
			return err
		}
		if hasKey(step, "role") {
			return n.SetType(argString(step, "role"))
		}
		return n.SetType(argString(step, "type"))
	case "set_prop":
		return s.setProp(step)
	case "set_attribute":
		n, err := s.node(step)
		if err != nil {
			return err
		}
		return n.SetAttribute(argString(step, "owner"), argString(step, "key"), attrValue(step["value"]))
	case "get_attribute":
		n, err := s.node(step)
		if err != nil {
			return err
		}
		ans["value"] = canon(n.Attribute(argString(step, "owner"), argString(step, "key")))
	case "map_role":
		t, err := s.theTree()
		if err != nil {
			return err
		}
		return t.MapRole(argString(step, "custom"), argString(step, "standard"))
	case "move":
		it, err := s.item(step)
		if err != nil {
			return err
		}
		var parent *onepdf.StructElem
		if hasKey(step, "to") {
			var p []int
			json.Unmarshal(step["to"], &p)
			n, err := s.nodeAt(p)
			if err != nil {
				return err
			}
			parent = n
		}
		return it.MoveTo(parent, int(argInt(step, "index", -1)))
	case "remove":
		it, err := s.item(step)
		if err != nil {
			return err
		}
		mode := onepdf.StructUnwrap
		if argString(step, "mode") == "ToArtifacts" {
			mode = onepdf.StructToArtifacts
		}
		err = it.Remove(mode)
		ans["is_removed_after"] = it.IsRemoved()
		return err
	case "node":
		it, err := s.item(step)
		if err != nil {
			return err
		}
		ans["node"] = []any{s.writeItem(it, true)}
	case "insert_child":
		n, err := s.node(step)
		if err != nil {
			return err
		}
		_, err = n.InsertChild(argString(step, "type"), int(argInt(step, "index", -1)))
		return err
	case "wrap":
		var p []int
		json.Unmarshal(step["path"], &p)
		first, count := int(argInt(step, "first", 0)), int(argInt(step, "count", 0))
		if len(p) == 0 {
			t, err := s.theTree()
			if err != nil {
				return err
			}
			_, err = t.WrapChildren(argString(step, "type"), first, count)
			return err
		}
		n, err := s.nodeAt(p)
		if err != nil {
			return err
		}
		_, err = n.WrapChildren(argString(step, "type"), first, count)
		return err
	case "remove_tags":
		return s.removeTags(step, ans)
	case "check_ua", "prepare_ua", "xmp":
		return errUnsupportedStep(kind + " waits on the PDF/UA support")
	default:
		return errUnsupportedStep(kind)
	}
	return nil
}

func (s *tagScript) removeTags(step map[string]json.RawMessage, ans map[string]any) error {
	var o struct {
		MarkedContent       string `json:"marked_content"`
		DryRun              bool   `json:"dry_run"`
		RemoveArtifactMarks bool   `json:"remove_artifact_marks"`
	}
	json.Unmarshal(step["options"], &o)
	opts := onepdf.RemoveTagsOptions{DryRun: o.DryRun, RemoveArtifactMarks: o.RemoveArtifactMarks}
	if o.MarkedContent == "ConvertToBmc" {
		opts.MarkedContent = onepdf.ConvertSequencesToBMC
	}
	r, err := s.doc.RemoveTags(opts)
	if err != nil {
		return err
	}
	ans["mark_info_removed"] = r.MarkInfoRemoved
	ans["structure_tree_removed"] = r.StructureTreeRemoved
	ans["actual_text_kept"] = r.ActualTextKept
	ans["artifact_sequences_removed"] = r.ArtifactSequencesRemoved
	ans["sequences_removed"] = r.SequencesRemoved
	ans["streams_changed"] = r.StreamsChanged
	ans["struct_parents_removed"] = r.StructParentsRemoved
	ans["warnings"] = strs(r.Warnings)
	return nil
}

func streamNum(st *onepdf.Stream) int {
	if st == nil {
		return -1
	}
	if r := st.Dict().Ref(); !r.IsZero() {
		return r.Number
	}
	return -1
}

func attrValue(raw json.RawMessage) onepdf.Object {
	var v any
	dec := json.NewDecoder(bytes.NewReader(raw))
	dec.UseNumber()
	if dec.Decode(&v) != nil {
		return nil
	}
	switch x := v.(type) {
	case string:
		return onepdf.Name(x)
	case bool:
		return onepdf.Bool(x)
	case json.Number:
		if i, err := x.Int64(); err == nil {
			return onepdf.Int(i)
		}
		f, _ := x.Float64()
		return onepdf.Real(f)
	case map[string]any:
		if t, ok := x["text"].(string); ok {
			return onepdf.TextString(t)
		}
	}
	return nil
}

func (s *tagScript) theTree() (*onepdf.StructTree, error) {
	if s.tree == nil {
		s.tree = s.doc.Structure()
	}
	if s.tree == nil {
		return nil, fmt.Errorf("%w: the document has no structure tree", onepdf.ErrNotEditable)
	}
	return s.tree, nil
}

func (s *tagScript) walk(path []int) (onepdf.StructChild, error) {
	t, err := s.theTree()
	if err != nil {
		return onepdf.StructChild{}, err
	}
	cur := t.Children
	var it onepdf.StructChild
	for n, i := range path {
		if i < 0 || i >= len(cur) {
			return it, fmt.Errorf("%w: no entry at path %v", onepdf.ErrArgument, path[:n+1])
		}
		it = cur[i]
		cur = nil
		if it.Kind == onepdf.StructElement {
			cur = it.Elem.Children
		}
	}
	if len(path) == 0 {
		return it, fmt.Errorf("%w: the path names the root", onepdf.ErrArgument)
	}
	return it, nil
}

func (s *tagScript) item(step map[string]json.RawMessage) (onepdf.StructChild, error) {
	var p []int
	json.Unmarshal(step["path"], &p)
	return s.walk(p)
}

func (s *tagScript) nodeAt(p []int) (*onepdf.StructElem, error) {
	it, err := s.walk(p)
	if err != nil {
		return nil, err
	}
	if it.Kind != onepdf.StructElement {
		return nil, fmt.Errorf("%w: the path names content, not an element", onepdf.ErrArgument)
	}
	return it.Elem, nil
}

func (s *tagScript) node(step map[string]json.RawMessage) (*onepdf.StructElem, error) {
	var p []int
	json.Unmarshal(step["path"], &p)
	return s.nodeAt(p)
}

func (s *tagScript) setProp(step map[string]json.RawMessage) error {
	n, err := s.node(step)
	if err != nil {
		return err
	}
	var str *string
	var num *int
	var v any
	dec := json.NewDecoder(bytes.NewReader(step["value"]))
	dec.UseNumber()
	if len(step["value"]) > 0 && dec.Decode(&v) == nil {
		switch x := v.(type) {
		case string:
			str = &x
		case json.Number:
			i, _ := x.Int64()
			k := int(i)
			num = &k
		}
	}
	text := ""
	if str != nil {
		text = *str
	}
	spanN := 0
	if num != nil {
		spanN = *num
	}
	switch argString(step, "prop") {
	case "alt":
		return n.SetAlt(text)
	case "actual_text":
		return n.SetActualText(text)
	case "expansion":
		return n.SetExpansion(text)
	case "lang":
		return n.SetLang(text)
	case "title":
		return n.SetTitle(text)
	case "scope":
		return n.SetScope(text)
	case "col_span":
		return n.SetColSpan(spanN)
	case "row_span":
		return n.SetRowSpan(spanN)
	case "list_numbering":
		return n.SetListNumbering(text)
	}
	return errUnsupportedStep("property " + argString(step, "prop"))
}

// ---- reading the tree out ------------------------------------------------------------------------------------

func nz(s string) any {
	if s == "" {
		return nil
	}
	return s
}

func (s *tagScript) writeTree(text bool) any {
	t := s.tree
	if t == nil {
		return nil
	}
	rm := map[string]any{}
	for k, v := range t.RoleMap {
		rm[k] = v
	}
	diags := []any{}
	for _, d := range t.Diagnostics {
		sev := "Warning"
		diags = append(diags, map[string]any{"severity": sev, "object": d.Object, "message": d.Message})
	}
	elems := []any{}
	for e := range t.Elements() {
		elems = append(elems, e.Type)
	}
	kids := []any{}
	for _, c := range t.Children {
		kids = append(kids, s.writeItem(c, text))
	}
	return map[string]any{"element_count": t.ElementCount(), "is_stale": t.IsStale(), "role_map": rm,
		"diagnostics": diags, "elements": elems, "children": kids}
}

func (s *tagScript) annotIndex(c onepdf.StructChild) int {
	if c.Page < 0 || c.Page >= s.doc.NumPages() || c.Object == nil {
		return -1
	}
	p, err := s.doc.Page(c.Page)
	if err != nil {
		return -1
	}
	for i, a := range p.Annotations() {
		if a.Dict == c.Object || (!a.Dict.Ref().IsZero() && a.Dict.Ref() == c.Object.Ref()) {
			return i
		}
	}
	return -1
}

func (s *tagScript) writeItem(c onepdf.StructChild, text bool) any {
	m := map[string]any{"index": c.Index(), "page_index": c.Page, "is_removed": c.IsRemoved(), "has_parent": c.Parent() != nil}
	switch c.Kind {
	case onepdf.StructElement:
		e := c.Elem
		m["page_index"] = e.Page
		m["kind"], m["type"], m["standard_type"] = "element", e.Type, nz(e.StandardType)
		m["object"] = -1
		if r := e.Dict.Ref(); !r.IsZero() {
			m["object"] = r.Number
		}
		m["id"], m["title"], m["lang"], m["alt"] = nz(e.ID), nz(e.Title), nz(e.Lang), nz(e.Alt)
		m["actual_text"], m["expansion"], m["scope"] = nz(e.ActualText), nz(e.Expansion), nz(e.Scope())
		if n, ok := e.ColSpan(); ok {
			m["col_span"] = n
		}
		if n, ok := e.RowSpan(); ok {
			m["row_span"] = n
		}
		m["list_numbering"] = nz(e.ListNumbering())
		m["headers"] = strs(e.Headers())
		attrs := []any{}
		for _, a := range e.Attributes() {
			attrs = append(attrs, canon(a))
		}
		m["attributes"] = attrs
		if text {
			m["text"] = e.Text()
		}
		kids := []any{}
		for _, k := range e.Children {
			kids = append(kids, s.writeItem(k, text))
		}
		m["children"] = kids
	case onepdf.StructContent:
		m["kind"], m["mcid"], m["stream"] = "mcr", c.MCID, streamNum(c.Stream)
		form := false
		if c.Stream != nil {
			sub, _ := c.Stream.Dict().Name("Subtype")
			form = sub == "Form"
		}
		m["form"] = form
	default:
		m["kind"] = "objr"
		target := -1
		if c.Object != nil {
			if r := c.Object.Ref(); !r.IsZero() {
				target = r.Number
			}
		}
		m["target"] = target
		idx := s.annotIndex(c)
		m["is_annotation"] = idx >= 0
		m["annot_index"] = idx
	}
	return m
}

// tagConformanceSave returns the save options the engine cannot honour yet (conformance saves), or nil.
func tagConformanceSave(raw json.RawMessage) map[string]json.RawMessage {
	var save struct {
		Options map[string]json.RawMessage `json:"options"`
	}
	json.Unmarshal(raw, &save)
	for _, k := range []string{"pdfua", "pdfa"} {
		if _, ok := save.Options[k]; ok {
			return save.Options
		}
	}
	return nil
}
