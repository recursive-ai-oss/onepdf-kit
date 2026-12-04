package main

import (
	"context"
	"encoding/json"
	"fmt"

	"recursiveai.org/go/onepdf"
	"recursiveai.org/go/onepdf/tag"
	"recursiveai.org/go/onepdf/text"
)

// The tagging steps of the script: extraction, the plan API, the happy path and the artifact pass.

func (s *tagScript) tagStep(kind string, step map[string]json.RawMessage, ans map[string]any) (bool, error) {
	switch kind {
	case "extract":
		return true, s.extract(step, ans)
	case "plan_new":
		d := s.docOf(argString(step, "on"))
		if d == nil {
			return true, fmt.Errorf("%w: no document named %q", onepdf.ErrArgument, argString(step, "on"))
		}
		s.plan = tag.NewPlan(d)
		s.elems = map[string]*tag.Element{}
		s.plan.Title = argString(step, "title")
		s.plan.Language = argString(step, "language")
	case "plan_repeat":
		role := roleOf(argString(step, "role"))
		nested := flag(step, "nested", false)
		var last *tag.Element
		for i := 0; i < int(argInt(step, "count", 0)); i++ {
			var e *tag.Element
			var err error
			if nested && last != nil {
				e, err = last.Add(role)
			} else {
				e, err = s.plan.Add(role)
			}
			if err != nil {
				return true, err
			}
			last = e
		}
	case "plan_add":
		return true, s.planAdd(step)
	case "plan_content":
		e := s.elems[argString(step, "to")]
		cs, err := s.contents(step["content"])
		if err != nil {
			return true, err
		}
		return true, e.AddContent(cs...)
	case "plan_artifact":
		var raw json.RawMessage = step["content"]
		var one map[string]json.RawMessage
		json.Unmarshal(raw, &one)
		c, err := s.content(one)
		if err != nil {
			return true, err
		}
		return true, s.plan.Artifact(c, artifactKind(strOr(step, "kind", "Plain")))
	case "plan_artifact_headers_footers":
		s.plan.ArtifactHeadersAndFooters(s.text[strOr(step, "source", "main")])
	case "plan_from_roles":
		fn, asked := roleFunc(step)
		plan, err := tag.PlanBlocks(s.doc, s.text[strOr(step, "source", "main")], fn, s.tagOptions(step)...)
		ans["asked"] = strs(*asked)
		if err != nil {
			return true, err
		}
		s.plan = plan
		ans["plan_warnings"] = strs(plan.Warnings)
	case "plan_info":
		ans["title"], ans["language"] = nz(s.plan.Title), nz(s.plan.Language)
		ans["warnings"] = strs(s.plan.Warnings)
	case "apply":
		ctx := context.Background()
		if flag(step, "cancel", false) {
			c, cancel := context.WithCancel(ctx)
			cancel()
			ctx = c
		}
		r, err := tag.ApplyContext(ctx, s.doc, s.plan)
		if err != nil {
			return true, err
		}
		tagResultAnswer(r, ans)
	case "tag":
		fn, asked := roleFunc(step)
		var customized []string
		opts := s.tagOptions(step)
		if cust := s.customizer(step, &customized); cust != nil {
			opts = append(opts, tag.WithCustomize(cust))
		}
		r, err := tag.Tag(s.doc, s.text[strOr(step, "source", "main")], fn, opts...)
		ans["asked"], ans["customized"] = strs(*asked), strs(customized)
		ans["label_calls"] = strs(s.labels)
		s.labels = nil
		if err != nil {
			return true, err
		}
		tagResultAnswer(r, ans)
		s.tree = nil
	case "artifact_graphics":
		return true, s.artifactGraphics(ans)
	case "overlay_text":
		return true, s.overlayText(step)
	default:
		return false, nil
	}
	return true, nil
}

func tagResultAnswer(r *tag.Result, ans map[string]any) {
	ans["annotations_made_indirect"] = r.AnnotationsMadeIndirect
	ans["annotations_tagged"] = r.AnnotationsTagged
	ans["artifact_sequences"] = r.ArtifactSequences
	ans["content_sequences"] = r.ContentSequences
	ans["elements_written"] = r.ElementsWritten
	ans["forms_copied"] = r.FormsCopied
	ans["pages_changed"] = r.PagesChanged
	ans["warnings"] = strs(r.Warnings)
}

