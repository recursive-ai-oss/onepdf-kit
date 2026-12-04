package main

import (
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"

	"recursiveai.org/go/onepdf"
	"recursiveai.org/go/onepdf/pdfa"
	"recursiveai.org/go/onepdf/pdfua"
)

// The PDF/UA steps and saves of ua_work (docs/suite-pdfua.md) are rows of the tag_work table, so one engine
// serves tagging, structure editing and PDF/UA.

// uaError describes a refusal the way the suite reads it; the type names follow the families of refusal.
func uaError(err error) map[string]any {
	e := map[string]any{"message": truncate(err.Error(), 400)}
	var ue *pdfua.Error
	var pe *pdfa.Error
	switch {
	case errors.As(err, &pe):
		e["type"] = "PdfAException"
	case errors.As(err, &ue):
		e["type"] = "PdfUAException"
		e["violations"] = uaViolations(ue.Violations)
	case errors.Is(err, onepdf.ErrNotEditable), errors.Is(err, onepdf.ErrBuilderState):
		e["type"] = "InvalidOperationException"
	case errors.Is(err, onepdf.ErrArgument):
		e["type"] = "ArgumentException"
	default:
		e["type"] = fmt.Sprintf("%T", err)
	}
	return e
}

func truncate(s string, n int) string {
	if len(s) > n {
		return s[:n]
	}
	return s
}

func uaViolations(vs []pdfua.Violation) []any {
	out := make([]any, 0, len(vs))
	for _, v := range vs {
		out = append(out, map[string]any{"part": v.Part, "checkpoint": v.Checkpoint, "clause": v.Clause,
			"message": v.Message, "object_number": v.Object, "page_index": v.Page})
	}
	return out
}

func uaPart(n int) pdfua.Part {
	if n == 2 {
		return pdfua.Part2
	}
	return pdfua.Part1
}

// conformStep runs the steps that read or prepare conformance; ok is false for any other step.
func (s *tagScript) conformStep(kind string, st map[string]json.RawMessage, r map[string]any) (ok bool, err error) {
	switch kind {
	case "check_ua":
		part := pdfua.Part1
		if _, has := st["part"]; has {
			part = uaPart(int(argInt(st, "part", 1)))
		}
		r["violations"] = uaViolations(pdfua.Check(s.doc, part))
	case "prepare_ua":
		var o uaOptions
		json.Unmarshal(st["options"], &o)
		v, perr := pdfua.Prepare(s.doc, o.library()...)
		if perr != nil {
			return true, perr
		}
		r["violations"] = uaViolations(v)
	case "xmp":
		x := s.doc.XMP()
		r["present"] = x != nil
		if x != nil {
			if x.PDFUAPart > 0 {
				r["pdfua_part"] = x.PDFUAPart
			}
			if x.PDFUARevision > 0 {
				r["pdfua_revision"] = x.PDFUARevision
			}
			if x.PDFAPart > 0 {
				r["pdfa_part"] = x.PDFAPart
			}
			r["pdfa_conformance"] = x.PDFAConformance
			r["title"] = x.Title
			r["well_formed"] = x.WellFormed
		}
	default:
		return false, nil
	}
	return true, nil
}

// uaOptions is the options object of prepare_ua and of a PDF/UA save.
type uaOptions struct {
	Part                  int    `json:"part"`
	Language              string `json:"language"`
	EmbedLibraryFonts     *bool  `json:"embed_library_fonts"`
	EmbedSubstituteFonts  bool   `json:"embed_substitute_fonts"`
	RemoveInvisibleNotdef bool   `json:"remove_invisible_notdef"`
}

func (o uaOptions) library() []pdfua.Option {
	opts := []pdfua.Option{pdfua.WithPart(uaPart(o.Part)), pdfua.WithLanguage(o.Language)}
	if o.EmbedLibraryFonts != nil && !*o.EmbedLibraryFonts {
		opts = append(opts, pdfua.WithLibraryFonts(false))
	}
	if o.EmbedSubstituteFonts {
		opts = append(opts, pdfua.WithSubstituteFonts())
	}
	if o.RemoveInvisibleNotdef {
		opts = append(opts, pdfua.WithRemoveInvisibleNotdef())
	}
	return opts
}

// conformSaveOptions turns the save object of a request into library options. A PDF/A save is a library option
// beside PDF/UA; the third result stays for a request the library cannot express.
func conformSaveOptions(raw json.RawMessage, compressByDefault bool) (opts []onepdf.SaveOption, mode string, unsupported string, err error) {
	var sv struct {
		Mode       string `json:"mode"`
		DocumentID string `json:"document_id"`
		Options    struct {
			PDFUA         *uaOptions      `json:"pdfua"`
			PDFA          json.RawMessage `json:"pdfa"`
			NewEncryption *struct {
				Cipher      string   `json:"cipher"`
				User        string   `json:"user"`
				Owner       string   `json:"owner"`
				Permissions []string `json:"permissions"`
			} `json:"new_encryption"`
			DocumentID string `json:"document_id"`
			Compress   *bool  `json:"compress"`
		} `json:"options"`
	}
	json.Unmarshal(raw, &sv)
	mode = sv.Mode
	if len(sv.Options.PDFA) > 0 && string(sv.Options.PDFA) != "null" {
		opts = append(opts, pdfa.WithPDFA(pdfaOptions(map[string]json.RawMessage{"options": sv.Options.PDFA})...))
	}
	if u := sv.Options.PDFUA; u != nil {
		opts = append(opts, pdfua.WithPDFUA(u.library()...))
	}
	if n := sv.Options.NewEncryption; n != nil {
		var perms onepdf.Permissions
		for _, p := range n.Permissions {
			perms |= uaPermission(p)
		}
		cipher := onepdf.CipherAES256
		switch n.Cipher {
		case "aes128":
			cipher = onepdf.CipherAES128
		case "rc4":
			cipher = onepdf.CipherRC4
		}
		opts = append(opts, onepdf.WithEncryption(cipher, n.User, n.Owner, onepdf.WithPermissions(perms)))
	}
	id := sv.DocumentID
	if id == "" {
		id = sv.Options.DocumentID
	}
	if id != "" {
		b, herr := hex.DecodeString(id)
		if herr != nil {
			return nil, mode, "", fmt.Errorf("document_id is not hex")
		}
		opts = append(opts, onepdf.WithDocumentID(b))
	}
	if (sv.Options.Compress == nil && compressByDefault) || (sv.Options.Compress != nil && *sv.Options.Compress) {
		opts = append(opts, onepdf.WithCompressedStreams(true))
	}
	return opts, mode, "", nil
}

func uaPermission(name string) onepdf.Permissions {
	switch name {
	case "Print":
		return onepdf.PermPrint
	case "ModifyContents", "Modify":
		return onepdf.PermModify
	case "CopyContent", "Copy":
		return onepdf.PermCopy
	case "Annotate", "ModifyAnnotations":
		return onepdf.PermAnnotate
	case "FillForms":
		return onepdf.PermFillForms
	case "ExtractForAccessibility":
		return onepdf.PermAccessibility
	case "Assemble":
		return onepdf.PermAssemble
	case "PrintHighQuality":
		return onepdf.PermPrintHighQuality
	}
	return 0
}
