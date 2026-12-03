package main

import (
	"bytes"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"time"

	"recursiveai.org/go/onepdf"
	"recursiveai.org/go/onepdf/device"
)

// annot_edit (docs/suite-annotate.md): open the document for editing, run a list of steps (write markup
// annotations, redact regions, apply /Redact annotations), save, and answer with each step's outcome and the
// saved bytes. Nothing is judged here.

func init() {
	register(&operation{name: "annot_edit", caps: []string{"annot_edit:decoder"}, run: opAnnotEdit})
}

// annotErrorType maps the library's errors to the type names the suite's cases use, which come from the
// shapes of the standard refusals: an argument, an operation the state forbids, a limit, a failed redaction.
func annotErrorType(err error) (string, bool) {
	switch {
	case errors.Is(err, onepdf.ErrRedaction):
		return "PdfRedactionException", true
	case errors.Is(err, onepdf.ErrNotEditable), errors.Is(err, onepdf.ErrBuilderState):
		return "InvalidOperationException", true
	case errors.Is(err, onepdf.ErrArgument):
		return "ArgumentException", true
	case errors.Is(err, onepdf.ErrLimit):
		return "PdfLimitException", true
	case errors.Is(err, onepdf.ErrFormat), errors.Is(err, onepdf.ErrPassword), errors.Is(err, onepdf.ErrEncryption):
		return "PdfFormatException", true
	}
	return "", false
}

func annotErrorAnswer(err error) (map[string]any, bool) {
	t, ok := annotErrorType(err)
	if !ok {
		return nil, false
	}
	e := map[string]any{"type": t, "message": err.Error()}
	var re *onepdf.RedactError
	if errors.As(err, &re) {
		e["page"] = re.Page
	}
	return e, true
}

func opAnnotEdit(c *call) result {
	args := c.req.Args
	var open struct {
		AllowEditing *bool  `json:"allow_editing"`
		Password     string `json:"password"`
	}
	json.Unmarshal(args["open"], &open)
	var opts []onepdf.Option
	if open.AllowEditing == nil || *open.AllowEditing {
		opts = append(opts, onepdf.WithEditing())
	}
	if open.Password != "" {
		opts = append(opts, onepdf.WithPassword(open.Password))
	}
	doc, err := onepdf.OpenBytes(c.input, opts...)
	if err != nil {
		return fromError(err)
	}
	defer doc.Close()
	var steps []map[string]json.RawMessage
	json.Unmarshal(args["steps"], &steps)
	answers := make([]any, 0, len(steps))
	for i, step := range steps {
		ans := map[string]any{}
		if err := annotStep(doc, step, ans); err != nil {
			var un errUnsupportedStep
			if errors.As(err, &un) {
				return unsupported(un.Error())
			}
			e, ok := annotErrorAnswer(err)
			if !ok {
				return result{"status": "crash", "detail": fmt.Sprintf("step %d: %v", i, err)}
			}
			ans["error"] = e
		}
		answers = append(answers, ans)
	}
	out := result{"steps": answers, "is_redacted": doc.IsRedacted()}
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
	var buf bytes.Buffer
	if save.Mode == "incremental" {
		err = doc.SaveIncremental(&buf, sopts...)
	} else {
		err = doc.Save(&buf, sopts...)
	}
	if err != nil {
		e, ok := annotErrorAnswer(err)
		if !ok {
			return result{"status": "crash", "detail": "save: " + err.Error()}
		}
		out["save_error"] = map[string]any{"error": e}
		return out
	}
	out["output"] = base64.StdEncoding.EncodeToString(buf.Bytes())
	return out
}

func annotNumbers(raw json.RawMessage) []float64 {
	var v []float64
	json.Unmarshal(raw, &v)
	return v
}

func annotRect(raw json.RawMessage) (onepdf.Rect, bool) {
	n := annotNumbers(raw)
	if len(n) != 4 {
		return onepdf.Rect{}, false
	}
	return onepdf.NewRect(n[0], n[1], n[2], n[3]), true
}

