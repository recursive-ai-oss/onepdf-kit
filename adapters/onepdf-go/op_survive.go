package main

import (
	"runtime/debug"
	"time"

	"recursiveai.org/go/onepdf"
	"recursiveai.org/go/onepdf/device/displaylist"
	"recursiveai.org/go/onepdf/sign"
	"recursiveai.org/go/onepdf/tag"
	"recursiveai.org/go/onepdf/text"
)

func init() {
	register(&operation{name: "survive", run: opSurvive})
}

// surviveNodeCap bounds every walk over data the library returns as a graph.
const surviveNodeCap = 200000

// opSurvive runs the whole read path the library offers (docs/suite-safety.md) and answers with counts.
// A refusal to open is the answer `error`; a failing step is counted by category and the walk goes on.
// A panic is not recovered: it is the library's defect and ends the request as a crash.
func opSurvive(c *call) result {
	// The kit bounds the process at 1 GiB; a soft limit makes the collector
	// work harder near it instead of letting the heap double, as a service
	// under a memory cap would be configured. It never fails an allocation.
	debug.SetMemoryLimit(640 << 20)
	var opts []onepdf.Option
	if pw := argString(c.req.Args, "password"); pw != "" {
		opts = append(opts, onepdf.WithPassword(pw))
	}
	doc, err := onepdf.OpenBytes(c.input, opts...)
	if err != nil {
		return fromError(err)
	}
	defer doc.Close()
	errs := map[string]int{}
	step := func(err error) {
		if err != nil {
			errs[errCategory(err)]++
		}
	}
	nodes, annots, textChars, items, fields, sigs := 0, 0, 0, 0, 0, 0
	node := func() bool { nodes++; return nodes <= surviveNodeCap }

	// Document-level views.
	if info := doc.Info(); info != nil {
		_ = info.Title
	}
	if x := doc.XMP(); x != nil {
		_ = x.Title
	}
	// Outline: explicit stack, node cap.
	stack := append([]*onepdf.OutlineItem(nil), doc.Outline()...)
	for len(stack) > 0 {
		it := stack[len(stack)-1]
		stack = stack[:len(stack)-1]
		if it == nil || !node() {
			continue
		}
		_ = it.Title
		stack = append(stack, it.Children...)
	}
	if pl := doc.PageLabels(); pl != nil {
		_ = pl.Ranges()
	}
	for name := range doc.NamedDestinations() {
		if !node() {
			break
		}
		_, _ = doc.NamedDestination(name)
	}
	for ef := range doc.Attachments() {
		if !node() {
			break
		}
		_ = ef.Name
	}
	_ = doc.Scripts()
	_ = doc.OptionalContentGroups()
	_ = doc.ViewerPreferences()
	if st := tag.Structure(doc); st != nil {
		for e := range st.Elements() {
			if !node() {
				break
			}
			_ = e.Type
		}
	}

	// Pages.
	pages := doc.PageCount()
	maxPages := int(argInt(c.req.Args, "max_pages", 100))
	run := 0
	maxMs := 0.0
	for i := 0; i < pages && i < maxPages; i++ {
		p, err := doc.Page(i)
		if err != nil {
			step(err)
			continue
		}
		run++
		start := time.Now()
		_ = p.MediaBox()
		_ = p.CropBox()
		_ = p.Rotate()
		_, _ = p.Label()
		an := p.Annotations()
		annots += len(an)
		_ = p.Links()
		pt, err := text.Page(p)
		step(err)
		if pt != nil {
			textChars += len(pt.Text())
		}
		rec := displaylist.NewRecorder()
		step(p.Interpret(rec))
		items += rec.List().Len()
		if ms := float64(time.Since(start).Microseconds()) / 1000; ms > maxMs {
			maxMs = ms
		}
	}

	// Form fields and signatures.
	if form := doc.Form(); form != nil {
		for f := range form.All() {
			if !node() {
				break
			}
			fields++
			_ = f.FullName
			_, _ = f.Value()
			_ = f.Values()
			_, _ = f.DefaultValue()
		}
	}
	rep, _ := sign.Verify(doc)
	if rep != nil {
		sigs = len(rep.Signatures)
	}
	ec := map[string]any{}
	for k, v := range errs {
		ec[k] = v
	}
	return result{"pages": pages, "pages_run": run, "text_chars": textChars, "display_items": items,
		"annotations": annots, "form_fields": fields, "signatures": sigs, "nodes": nodes,
		"max_page_ms": maxMs, "errors": ec}
}
