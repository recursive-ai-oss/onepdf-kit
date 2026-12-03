package main

import (
	"bytes"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"os"

	"recursiveai.org/go/onepdf"
	"recursiveai.org/go/onepdf/fonts"
)

func init() {
	register(&operation{name: "pdfa_convert", run: opPDFAConvert})
}

func convertOptions(o map[string]json.RawMessage) []onepdf.ConvertOption {
	var out []onepdf.ConvertOption
	var part int
	var conf string
	json.Unmarshal(o["part"], &part)
	json.Unmarshal(o["conformance"], &conf)
	lvl := onepdf.PDFAConformanceB
	switch conf {
	case "U":
		lvl = onepdf.PDFAConformanceU
	case "A":
		lvl = onepdf.PDFAConformanceA
	}
	out = append(out, onepdf.WithConvertTo(onepdf.PDFAPart(part), lvl))
	var b bool
	if json.Unmarshal(o["substitute_fonts"], &b) == nil && o["substitute_fonts"] != nil {
		out = append(out, onepdf.WithConvertSubstituteFonts(b))
	}
	if json.Unmarshal(o["unknown_fonts"], &b) == nil && o["unknown_fonts"] != nil {
		out = append(out, onepdf.WithConvertUnknownFonts(b))
	}
	if json.Unmarshal(o["remove_forbidden"], &b) == nil && o["remove_forbidden"] != nil {
		out = append(out, onepdf.WithConvertRemoveForbidden(b))
	}
	var s string
	if json.Unmarshal(o["document_id"], &s) == nil && s != "" {
		if id, err := hex.DecodeString(s); err == nil {
			out = append(out, onepdf.WithConvertDocumentID(id))
		}
	}
	if json.Unmarshal(o["language"], &s) == nil && s != "" {
		out = append(out, onepdf.WithConvertLanguage(s))
	}
	if json.Unmarshal(o["password"], &s) == nil && o["password"] != nil {
		out = append(out, onepdf.WithConvertPassword(s))
	}
	if json.Unmarshal(o["provider"], &s) == nil && s == "package" {
		out = append(out, onepdf.WithConvertFontProvider(fonts.Provider()))
	}
	return out
}

func opPDFAConvert(c *call) result {
	var o map[string]json.RawMessage
	json.Unmarshal(c.req.Args["options"], &o)
	opts := convertOptions(o)
	var via, dprov string
	json.Unmarshal(c.req.Args["via"], &via)
	json.Unmarshal(c.req.Args["document_provider"], &dprov)
	if via == "" {
		via = "stream"
	}
	var editing = true
	json.Unmarshal(c.req.Args["editing"], &editing)
	var pw string
	json.Unmarshal(o["password"], &pw)
	step := map[string]any{}
	var res *onepdf.PDFAConversion
	var err error
	var out []byte
	existingKept := true
	var buf bytes.Buffer
	openDoc := func(path string) (*onepdf.Document, error) {
		var oo []onepdf.Option
		if editing {
			oo = append(oo, onepdf.WithEditing())
		}
		if pw != "" {
			oo = append(oo, onepdf.WithPassword(pw))
		}
		var d *onepdf.Document
		var err error
		if path != "" {
			d, err = onepdf.OpenFile(path, oo...)
		} else {
			d, err = onepdf.OpenBytes(c.input, oo...)
		}
		if err == nil && dprov == "package" {
			d.SetFontProvider(fonts.Provider())
		}
		return d, err
	}
	switch via {
	case "stream":
		res, err = onepdf.ConvertPDFA(&buf, c.input, opts...)
		out = buf.Bytes()
	case "document":
		var d *onepdf.Document
		if d, err = openDoc(""); err == nil {
			defer d.Close()
			res, err = d.ConvertToPDFA(&buf, opts...)
			out = buf.Bytes()
		}
	case "path", "document_path":
		dir, derr := os.MkdirTemp("", "kitconv")
		if derr != nil {
			return result{"status": "crash", "detail": derr.Error()}
		}
		defer os.RemoveAll(dir)
		in, outp := dir+"/in.pdf", dir+"/out.pdf"
		os.WriteFile(in, c.input, 0o644)
		sentinel := []byte("existing output, not to be replaced")
		os.WriteFile(outp, sentinel, 0o644)
		if via == "path" {
			res, err = onepdf.ConvertPDFAFile(outp, in, opts...)
		} else {
			var d *onepdf.Document
			if d, err = openDoc(in); err == nil {
				defer d.Close()
				res, err = d.ConvertToPDFAFile(outp, opts...)
			}
		}
		now, _ := os.ReadFile(outp)
		existingKept = bytes.Equal(now, sentinel)
		if !existingKept {
			out = now
		}
		step["existing_output_kept"] = existingKept
	default:
		return unsupported("via " + via)
	}
	failures := []map[string]any{}
	outputs := []string{}
	written := len(out)
	if err != nil {
		var pe *onepdf.PDFAError
		if errors.As(err, &pe) {
			step["refused"] = true
			step["violations"] = violationsJSON(pe.Violations)
		}
		kind, _ := pdfaKind(err)
		msg := err.Error()
		if len(msg) > 300 {
			msg = msg[:300]
		}
		failures = append(failures, map[string]any{"step": 0, "kind": kind, "message": msg})
		if via == "stream" || via == "document" {
			written = buf.Len()
		}
	} else {
		changes := []map[string]any{}
		for _, ch := range res.Changes {
			changes = append(changes, map[string]any{"kind": ch.Kind.String(), "count": ch.Count, "description": ch.Description})
		}
		step["changes"] = changes
		w := res.Warnings
		if w == nil {
			w = []string{}
		}
		step["warnings"] = w
		step["profile"] = res.Profile
		outputs = append(outputs, base64.StdEncoding.EncodeToString(out))
	}
	step["bytes_written"] = written
	return result{"steps": []any{step}, "outputs": outputs, "failures": failures}
}