func annotStep(doc *onepdf.Document, step map[string]json.RawMessage, ans map[string]any) error {
	kind := argString(step, "do")
	ans["do"] = kind
	switch kind {
	case "add_markup":
		return annotAddMarkup(doc, step, ans)
	case "redact":
		var regions []struct {
			Page        int             `json:"page"`
			Rect        json.RawMessage `json:"rect"`
			FillColor   []float64       `json:"fill_color"`
			OverlayText string          `json:"overlay_text"`
		}
		json.Unmarshal(step["regions"], &regions)
		var rs []onepdf.RedactRegion
		for _, r := range regions {
			rect, _ := annotRect(r.Rect)
			rs = append(rs, onepdf.RedactRegion{Page: r.Page, Rect: rect, FillColor: r.FillColor, OverlayText: r.OverlayText})
		}
		res, err := doc.Redact(rs, annotRedactOptions(step)...)
		return annotResult(res, err, ans)
	case "apply_redact":
		res, err := doc.ApplyRedactAnnotations(annotRedactOptions(step)...)
		return annotResult(res, err, ans)
	}
	return errUnsupportedStep(kind)
}

func annotResult(r *onepdf.RedactResult, err error, ans map[string]any) error {
	if err != nil {
		return err
	}
	warnings := r.Warnings
	if warnings == nil {
		warnings = []string{}
	}
	ans["result"] = map[string]any{
		"glyphs_removed": r.GlyphsRemoved, "paths_removed": r.PathsRemoved, "images_blanked": r.ImagesBlanked,
		"images_removed": r.ImagesRemoved, "pages_processed": r.PagesProcessed,
		"redact_annotations_applied": r.RedactAnnotationsApplied, "annotations_removed": r.AnnotationsRemoved,
		"fields_cleared": r.FieldsCleared, "alternate_texts_removed": r.AlternateTextsRemoved,
		"metadata_cleared": r.MetadataCleared, "signatures_invalidated": r.SignaturesInvalidated,
		"warnings": warnings,
	}
	return nil
}

// annotKitRaw is the stand-in DCT decoder of the suite: three bytes (width, height, components), then the 8-bit samples.
func annotKitRaw(req *onepdf.ImageRequest) (*onepdf.DecodedImage, error) {
	b := req.Data
	if len(b) < 3 {
		return nil, errors.New("short")
	}
	w, h, c := int(b[0]), int(b[1]), int(b[2])
	if len(b) < 3+w*h*c {
		return nil, errors.New("short")
	}
	return &onepdf.DecodedImage{Width: w, Height: h, Components: c, BitsPerComponent: 8, Samples: b[3 : 3+w*h*c]}, nil
}

func annotRedactOptions(step map[string]json.RawMessage) []onepdf.RedactOption {
	var o struct {
		VectorMode     string `json:"vector_mode"`
		FullyContained bool   `json:"fully_contained"`
		Annotations    string `json:"annotations"`
		Overlay        *struct {
			Color     []float64 `json:"color"`
			TextColor []float64 `json:"text_color"`
			TextSize  float64   `json:"text_size"`
		} `json:"overlay"`
		MetadataTerms       []string `json:"metadata_terms"`
		RemoveEmbeddedFiles bool     `json:"remove_embedded_files"`
		RemoveJavaScript    bool     `json:"remove_javascript"`
		RemoveThumbnails    bool     `json:"remove_thumbnails"`
		Decoders            string   `json:"decoders"`
	}
	json.Unmarshal(step["options"], &o)
	var opts []onepdf.RedactOption
	if o.VectorMode == "clip_out" {
		opts = append(opts, onepdf.WithRedactClipOut())
	}
	if o.FullyContained {
		opts = append(opts, onepdf.WithRedactFullyContainedOnly())
	}
	if o.Annotations == "keep" {
		opts = append(opts, onepdf.WithRedactKeepAnnotations())
	}
	if o.Overlay != nil {
		opts = append(opts, onepdf.WithRedactOverlay(onepdf.RedactOverlay{Color: o.Overlay.Color, TextColor: o.Overlay.TextColor, TextSize: o.Overlay.TextSize}))
	}
	if len(o.MetadataTerms) > 0 {
		opts = append(opts, onepdf.WithRedactMetadataTerms(o.MetadataTerms...))
	}
	if o.RemoveEmbeddedFiles {
		opts = append(opts, onepdf.WithRedactRemoveEmbeddedFiles())
	}
	if o.RemoveJavaScript {
		opts = append(opts, onepdf.WithRedactRemoveJavaScript())
	}
	if o.RemoveThumbnails {
		opts = append(opts, onepdf.WithRedactRemoveThumbnails())
	}
	if o.Decoders == "kit_raw" {
		set := onepdf.NewImageDecoders()
		set.Register("DCTDecode", onepdf.ImageDecoderFunc(annotKitRaw))
		opts = append(opts, onepdf.WithRedactDecoders(set))
	}
	return opts
}

