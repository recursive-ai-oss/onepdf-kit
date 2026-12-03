package main

import (
	"bytes"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"

	"recursiveai.org/go/onepdf"
	"recursiveai.org/go/onepdf/fonts"
)

func init() {
	register(&operation{name: "pdfa_work", run: opPDFAWork})
}

// pdfaOptions reads the options of a step (docs/suite-pdfa.md).
func pdfaOptions(step map[string]json.RawMessage) []onepdf.PDFAOption {
	var o struct {
		Part         int    `json:"part"`
		Conformance  string `json:"conformance"`
		LibraryFonts *bool  `json:"library_fonts"`
		Substitute   bool   `json:"substitute_fonts"`
		Language     string `json:"language"`
	}
	json.Unmarshal(step["options"], &o)
	opts := []onepdf.PDFAOption{onepdf.WithPDFAPart(onepdf.PDFAPart(o.Part)), onepdf.WithPDFALanguage(o.Language)}
	if o.Substitute {
		opts = append(opts, onepdf.WithPDFASubstituteFonts())
	}
	switch o.Conformance {
	case "U":
		opts = append(opts, onepdf.WithPDFAConformance(onepdf.PDFAConformanceU))
	case "A":
		opts = append(opts, onepdf.WithPDFAConformance(onepdf.PDFAConformanceA))
	}
	if o.LibraryFonts != nil && !*o.LibraryFonts {
		opts = append(opts, onepdf.WithPDFALibraryFonts(false))
	}
	return opts
}

func violationsJSON(vs []onepdf.PDFAViolation) []map[string]any {
	out := []map[string]any{}
	for _, v := range vs {
		out = append(out, map[string]any{"clause": v.Clause, "message": v.Message, "object": v.Object, "page": v.Page})
	}
	return out
}

// pdfaKind maps an error to the kit's failure kinds; ok is false for a defect.
func pdfaKind(err error) (string, bool) {
	var pe *onepdf.PDFAError
	switch {
	case errors.As(err, &pe):
		return "pdfa", true
	case errors.Is(err, onepdf.ErrArgument):
		return "argument", true
	case errors.Is(err, onepdf.ErrNotEditable), errors.Is(err, onepdf.ErrBuilderState), errors.Is(err, onepdf.ErrNoFontProvider):
		return "state", true
	case errors.Is(err, onepdf.ErrLimit):
		return "limit", true
	case errors.Is(err, onepdf.ErrPassword):
		return "password", true
	case errors.Is(err, onepdf.ErrEncryption):
		return "encryption", true
	case errors.Is(err, onepdf.ErrFormat):
		return "format", true
	case errors.Is(err, onepdf.ErrUnsupported):
		return "unsupported", true
	}
	return "other", true
}

func opPDFAWork(c *call) result {
	var open struct {
		Editing  *bool  `json:"editing"`
		Password string `json:"password"`
	}
	json.Unmarshal(c.req.Args["open"], &open)
	var create bool
	json.Unmarshal(c.req.Args["create"], &create)
	var doc *onepdf.Document
	var err error
	if create {
		doc, err = onepdf.New()
	} else {
		var opts []onepdf.Option
		if open.Editing == nil || *open.Editing {
			opts = append(opts, onepdf.WithEditing())
		}
		if open.Password != "" {
			opts = append(opts, onepdf.WithPassword(open.Password))
		}
		doc, err = onepdf.OpenBytes(c.input, opts...)
	}
	if err != nil {
		return fromError(err)
	}
	var prov string
	json.Unmarshal(c.req.Args["provider"], &prov)
	if prov == "package" {
		doc.SetFontProvider(fonts.Provider())
	}
	var steps []map[string]json.RawMessage
	json.Unmarshal(c.req.Args["steps"], &steps)
	failures := []map[string]any{}
	outputs := []string{}
	var reports []any
	for i, step := range steps {
		rep := map[string]any{}
		var act string
		json.Unmarshal(step["do"], &act)
		rep["do"] = act
		err := pdfaStep(c, doc, act, step, rep, &outputs)
		if err != nil {
			var un errUnsupportedStep
			if errors.As(err, &un) {
				return unsupported(un.Error())
			}
			var pe *onepdf.PDFAError
			if errors.As(err, &pe) {
				rep["refused"] = true
				rep["violations"] = violationsJSON(pe.Violations)
			}
			kind, _ := pdfaKind(err)
			msg := err.Error()
			if len(msg) > 300 {
				msg = msg[:300]
			}
			failures = append(failures, map[string]any{"step": i, "kind": kind, "message": msg})
		}
		reports = append(reports, rep)
	}
	return result{"steps": reports, "outputs": outputs, "failures": failures}
}

