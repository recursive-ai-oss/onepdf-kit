package main

import (
	"bytes"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"

	"recursiveai.org/go/onepdf"
)

func init() {
	register(&operation{name: "form_edit", run: opFormEdit})
}

// formStep is one step of a form_edit request (docs/suite-forms.md).
type formStep struct {
	Do      string   `json:"do"`
	Field   string   `json:"field"`
	Value   *string  `json:"value"`
	Values  []string `json:"values"`
	Checked bool     `json:"checked"`
	Via     string   `json:"via"`
	Name    string   `json:"name"`
	Options struct {
		Generate *bool    `json:"generate_appearances"`
		Override bool     `json:"override_read_only"`
		Truncate bool     `json:"truncate"`
		Vis      string   `json:"visibility"`
		Fields   *bool    `json:"fields"`
		Names    []string `json:"field_names"`
		Markup   bool     `json:"include_markup"`
	} `json:"options"`
	Background json.RawMessage `json:"background"`
	BorderCol  json.RawMessage `json:"border_color"`
	TextColor  json.RawMessage `json:"text_color"`
	FontSize   *float64        `json:"font_size"`
}

func (s *formStep) fillOptions() []onepdf.FillOption {
	var o []onepdf.FillOption
	if s.Options.Generate != nil && !*s.Options.Generate {
		o = append(o, onepdf.WithFillAppearances(false))
	}
	if s.Options.Override {
		o = append(o, onepdf.WithFillOverrideReadOnly())
	}
	if s.Options.Truncate {
		o = append(o, onepdf.WithFillTruncate())
	}
	return o
}

func formColor(raw json.RawMessage) (*onepdf.FieldColor, error) {
	if len(raw) == 0 || string(raw) == "null" {
		return nil, nil
	}
	var t string
	if json.Unmarshal(raw, &t) == nil {
		if t == "transparent" {
			c := onepdf.FieldTransparent()
			return &c, nil
		}
		return nil, fmt.Errorf("%w: colour %q", onepdf.ErrArgument, t)
	}
	var m struct {
		Gray *float64  `json:"gray"`
		RGB  []float64 `json:"rgb"`
		CMYK []float64 `json:"cmyk"`
	}
	if err := json.Unmarshal(raw, &m); err != nil {
		return nil, err
	}
	var c onepdf.FieldColor
	switch {
	case m.Gray != nil:
		c = onepdf.FieldGray(*m.Gray)
	case len(m.RGB) == 3:
		c = onepdf.FieldRGB(m.RGB[0], m.RGB[1], m.RGB[2])
	case len(m.CMYK) == 4:
		c = onepdf.FieldCMYK(m.CMYK[0], m.CMYK[1], m.CMYK[2], m.CMYK[3])
	default:
		return nil, fmt.Errorf("%w: colour %s", onepdf.ErrArgument, raw)
	}
	return &c, nil
}

// formErrorAnswer names the failure the way the kit's cases do.
func formErrorAnswer(err error) map[string]any {
	e := map[string]any{"message": err.Error()}
	var fe *onepdf.FormError
	switch {
	case errors.As(err, &fe):
		e["type"], e["reason"], e["field"] = "PdfFormValueException", fe.Reason.String(), fe.Field
	case errors.Is(err, onepdf.ErrNotEditable), errors.Is(err, onepdf.ErrBuilderState):
		e["type"] = "InvalidOperationException"
	case errors.Is(err, onepdf.ErrLimit):
		e["type"] = "PdfLimitException"
	case errors.Is(err, onepdf.ErrArgument):
		e["type"] = "ArgumentOutOfRangeException"
	default:
		e["type"] = "Exception"
	}
	return e
}

func opFormEdit(c *call) result {
	var open struct {
		AllowEditing *bool  `json:"allow_editing"`
		Password     string `json:"password"`
	}
	json.Unmarshal(c.req.Args["open"], &open)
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
	var raws []json.RawMessage
	json.Unmarshal(c.req.Args["steps"], &raws)
	steps := []any{}
	for _, raw := range raws {
		var st formStep
		if err := json.Unmarshal(raw, &st); err != nil {
			return result{"status": "crash", "detail": "step: " + err.Error()}
		}
		ans := map[string]any{"do": st.Do}
		if err := runFormStep(doc, &st, ans); err != nil {
			var un errUnsupportedStep
			if errors.As(err, &un) {
				return unsupported(un.Error())
			}
			ans["error"] = formErrorAnswer(err)
		}
		steps = append(steps, ans)
	}
	res := result{"steps": steps}
	var save struct {
		Mode       string `json:"mode"`
		DocumentID string `json:"document_id"`
	}
	json.Unmarshal(c.req.Args["save"], &save)
	if save.Mode == "none" {
		return res
	}
	var so []onepdf.SaveOption
	if save.DocumentID != "" {
		id, err := hex.DecodeString(save.DocumentID)
		if err != nil {
			return result{"status": "crash", "detail": "document_id: " + err.Error()}
		}
		so = append(so, onepdf.WithDocumentID(id))
	}
	var buf bytes.Buffer
	if save.Mode == "incremental" {
		err = doc.SaveIncremental(&buf, so...)
	} else {
		err = doc.Save(&buf, so...)
	}
	if err != nil {
		res["save_error"] = map[string]any{"error": formErrorAnswer(err)}
		return res
	}
	res["output"] = base64.StdEncoding.EncodeToString(buf.Bytes())
	return res
}