func annotAddMarkup(doc *onepdf.Document, step map[string]json.RawMessage, ans map[string]any) error {
	pageIndex := int(argInt(step, "page", 0))
	page, err := doc.Page(pageIndex)
	if err != nil {
		return err
	}
	var kind onepdf.MarkupKind
	switch k := argString(step, "kind"); k {
	case "", "highlight":
		kind = onepdf.MarkupHighlight
	case "strikeout":
		kind = onepdf.MarkupStrikeOut
	case "underline":
		kind = onepdf.MarkupUnderline
	case "squiggly":
		kind = onepdf.MarkupSquiggly
	case "caret":
		kind = onepdf.MarkupCaret
	default:
		return errUnsupportedStep("kind " + k)
	}
	var quads []onepdf.Quad
	var rawQuads []json.RawMessage
	json.Unmarshal(step["quads"], &rawQuads)
	for _, q := range rawQuads {
		var obj struct {
			Rect json.RawMessage `json:"rect"`
		}
		if json.Unmarshal(q, &obj) == nil && obj.Rect != nil {
			r, _ := annotRect(obj.Rect)
			quads = append(quads, onepdf.QuadFromRect(r))
			continue
		}
		n := annotNumbers(q)
		var quad onepdf.Quad
		for i := 0; i < 4 && 2*i+1 < len(n); i++ {
			quad[i] = device.Point{X: n[2*i], Y: n[2*i+1]}
		}
		quads = append(quads, quad)
	}
	var opts []onepdf.MarkupOption
	if c := annotNumbers(step["color"]); c != nil {
		opts = append(opts, onepdf.WithMarkupColor(c...))
	}
	if raw, ok := step["opacity"]; ok && string(raw) != "null" {
		var v float64
		json.Unmarshal(raw, &v)
		opts = append(opts, onepdf.WithMarkupOpacity(v))
	}
	for key, set := range map[string]func(string) onepdf.MarkupOption{
		"contents": onepdf.WithMarkupContents, "title": onepdf.WithMarkupTitle, "name": onepdf.WithMarkupName,
	} {
		if raw, ok := step[key]; ok && string(raw) != "null" {
			var s string
			json.Unmarshal(raw, &s)
			opts = append(opts, set(s))
		}
	}
	if s := argString(step, "modified"); s != "" {
		t, err := time.Parse(time.RFC3339, s)
		if err != nil {
			return fmt.Errorf("%w: modified date", onepdf.ErrArgument)
		}
		opts = append(opts, onepdf.WithMarkupModified(t))
	}
	if raw, ok := step["flags"]; ok && string(raw) != "null" {
		var f int
		json.Unmarshal(raw, &f)
		opts = append(opts, onepdf.WithMarkupFlags(f))
	}
	if r, ok := annotRect(step["rectangle"]); ok {
		opts = append(opts, onepdf.WithMarkupRect(r))
	}
	if n := annotNumbers(step["rect_diff"]); len(n) == 4 {
		opts = append(opts, onepdf.WithMarkupRectDiff(n[0], n[1], n[2], n[3]))
	}
	if raw, ok := step["popup"]; ok && string(raw) != "null" {
		var p struct {
			Rect json.RawMessage `json:"rect"`
			Open bool            `json:"open"`
		}
		json.Unmarshal(raw, &p)
		r, _ := annotRect(p.Rect)
		opts = append(opts, onepdf.WithMarkupPopup(r, p.Open))
	}
	if argString(step, "caret_symbol") == "paragraph" {
		opts = append(opts, onepdf.WithMarkupCaretParagraph())
	}
	a, err := page.AddMarkup(kind, quads, opts...)
	if err != nil {
		return err
	}
	ans["subtype"] = a.Subtype
	return nil
}