func pdfaFloat(m map[string]json.RawMessage, k string) float64 {
	var f float64
	json.Unmarshal(m[k], &f)
	return f
}

func pdfaStr(m map[string]json.RawMessage, k string) string {
	var s string
	json.Unmarshal(m[k], &s)
	return s
}

func pdfaStep(c *call, doc *onepdf.Document, act string, step map[string]json.RawMessage, rep map[string]any, outputs *[]string) error {
	switch act {
	case "set_info":
		return doc.SetInfo(pdfaStr(step, "key"), pdfaStr(step, "value"))
	case "blank_page":
		return doc.InsertBlankPage(0, pdfaFloat(step, "width"), pdfaFloat(step, "height"))
	case "std_text", "font_text":
		var f onepdf.CreatedFont
		var err error
		if act == "std_text" {
			var sf onepdf.StandardFont
			if sf, err = onepdf.ParseStandardFont(pdfaStr(step, "font")); err == nil {
				f, err = doc.AddStandardFont(sf)
			}
		} else {
			data, derr := base64.StdEncoding.DecodeString(c.req.Inputs[pdfaStr(step, "file")])
			if derr != nil {
				return fmt.Errorf("%w: input file", onepdf.ErrArgument)
			}
			var ff *onepdf.FontFile
			if ff, err = onepdf.OpenFontFile(data, 0); err == nil {
				f, err = doc.AddFont(ff)
			}
		}
		if err != nil {
			return err
		}
		pc, err := doc.BeginContent(0, onepdf.PlaceOver)
		if err != nil {
			return err
		}
		pc.SetFont(f, pdfaFloat(step, "size"))
		pc.DrawText(pdfaStr(step, "text"), pdfaFloat(step, "x"), pdfaFloat(step, "y"))
		if err := pc.Commit(); err != nil {
			pc.Close()
			return err
		}
		pc.Close()
		return nil
	case "check":
		rep["violations"] = violationsJSON(doc.CheckPDFA(pdfaOptions(step)...))
	case "prepare":
		vs, err := doc.PreparePDFA(pdfaOptions(step)...)
		if err != nil {
			return err
		}
		rep["violations"] = violationsJSON(vs)
	case "name":
		rep["name"] = onepdf.PDFAName(pdfaOptions(step)...)
	case "xmp":
		x := doc.XMP()
		rep["present"] = x != nil
		if x != nil {
			rep["well_formed"] = x.WellFormed
			if x.PDFAPart != 0 {
				rep["part"] = x.PDFAPart
			}
			if x.PDFAConformance != "" {
				rep["conformance"] = x.PDFAConformance
			}
			if x.Title != "" {
				rep["title"] = x.Title
			}
		}
	case "save":
		var so []onepdf.SaveOption
		var off bool
		if raw, ok := step["pdfa"]; ok && string(raw) == "false" {
			off = true
		}
		if !off {
			so = append(so, onepdf.WithPDFA(pdfaOptions(step)...))
		}
		if raw, ok := step["pdfua"]; ok && string(raw) == "true" {
			so = append(so, onepdf.WithPDFUA(onepdf.WithPDFUAPart(onepdf.PDFUA1)))
		}
		switch pdfaStr(step, "encryption") {
		case "remove":
			so = append(so, onepdf.WithoutEncryption())
		case "set":
			so = append(so, onepdf.WithEncryption(onepdf.CipherAES128, "user", "owner"))
		}
		if id := pdfaStr(step, "document_id"); id != "" {
			b, err := hex.DecodeString(id)
			if err != nil {
				return fmt.Errorf("%w: document_id", onepdf.ErrArgument)
			}
			so = append(so, onepdf.WithDocumentID(b))
		}
		var buf bytes.Buffer
		var err error
		if raw, ok := step["incremental"]; ok && string(raw) == "true" {
			err = doc.SaveIncremental(&buf, so...)
		} else {
			err = doc.Save(&buf, so...)
		}
		if err != nil {
			return err
		}
		*outputs = append(*outputs, base64.StdEncoding.EncodeToString(buf.Bytes()))
		rep["output"] = len(*outputs) - 1
	default:
		return errUnsupportedStep(act)
	}
	return nil
}
