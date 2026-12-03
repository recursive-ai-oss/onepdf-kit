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
	register(&operation{name: "ua_work", run: opUAWork})
}

// uaScript runs the steps of a ua_work request (docs/suite-pdfua.md) against one document and ends with a save.
type uaScript struct {
	args map[string]json.RawMessage
	doc  *onepdf.Document
}

type uaOpen struct {
	Editing  *bool  `json:"editing"`
	Password string `json:"password"`
}

type uaSave struct {
	Mode    string `json:"mode"`
	Options struct {
		PDFUA *struct {
			Part                  int    `json:"part"`
			Language              string `json:"language"`
			EmbedLibraryFonts     *bool  `json:"embed_library_fonts"`
			EmbedSubstituteFonts  bool   `json:"embed_substitute_fonts"`
			RemoveInvisibleNotdef bool   `json:"remove_invisible_notdef"`
		} `json:"pdfua"`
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

func opUAWork(c *call) result {
	s := &uaScript{args: c.req.Args}
	var regFonts bool
	json.Unmarshal(c.req.Args["register_fonts_package"], &regFonts)
	if regFonts {
		fonts.Register()
	}
	var open uaOpen
	json.Unmarshal(c.req.Args["open"], &open)
	opts := []onepdf.Option{}
	if open.Editing == nil || *open.Editing {
		opts = append(opts, onepdf.WithEditing())
	}
	if open.Password != "" {
		opts = append(opts, onepdf.WithPassword(open.Password))
	}
	doc, err := onepdf.Open(bytes.NewReader(c.input), int64(len(c.input)), opts...)
	if err != nil {
		return fromError(err)
	}
	defer doc.Close()
	s.doc = doc
	var steps []map[string]json.RawMessage
	json.Unmarshal(c.req.Args["steps"], &steps)
	answers := []any{}
	for _, st := range steps {
		var kind string
		json.Unmarshal(st["do"], &kind)
		r := map[string]any{"do": kind}
		if err := s.step(kind, st, r); err != nil {
			if errors.Is(err, errUAUnsupported) {
				return unsupported(err.Error())
			}
			r["error"] = uaError(err)
		}
		answers = append(answers, r)
	}
	res := result{"steps": answers}
	if r := s.save(res); r != nil {
		return r
	}
	return res
}

var errUAUnsupported = errors.New("unsupported")

// uaError describes a refusal the way the suite reads it; the type names follow the families of refusal.
func uaError(err error) map[string]any {
	e := map[string]any{"message": truncate(err.Error(), 400)}
	var ue *onepdf.PDFUAError
	var pe *onepdf.PDFAError
	switch {
	case errors.As(err, &pe):
		e["type"] = "PdfAException"
	case errors.As(err, &ue):
		e["type"] = "PdfUAException"
		e["violations"] = uaViolations(ue.Violations)
	case errors.Is(err, onepdf.ErrNotEditable):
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

func uaViolations(vs []onepdf.UAViolation) []any {
	out := make([]any, 0, len(vs))
	for _, v := range vs {
		out = append(out, map[string]any{"part": v.Part, "checkpoint": v.Checkpoint, "clause": v.Clause,
			"message": v.Message, "object_number": v.Object, "page_index": v.Page})
	}
	return out
}

func uaPart(n int) onepdf.PDFUAPart {
	if n == 2 {
		return onepdf.PDFUA2
	}
	return onepdf.PDFUA1
}

func (s *uaScript) step(kind string, st map[string]json.RawMessage, r map[string]any) error {
	switch kind {
	case "check_ua":
		part := onepdf.PDFUA1
		if _, ok := st["part"]; ok {
			part = uaPart(int(argInt(st, "part", 1)))
		}
		r["violations"] = uaViolations(s.doc.CheckPDFUA(part))
	case "prepare_ua":
		var o struct {
			Part                  int    `json:"part"`
			Language              string `json:"language"`
			EmbedLibraryFonts     *bool  `json:"embed_library_fonts"`
			EmbedSubstituteFonts  bool   `json:"embed_substitute_fonts"`
			RemoveInvisibleNotdef bool   `json:"remove_invisible_notdef"`
		}
		json.Unmarshal(st["options"], &o)
		v, err := s.doc.PreparePDFUA(onepdf.PDFUAOptions{Part: uaPart(o.Part), Language: o.Language,
			LeaveStandardFontsUnembedded: o.EmbedLibraryFonts != nil && !*o.EmbedLibraryFonts,
			EmbedSubstituteFonts:         o.EmbedSubstituteFonts, RemoveInvisibleNotdef: o.RemoveInvisibleNotdef})
		if err != nil {
			return err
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
	case "overlay_text":
		return s.overlayText(st)
	case "tree":
		r["tree"] = uaTree(s.doc)
	default:
		return fmt.Errorf("%w: step %s", errUAUnsupported, kind)
	}
	return nil
}

func (s *uaScript) overlayText(st map[string]json.RawMessage) error {
	font := argString(st, "font")
	if font == "" {
		font = "Helvetica"
	}
	f, err := s.doc.AddStandardFont(font)
	if err != nil {
		return err
	}
	pc, err := s.doc.BeginContent(int(argInt(st, "page", 0)), onepdf.PlaceOver)
	if err != nil {
		return err
	}
	defer pc.Close()
	var artifact bool
	json.Unmarshal(st["artifact"], &artifact)
	var x, y float64
	json.Unmarshal(st["x"], &x)
	json.Unmarshal(st["y"], &y)
	if artifact {
		pc.BeginArtifact(onepdf.ArtifactLayout, onepdf.ArtifactSubtypeNone, nil)
	}
	pc.SetFont(f, 12)
	pc.DrawText(argString(st, "text"), x, y)
	if artifact {
		pc.EndMarkedContent()
	}
	return pc.Commit()
}

// uaTree reads the structure tree in the form the suite compares with qpdf's reading.
func uaTree(d *onepdf.Document) any {
	t := d.Structure()
	if t == nil {
		return nil
	}
	var kids func(cs []onepdf.StructChild) []any
	kids = func(cs []onepdf.StructChild) []any {
		out := []any{}
		for _, c := range cs {
			switch c.Kind {
			case onepdf.StructElement:
				e := c.Elem
				n := map[string]any{"kind": "element", "type": e.Type, "standard_type": e.StandardType, "object": e.Dict.Ref().Number,
					"id": nilIfEmpty(e.ID), "title": nilIfEmpty(e.Title), "lang": nilIfEmpty(e.Lang), "alt": nilIfEmpty(e.Alt),
					"actual_text": nilIfEmpty(e.ActualText)}
				for _, a := range uaAttrDicts(e.Dict) {
					if sc, ok := a.Name("Scope"); ok {
						n["scope"] = string(sc)
					}
				}
				n["children"] = kids(e.Children)
				out = append(out, n)
			case onepdf.StructContent:
				out = append(out, map[string]any{"kind": "mcr", "mcid": c.MCID, "page_index": c.Page, "form": c.Stream != nil})
			default:
				out = append(out, map[string]any{"kind": "objr", "page_index": c.Page, "annot_index": -1})
			}
		}
		return out
	}
	return map[string]any{"children": kids(t.Children)}
}

func nilIfEmpty(s string) any {
	if s == "" {
		return nil
	}
	return s
}

func uaAttrDicts(e *onepdf.Dict) []*onepdf.Dict {
	switch a := e.Get("A").(type) {
	case *onepdf.Dict:
		return []*onepdf.Dict{a}
	case *onepdf.Array:
		var out []*onepdf.Dict
		for i := 0; i < a.Len(); i++ {
			if d, ok := a.Get(i).(*onepdf.Dict); ok {
				out = append(out, d)
			}
		}
		return out
	}
	return nil
}

func (s *uaScript) save(res result) result {
	var sv uaSave
	json.Unmarshal(s.args["save"], &sv)
	if sv.Mode == "" {
		sv.Mode = "full"
	}
	if sv.Mode == "none" {
		return nil
	}
	var opts []onepdf.SaveOption
	if len(sv.Options.PDFA) > 0 && string(sv.Options.PDFA) != "null" {
		opts = append(opts, onepdf.WithPDFA(pdfaOptions(map[string]json.RawMessage{"options": sv.Options.PDFA})))
	}
	if u := sv.Options.PDFUA; u != nil {
		opts = append(opts, onepdf.WithPDFUA(onepdf.PDFUAOptions{Part: uaPart(u.Part), Language: u.Language,
			LeaveStandardFontsUnembedded: u.EmbedLibraryFonts != nil && !*u.EmbedLibraryFonts,
			EmbedSubstituteFonts:         u.EmbedSubstituteFonts, RemoveInvisibleNotdef: u.RemoveInvisibleNotdef}))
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
		opts = append(opts, onepdf.WithEncryption(cipher, n.User, n.Owner, onepdf.EncryptPermissions(perms)))
	}
	if id := sv.Options.DocumentID; id != "" {
		b, _ := hex.DecodeString(id)
		opts = append(opts, onepdf.WithDocumentID(b))
	}
	if sv.Options.Compress == nil || *sv.Options.Compress {
		opts = append(opts, onepdf.WithCompressedStreams(true))
	}
	var buf bytes.Buffer
	var err error
	if sv.Mode == "incremental" {
		err = s.doc.SaveIncremental(&buf, opts...)
	} else {
		err = s.doc.Save(&buf, opts...)
	}
	if err != nil {
		res["save_error"] = map[string]any{"error": uaError(err)}
		return nil
	}
	res["output"] = base64.StdEncoding.EncodeToString(buf.Bytes())
	return nil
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