func artifactKind(s string) tag.ArtifactKind {
	switch s {
	case "Header":
		return tag.ArtifactHeader
	case "Footer":
		return tag.ArtifactFooter
	case "Watermark":
		return tag.ArtifactWatermark
	case "Layout":
		return tag.ArtifactLayout
	case "Page":
		return tag.ArtifactPage
	}
	return tag.ArtifactPlain
}

func (s *tagScript) extract(step map[string]json.RawMessage, ans map[string]any) error {
	src := strOr(step, "source", "main")
	d := s.docOf(src)
	opts := []text.Option{text.WithRetainGlyphs(flag(step, "retain_glyphs", true)),
		text.WithUseStructureTree(flag(step, "use_structure_tree", false))}
	if hasKey(step, "detect_headers_and_footers") {
		opts = append(opts, text.WithDetectHeadersAndFooters(flag(step, "detect_headers_and_footers", true)))
	}
	pages, err := text.Extract(d, opts...)
	if err != nil {
		return err
	}
	s.text[strOr(step, "as", src)] = pages
	out := []any{}
	for _, p := range pages {
		blocks := []any{}
		for _, b := range p.Blocks {
			role := "Body"
			switch b.Role {
			case text.Header:
				role = "Header"
			case text.Footer:
				role = "Footer"
			}
			lines := []any{}
			for _, l := range b.Lines {
				cs := l.CellStarts
				if cs == nil {
					cs = []int{}
				}
				lines = append(lines, map[string]any{"text": l.Text(), "words": len(l.Words), "cell_starts": cs})
			}
			blocks = append(blocks, map[string]any{"role": role, "is_table": b.Table, "lines": lines})
		}
		out = append(out, blocks)
	}
	ans["pages"] = out
	return nil
}

func (s *tagScript) planAdd(step map[string]json.RawMessage) error {
	role := roleOf(argString(step, "role"))
	cs, err := s.contents(step["content"])
	if err != nil {
		return err
	}
	var e *tag.Element
	if hasKey(step, "parent") {
		e, err = s.elems[argString(step, "parent")].Add(role, cs...)
	} else {
		e, err = s.plan.Add(role, cs...)
	}
	if err != nil {
		return err
	}
	e.Alt, e.ActualText, e.Lang = argString(step, "alt"), argString(step, "actual_text"), argString(step, "lang")
	e.Scope = scopeOf(argString(step, "scope"))
	e.RowSpan, e.ColSpan = int(argInt(step, "row_span", 0)), int(argInt(step, "col_span", 0))
	if hasKey(step, "as") {
		s.elems[argString(step, "as")] = e
	}
	return nil
}

func (s *tagScript) contents(raw json.RawMessage) ([]tag.Content, error) {
	var list []map[string]json.RawMessage
	json.Unmarshal(raw, &list)
	var out []tag.Content
	for _, c := range list {
		tc, err := s.content(c)
		if err != nil {
			return nil, err
		}
		out = append(out, tc)
	}
	return out, nil
}

func (s *tagScript) content(c map[string]json.RawMessage) (tag.Content, error) {
	src := strOr(c, "source", "main")
	page := int(argInt(c, "page", 0))
	pageText := func() (*text.PageText, error) {
		pages := s.text[src]
		if page < 0 || page >= len(pages) {
			return nil, fmt.Errorf("%w: no extraction of page %d", onepdf.ErrArgument, page)
		}
		return pages[page], nil
	}
	i := func(k string) int { return int(argInt(c, k, 0)) }
	switch argString(c, "kind") {
	case "block", "block_object":
		pt, err := pageText()
		if err != nil {
			return tag.Content{}, err
		}
		return tag.Block(pt, i("block")), nil
	case "lines":
		pt, err := pageText()
		if err != nil {
			return tag.Content{}, err
		}
		return tag.Lines(pt, i("block"), i("first"), i("count")), nil
	case "words":
		pt, err := pageText()
		if err != nil {
			return tag.Content{}, err
		}
		return tag.Words(pt, i("block"), i("line"), i("first"), i("count")), nil
	case "cell":
		pt, err := pageText()
		if err != nil {
			return tag.Content{}, err
		}
		return tag.Cell(pt, i("block"), i("line"), i("cell")), nil
	case "graphics":
		r, _ := annotRect(c["rect"])
		if flag(c, "with_page_text", false) {
			pt, err := pageText()
			if err != nil {
				return tag.Content{}, err
			}
			return tag.GraphicsOn(pt, r), nil
		}
		return tag.Graphics(page, r), nil
	case "annotation":
		d := s.docOf(src)
		p, err := d.Page(page)
		if err != nil {
			return tag.Content{}, err
		}
		as := p.Annotations()
		if i("index") < 0 || i("index") >= len(as) {
			return tag.Content{}, fmt.Errorf("%w: no annotation %d", onepdf.ErrArgument, i("index"))
		}
		return tag.Annotation(as[i("index")]), nil
	}
	return tag.Content{}, errUnsupportedStep("content kind " + argString(c, "kind"))
}