func runFormStep(doc *onepdf.Document, st *formStep, ans map[string]any) error {
	fo := st.fillOptions()
	form := doc.Form()
	needForm := func() error {
		if form == nil {
			return fmt.Errorf("%w: the document has no form", onepdf.ErrNotEditable)
		}
		return nil
	}
	if st.Do != "flatten" {
		if err := needForm(); err != nil {
			return err
		}
	}
	var field *onepdf.Field
	if st.Via == "field" && form != nil {
		field = form.Find(st.Field)
	}
	switch st.Do {
	case "set_value":
		switch {
		case field != nil && st.Value != nil:
			return field.SetValue(*st.Value, fo...)
		case field != nil:
			return field.Clear(fo...)
		case st.Value != nil:
			return form.SetValue(st.Field, *st.Value, fo...)
		}
		return form.Clear(st.Field, fo...)
	case "set_checked":
		if field != nil {
			return field.SetChecked(st.Checked, fo...)
		}
		return form.SetChecked(st.Field, st.Checked, fo...)
	case "set_values":
		if field != nil {
			return field.SetValues(st.Values, fo...)
		}
		return form.SetValues(st.Field, st.Values, fo...)
	case "reset":
		if st.Field == "" {
			n, err := form.ResetAll(fo...)
			ans["count"] = n
			return err
		}
		return form.Reset(st.Field, fo...)
	case "rename":
		if field != nil {
			return field.Rename(st.Name)
		}
		return form.RenameField(st.Field, st.Name)
	case "appearance":
		var style onepdf.FieldStyle
		var err error
		if style.Background, err = formColor(st.Background); err != nil {
			return err
		}
		if style.BorderColor, err = formColor(st.BorderCol); err != nil {
			return err
		}
		if style.TextColor, err = formColor(st.TextColor); err != nil {
			return err
		}
		style.FontSize = st.FontSize
		var n int
		if field != nil {
			n, err = field.SetAppearance(style)
		} else {
			n, err = form.SetFieldAppearance(st.Field, style)
		}
		ans["count"] = n
		return err
	case "generate_missing":
		n, err := form.GenerateMissingAppearances()
		ans["count"] = n
		return err
	case "flatten":
		var fopts []onepdf.FlattenOption
		switch st.Options.Vis {
		case "print":
			fopts = append(fopts, onepdf.WithFlattenVisibility(onepdf.AnnotationsPrint))
		case "none":
			fopts = append(fopts, onepdf.WithFlattenVisibility(onepdf.AnnotationsNone))
		}
		if st.Options.Fields != nil {
			fopts = append(fopts, onepdf.WithFlattenFields(*st.Options.Fields))
		}
		if st.Options.Names != nil {
			fopts = append(fopts, onepdf.WithFlattenFieldNames(st.Options.Names...))
		}
		if st.Options.Markup {
			fopts = append(fopts, onepdf.WithFlattenMarkup())
		}
		if st.Options.Generate != nil {
			fopts = append(fopts, onepdf.WithFlattenGeneratedAppearances(*st.Options.Generate))
		}
		r, err := doc.Flatten(fopts...)
		if err != nil {
			return err
		}
		ans["result"] = map[string]any{"drawn": r.Drawn, "removed": r.Removed, "fields_removed": r.FieldsRemoved,
			"signed_kept": r.SignedKept, "form_removed": r.FormRemoved}
	case "properties":
		f := form.Find(st.Field)
		if f == nil {
			return fmt.Errorf("%w: no field %s", onepdf.ErrArgument, st.Field)
		}
		ans["kind"] = formKindName(f.Kind())
		if v, ok := f.Value(); ok {
			ans["value"] = v
		}
		vals := f.Values()
		if vals == nil {
			vals = []string{}
		}
		ans["values"] = vals
		if n, ok := f.MaxLength(); ok {
			ans["max_length"] = n
		}
		ans["read_only"], ans["signed"], ans["need_appearances"] = f.IsReadOnly(), f.IsSigned(), form.NeedAppearances()
	default:
		return errUnsupportedStep(st.Do)
	}
	return nil
}

func formKindName(k onepdf.FieldKind) string {
	switch k {
	case onepdf.FieldText:
		return "Text"
	case onepdf.FieldCheckBox:
		return "CheckBox"
	case onepdf.FieldRadioButton:
		return "RadioButton"
	case onepdf.FieldPushButton:
		return "PushButton"
	case onepdf.FieldComboBox:
		return "ComboBox"
	case onepdf.FieldListBox:
		return "ListBox"
	case onepdf.FieldSignature:
		return "Signature"
	}
	return "Unknown"
}
