package main

import (
	"bytes"
	"context"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"os"
	"path/filepath"

	"recursiveai.org/go/onepdf"
	"recursiveai.org/go/onepdf/fonts"
	"recursiveai.org/go/onepdf/pdfa"
)

func init() {
	register(&operation{name: "pdfa_convert", run: opPDFAConvert})
}

func convertOptions(o map[string]json.RawMessage) []pdfa.Option {
	var out []pdfa.Option
	var part int
	var conf string
	json.Unmarshal(o["part"], &part)
	json.Unmarshal(o["conformance"], &conf)
	lvl := pdfa.ConformanceB
	switch conf {
	case "U":
		lvl = pdfa.ConformanceU
	case "A":
		lvl = pdfa.ConformanceA
	}
	out = append(out, pdfa.WithPart(pdfa.Part(part)), pdfa.WithConformance(lvl))
	var b bool
	if json.Unmarshal(o["substitute_fonts"], &b) == nil && o["substitute_fonts"] != nil {
		out = append(out, pdfa.WithSubstituteFonts(b))
	}
	if json.Unmarshal(o["unknown_fonts"], &b) == nil && o["unknown_fonts"] != nil {
		out = append(out, pdfa.WithUnknownFonts(b))
	}
	if json.Unmarshal(o["remove_forbidden"], &b) == nil && o["remove_forbidden"] != nil {
		out = append(out, pdfa.WithRemoveForbidden(b))
	}
	var s string
	if json.Unmarshal(o["document_id"], &s) == nil && s != "" {
		if id, err := hex.DecodeString(s); err == nil {
			out = append(out, pdfa.WithDocumentID(id))
		}
	}
	if json.Unmarshal(o["language"], &s) == nil && s != "" {
		out = append(out, pdfa.WithLanguage(s))
	}
	if json.Unmarshal(o["password"], &s) == nil && o["password"] != nil {
		out = append(out, pdfa.WithPassword(s))
	}
	if json.Unmarshal(o["provider"], &s) == nil && s == "package" {
		out = append(out, pdfa.WithFontProvider(fonts.Provider()))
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
	var res *pdfa.Conversion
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
		res, err = pdfa.Convert(context.Background(), &buf, bytes.NewReader(c.input), int64(len(c.input)), opts...)
		out = buf.Bytes()
	case "document":
		var d *onepdf.Document
		if d, err = openDoc(""); err == nil {
			defer d.Close()
			res, err = pdfa.ConvertDocument(context.Background(), d, &buf, opts...)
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
			res, err = pdfa.ConvertFile(context.Background(), outp, in, opts...)
		} else {
			var d *onepdf.Document
			if d, err = openDoc(in); err == nil {
				defer d.Close()
				res, err = convertDocumentToFile(d, outp, opts...)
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
		var pe *pdfa.Error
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

// convertDocumentToFile converts an open document into the file at path through a temporary file beside it,
// moved into place only when the conversion succeeded, as pdfa.ConvertFile does for a path.
func convertDocumentToFile(d *onepdf.Document, path string, opts ...pdfa.Option) (*pdfa.Conversion, error) {
	tmp, err := os.CreateTemp(filepath.Dir(path), ".pdfa-*")
	if err != nil {
		return nil, err
	}
	name := tmp.Name()
	res, err := pdfa.ConvertDocument(context.Background(), d, tmp, opts...)
	if cerr := tmp.Close(); err == nil {
		err = cerr
	}
	if err == nil {
		err = os.Rename(name, path)
	}
	if err != nil {
		os.Remove(name)
		return nil, err
	}
	return res, nil
}