// roleFunc answers for every block from the step's `roles`: a default and a table "<page>:<block>".
func roleFunc(step map[string]json.RawMessage) (func(tag.BlockInfo) tag.BlockRole, *[]string) {
	var roles struct {
		Default string            `json:"default"`
		Blocks  map[string]string `json:"blocks"`
	}
	json.Unmarshal(step["roles"], &roles)
	if roles.Default == "" {
		roles.Default = "P"
	}
	asked := &[]string{}
	return func(b tag.BlockInfo) tag.BlockRole {
		key := fmt.Sprintf("%d:%d", b.PageIndex, b.BlockIndex)
		*asked = append(*asked, key)
		spec := roles.Default
		if v, ok := roles.Blocks[key]; ok {
			spec = v
		}
		return parseRole(spec)
	}, asked
}

func parseRole(spec string) tag.BlockRole {
	switch {
	case spec == "NULL" || spec == "ARTIFACT" || spec == "DEFAULT":
		return tag.BlockArtifact()
	case len(spec) > 7 && spec[:7] == "FIGURE:":
		return tag.BlockFigure(spec[7:])
	case len(spec) == 2 && spec[0] == 'H' && spec[1] >= '0' && spec[1] <= '9':
		return tag.BlockHeading(int(spec[1] - '0'))
	}
	switch spec {
	case "P":
		return tag.BlockParagraph()
	case "LI":
		return tag.BlockListItem()
	case "TABLE":
		return tag.BlockTable()
	case "TABLE+":
		return tag.BlockTableContinued()
	}
	return tag.BlockArtifact()
}

func (s *tagScript) tagOptions(step map[string]json.RawMessage) []tag.Option {
	var o map[string]json.RawMessage
	json.Unmarshal(step["options"], &o)
	var opts []tag.Option
	if hasKey(o, "title") {
		opts = append(opts, tag.WithTitle(argString(o, "title")))
	}
	if hasKey(o, "language") {
		opts = append(opts, tag.WithLanguage(argString(o, "language")))
	}
	if hasKey(o, "split_list_blocks") {
		opts = append(opts, tag.WithSplitListBlocks(flag(o, "split_list_blocks", true)))
	}
	if hasKey(o, "split_list_labels") {
		opts = append(opts, tag.WithSplitListLabels(flag(o, "split_list_labels", true)))
	}
	if hasKey(o, "tag_links") {
		opts = append(opts, tag.WithLinks(flag(o, "tag_links", true)))
	}
	if hasKey(o, "tag_annotations") {
		opts = append(opts, tag.WithAnnotations(flag(o, "tag_annotations", true)))
	}
	if hasKey(o, "keep_headers_and_footers") {
		if flag(o, "keep_headers_and_footers", false) {
			opts = append(opts, tag.WithKeepHeadersAndFooters())
		}
	}
	if hasKey(o, "table_header_rows") {
		opts = append(opts, tag.WithTableHeaderRows(int(argInt(o, "table_header_rows", 1))))
	}
	if hasKey(o, "table_header_columns") {
		opts = append(opts, tag.WithTableHeaderColumns(int(argInt(o, "table_header_columns", 0))))
	}
	if hasKey(o, "header_row_scope") {
		opts = append(opts, tag.WithHeaderRowScope(scopeOf(argString(o, "header_row_scope"))))
	}
	if hasKey(o, "header_column_scope") {
		opts = append(opts, tag.WithHeaderColumnScope(scopeOf(argString(o, "header_column_scope"))))
	}
	var figs []struct {
		Page int             `json:"page"`
		Rect json.RawMessage `json:"rect"`
		Alt  string          `json:"alt"`
	}
	json.Unmarshal(o["figures"], &figs)
	for _, f := range figs {
		r, _ := annotRect(f.Rect)
		opts = append(opts, tag.WithFigure(f.Page, r, f.Alt))
	}
	var labels []string
	if hasKey(o, "is_list_label") {
		json.Unmarshal(o["is_list_label"], &labels)
		set := map[string]bool{}
		for _, l := range labels {
			set[l] = true
		}
		opts = append(opts, tag.WithListLabel(func(w string) bool {
			s.labels = append(s.labels, w)
			return set[w]
		}))
	}
	return opts
}

