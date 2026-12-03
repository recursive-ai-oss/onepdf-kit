package main

import (
	"recursiveai.org/go/onepdf"
	"recursiveai.org/go/onepdf/device"
)

// The two steps that read or rewrite what pages show and what programs hold:
// matching the widths of embedded CFF programs and the .notdef text finders.

var fwModes = map[device.RenderMode]string{
	device.TextFill: "Fill", device.TextStroke: "Stroke", device.TextFillStroke: "FillStroke", device.TextInvisible: "Invisible",
	device.TextFillClip: "FillClip", device.TextStrokeClip: "StrokeClip", device.TextFillStrokeClip: "FillStrokeClip", device.TextClip: "Clip",
}

func fwNotdefRun(r onepdf.NotdefRun) map[string]any {
	return map[string]any{
		"page": r.Page, "font": r.FontName, "font_resource": r.FontResource, "codes": fwInts(r.Codes),
		"notdef_text": r.NotdefText, "source": r.Source.String(), "render_mode": fwModes[r.RenderMode],
		"visible": r.Visible, "oc_visible": r.OCVisible, "shown_codes": fwInts(r.ShownCodes), "text": r.Text, "groups": r.Groups,
	}
}

func (s *fwScript) stepNotdef(op string, st fwStep, r map[string]any) error {
	if op == "find_notdef" {
		runs, err := s.doc.FindNotdefText()
		if err != nil {
			return err
		}
		out := []any{}
		for _, run := range runs {
			out = append(out, fwNotdefRun(run))
		}
		r["runs"] = out
		return nil
	}
	o := st.object("options")
	var opts []onepdf.NotdefOption
	if o.str("scope") == "All" {
		opts = append(opts, onepdf.WithNotdefScope(onepdf.NotdefAll))
	}
	if o.boolean("dry_run", false) {
		opts = append(opts, onepdf.WithNotdefDryRun())
	}
	if o.has("include_only_font") || o.has("include_only_page") {
		font, page := o.str("include_only_font"), o.integer("include_only_page", -1)
		opts = append(opts, onepdf.WithNotdefInclude(func(run onepdf.NotdefRun) bool {
			return (font == "" || run.FontName == font) && (page < 0 || run.Page == page)
		}))
	}
	rep, err := s.doc.RemoveNotdefText(opts...)
	if err != nil {
		return err
	}
	r["glyphs_removed"], r["operators_changed"], r["streams_changed"] = rep.GlyphsRemoved, rep.OperatorsChanged, rep.StreamsChanged
	removed, kept := []any{}, []any{}
	for _, run := range rep.Removed {
		removed = append(removed, fwNotdefRun(run))
	}
	for _, k := range rep.Kept {
		kept = append(kept, map[string]any{"reason": k.Reason.String(), "font": k.Run.FontName, "page": k.Run.Page, "text": k.Run.Text})
	}
	r["removed"], r["kept"] = removed, kept
	return nil
}

func (s *fwScript) stepMatchWidths(st fwStep, r map[string]any) error {
	var opts []onepdf.WidthMatchOption
	if st.has("tolerance") {
		opts = append(opts, onepdf.WithWidthTolerance(st.number("tolerance", 0.01)))
	}
	rep, err := s.doc.MatchEmbeddedFontWidths(opts...)
	if err != nil {
		return err
	}
	r["fonts_rewritten"] = rep.FontsRewritten
	entries := []any{}
	for _, e := range rep.Entries {
		entries = append(entries, map[string]any{"outcome": e.Outcome.String(), "base_font": e.BaseFont, "note": e.Note, "width_changes": fwChanges(e.WidthChanges)})
	}
	r["entries"] = entries
	return nil
}