type customRule struct {
	Role  string `json:"role"`
	Block string `json:"block"`
	Set   struct {
		Alt        *string `json:"alt"`
		ActualText *string `json:"actual_text"`
		Lang       *string `json:"lang"`
		Scope      *string `json:"scope"`
		RowSpan    *int    `json:"row_span"`
		ColSpan    *int    `json:"col_span"`
	} `json:"set"`
	hasRole, hasBlock bool
}

func (s *tagScript) customizer(step map[string]json.RawMessage, calls *[]string) func(*tag.Element, *tag.BlockInfo) {
	var o map[string]json.RawMessage
	json.Unmarshal(step["options"], &o)
	raw, ok := o["customize"]
	if !ok {
		return nil
	}
	var rules []map[string]json.RawMessage
	json.Unmarshal(raw, &rules)
	var parsed []customRule
	for _, r := range rules {
		var c customRule
		b, _ := json.Marshal(r)
		json.Unmarshal(b, &c)
		_, c.hasRole = r["role"]
		_, c.hasBlock = r["block"]
		parsed = append(parsed, c)
	}
	return func(e *tag.Element, b *tag.BlockInfo) {
		key := ""
		if b == nil {
			*calls = append(*calls, e.Role.String()+"@-")
		} else {
			key = fmt.Sprintf("%d:%d", b.PageIndex, b.BlockIndex)
			*calls = append(*calls, e.Role.String()+"@"+key)
		}
		for _, r := range parsed {
			if r.hasRole && r.Role != e.Role.String() {
				continue
			}
			if r.hasBlock && (b == nil || r.Block != key) {
				continue
			}
			if r.Set.Alt != nil {
				e.Alt = *r.Set.Alt
			}
			if r.Set.ActualText != nil {
				e.ActualText = *r.Set.ActualText
			}
			if r.Set.Lang != nil {
				e.Lang = *r.Set.Lang
			}
			if r.Set.Scope != nil {
				e.Scope = scopeOf(*r.Set.Scope)
			}
			if r.Set.RowSpan != nil {
				e.RowSpan = *r.Set.RowSpan
			}
			if r.Set.ColSpan != nil {
				e.ColSpan = *r.Set.ColSpan
			}
		}
	}
}

func (s *tagScript) artifactGraphics(ans map[string]any) error {
	r, err := tag.ArtifactGraphics(s.doc)
	if err != nil {
		return err
	}
	ans["wrapped"], ans["streams_changed"] = r.Wrapped, r.StreamsChanged
	ans["untagged_text_operators"], ans["forms_left"] = r.UntaggedTextOperators, r.FormsLeft
	pages := []any{}
	for _, p := range r.Pages {
		pages = append(pages, map[string]any{"page_index": p.PageIndex, "wrapped": p.Wrapped,
			"untagged_text_operators": p.UntaggedTextOperators, "forms_left": p.FormsLeft})
	}
	ans["pages"] = pages
	ans["warnings"] = strs(r.Warnings)
	return nil
}

func (s *tagScript) overlayText(step map[string]json.RawMessage) error {
	pc, err := s.doc.BeginContent(int(argInt(step, "page", 0)), onepdf.PlaceOver)
	if err != nil {
		return err
	}
	sf, err := onepdf.ParseStandardFont(strOr(step, "font", "Helvetica"))
	if err != nil {
		return err
	}
	f, err := s.doc.AddStandardFont(sf)
	if err != nil {
		return err
	}
	art := flag(step, "artifact", false)
	if art {
		pc.BeginArtifact(onepdf.ArtifactLayout, onepdf.ArtifactSubtypeNone, nil)
	}
	pc.SetFont(f, 12)
	var x, y float64
	json.Unmarshal(step["x"], &x)
	json.Unmarshal(step["y"], &y)
	pc.DrawText(argString(step, "text"), x, y)
	if art {
		pc.EndMarkedContent()
	}
	return pc.Commit()
}
