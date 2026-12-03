package main

import (
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"strconv"
	"strings"

	"recursiveai.org/go/onepdf"
	"recursiveai.org/go/onepdf/fonts"
)

func init() {
	register(&operation{name: "fontwork", run: opFontwork})
}

// fwScript runs the steps of a fontwork request (docs/suite-fonts.md) against one document.
type fwScript struct {
	c        *call
	doc      *onepdf.Document
	vars     map[string]*onepdf.FontFile
	provider *fwProvider
	ws       *writeScript // saving and failures are the save operation's
	codes    map[int]string
}

type fwFace struct {
	data []byte
	face int
}

// fwProvider is the script's own font provider: faces by name, and what it was asked.
type fwProvider struct {
	faces map[string]fwFace
	seen  []onepdf.FontRequest
}

func (p *fwProvider) FindFont(req onepdf.FontRequest) (*onepdf.Substitute, bool) {
	p.seen = append(p.seen, req)
	for _, key := range []string{req.Name, req.Standard14, req.Family} {
		if f, ok := p.faces[key]; key != "" && ok {
			return &onepdf.Substitute{Name: key, CacheKey: "kit:" + key, Data: f.data, FaceIndex: f.face}, true
		}
	}
	return nil, false
}

// fwStep is the common shape of a step's arguments.
type fwStep map[string]json.RawMessage

func (s fwStep) str(k string) string {
	var v string
	json.Unmarshal(s[k], &v)
	return v
}

func (s fwStep) has(k string) bool {
	v, ok := s[k]
	return ok && string(v) != "null"
}

func (s fwStep) integer(k string, def int) int {
	if !s.has(k) {
		return def
	}
	var v int
	json.Unmarshal(s[k], &v)
	return v
}

func (s fwStep) number(k string, def float64) float64 {
	if !s.has(k) {
		return def
	}
	var v float64
	json.Unmarshal(s[k], &v)
	return v
}

func (s fwStep) boolean(k string, def bool) bool {
	if !s.has(k) {
		return def
	}
	var v bool
	json.Unmarshal(s[k], &v)
	return v
}

func (s fwStep) ints(k string) []int {
	var v []int
	json.Unmarshal(s[k], &v)
	return v
}

func (s fwStep) object(k string) fwStep {
	var v map[string]json.RawMessage
	json.Unmarshal(s[k], &v)
	return v
}

func fwCodeMap(raw json.RawMessage) map[int]string {
	var m map[string]string
	json.Unmarshal(raw, &m)
	out := map[int]string{}
	for k, v := range m {
		n, _ := strconv.Atoi(k)
		out[n] = v
	}
	return out
}

func fwIntMap(raw json.RawMessage) map[int]int {
	var m map[string]int
	json.Unmarshal(raw, &m)
	out := map[int]int{}
	for k, v := range m {
		n, _ := strconv.Atoi(k)
		out[n] = v
	}
	return out
}

func (s *fwScript) file(name string) ([]byte, error) {
	v, ok := s.c.req.Inputs[name]
	if !ok {
		return nil, fmt.Errorf("%w: no input %q", onepdf.ErrArgument, name)
	}
	return base64.StdEncoding.DecodeString(v)
}

func (s *fwScript) fontFile(st fwStep) (*onepdf.FontFile, error) {
	if st.has("var") {
		if f := s.vars[st.str("var")]; f != nil {
			return f, nil
		}
		return nil, fmt.Errorf("%w: no font file named %s", onepdf.ErrArgument, st.str("var"))
	}
	data, err := s.file(st.str("file"))
	if err != nil {
		return nil, err
	}
	return onepdf.OpenFontFile(data, st.integer("face_index", 0))
}

// fontDict finds the font a step names by page and resource name.
func (s *fwScript) fontDict(st fwStep) (*onepdf.Dict, error) {
	ref := st.object("font")
	var page int
	var name string
	json.Unmarshal(ref["page"], &page)
	json.Unmarshal(ref["name"], &name)
	pd := pageDict(s.doc, page)
	if pd == nil {
		return nil, fmt.Errorf("%w: no page %d", onepdf.ErrArgument, page)
	}
	fd := pd.Dict("Resources").Dict("Font").Dict(name)
	if fd == nil {
		return nil, fmt.Errorf("%w: no font %s on page %d", onepdf.ErrArgument, name, page)
	}
	return fd, nil
}

func opFontwork(c *call) result {
	var open struct {
		Password string `json:"password"`
	}
	json.Unmarshal(c.req.Args["open"], &open)
	opts := []onepdf.Option{onepdf.WithEditing()}
	doc, err := onepdf.OpenBytes(c.input, opts...)
	if err != nil {
		return fromError(err)
	}
	s := &fwScript{c: c, doc: doc, vars: map[string]*onepdf.FontFile{}}
	s.ws = &writeScript{args: c.req.Args, doc: doc, vars: map[string]onepdf.Ref{}}
	var steps []json.RawMessage
	json.Unmarshal(c.req.Args["steps"], &steps)
	var reports []any
	for i, raw := range steps {
		var st fwStep
		json.Unmarshal(raw, &st)
		report := map[string]any{}
		if err := s.step(st.str("do"), st, report); err != nil {
			var un errUnsupportedStep
			if errors.As(err, &un) {
				return unsupported(un.Error())
			}
			kind, codes, ok := fwFailure(err)
			if !ok {
				return result{"status": "crash", "detail": fmt.Sprintf("step %d: %v", i, err)}
			}
			msg := err.Error()
			if len(msg) > 300 {
				msg = msg[:300]
			}
			f := map[string]any{"step": i, "kind": kind, "message": msg}
			if codes != "" {
				f["codes"] = codes
			}
			s.ws.failures = append(s.ws.failures, f)
		}
		reports = append(reports, report)
	}
	outputs, res := s.ws.saveAll(len(steps))
	if res != nil {
		return res
	}
	return result{"steps": reports, "failures": s.ws.failuresOrEmpty(), "outputs": outputs}
}

// fwFailure maps a refusal to the kit's failure kinds; the codes are those of a font embedding refusal.
func fwFailure(err error) (kind, codes string, ok bool) {
	var fe *onepdf.FontEmbedError
	if errors.As(err, &fe) {
		parts := make([]string, len(fe.Codes))
		for i, c := range fe.Codes {
			parts[i] = strconv.Itoa(c)
		}
		return "embed:" + fe.Reason.String(), strings.Join(parts, ","), true
	}
	kind, ok = failureKind(err)
	return kind, "", ok
}

func fwInts(v []int) []int {
	if v == nil {
		return []int{}
	}
	return v
}

func fwChanges(ch []onepdf.FontWidthChange) []any {
	out := []any{}
	for _, c := range ch {
		out = append(out, map[string]any{"code": c.Code, "pdf_width": c.PDFWidth, "program_width": c.ProgramWidth})
	}
	return out
}

func fwNullable(s string) any {
	if s == "" {
		return nil
	}
	return s
}

func (s *fwScript) step(op string, st fwStep, r map[string]any) error {
	switch op {
	case "font_file":
		return s.stepFontFile(st, r)
	case "embed_program":
		return s.stepEmbedProgram(st, r)
	case "set_to_unicode":
		font, err := s.fontDict(st)
		if err != nil {
			return err
		}
		changed, err := s.doc.SetToUnicode(font, fwCodeMap(st["entries"]), st.boolean("override", false), st.integer("code_length", 0))
		r["changed"] = changed
		return err
	case "add_missing_tounicode":
		return s.stepAddMissing(st, r)
	case "match_widths":
		return s.stepMatchWidths(st, r)
	case "provider_setup":
		p := &fwProvider{faces: map[string]fwFace{}}
		var faces map[string]fwStep
		json.Unmarshal(st["faces"], &faces)
		for name, f := range faces {
			data, err := s.file(f.str("file"))
			if err != nil {
				return err
			}
			p.faces[name] = fwFace{data, f.integer("face_index", 0)}
		}
		s.provider = p
		if st.boolean("register", false) {
			onepdf.RegisterFontProvider(p)
		}
		if st.boolean("on_document", false) {
			s.doc.SetFontProvider(p)
		}
		return nil
	case "provider_state":
		return s.stepProviderState(st, r)
	case "provider_find":
		var p onepdf.FontProvider = fonts.Provider()
		if st.str("provider") == "script" {
			if s.provider == nil {
				return fmt.Errorf("%w: no script provider", onepdf.ErrArgument)
			}
			p = s.provider
		}
		answers := []any{}
		for _, q := range fwRequests(st["ask"]) {
			sub, _ := p.FindFont(q)
			answers = append(answers, fwSubstitute(sub))
		}
		r["answers"] = answers
		if sp, ok := p.(*fwProvider); ok {
			r["seen"] = fwSeen(sp)
		}
		return nil
	case "package":
		return s.stepPackage(st, r)
	case "embed_substitutes":
		return s.stepEmbedSubstitutes(st, r)
	case "find_notdef", "remove_notdef":
		return s.stepNotdef(op, st, r)
	}
	return fmt.Errorf("%w: unknown step %s", onepdf.ErrArgument, op)
}

func (s *fwScript) stepFontFile(st fwStep, r map[string]any) error {
	f, err := s.fontFile(st)
	if err != nil {
		return err
	}
	if st.has("as") {
		s.vars[st.str("as")] = f
	}
	r["kind"] = f.Kind().String()
	r["glyph_count"] = f.GlyphCount()
	r["units_per_em"] = f.UnitsPerEm()
	r["fs_type"] = f.FsType()
	r["rights"] = f.EmbeddingRights().String()
	r["allows_embedding"] = f.AllowsEmbedding()
	r["allows_subsetting"] = f.AllowsSubsetting()
	r["has_glyph_names"] = f.HasGlyphNames()
	r["has_symbolic_cmap"] = f.HasSymbolicCmap()
	r["has_unicode_cmap"] = f.HasUnicodeCmap()
	r["postscript_name"] = f.PostScriptName()
	r["data_length"] = len(f.Data())
	if st.has("unicode") {
		out := []int{}
		for _, u := range st.ints("unicode") {
			out = append(out, f.GlyphForUnicode(u))
		}
		r["unicode_glyphs"] = out
	}
	if st.has("names") {
		var names []string
		json.Unmarshal(st["names"], &names)
		out := []int{}
		for _, n := range names {
			out = append(out, f.GlyphForName(n))
		}
		r["name_glyphs"] = out
	}
	if st.has("symbolic") {
		out := []int{}
		for _, c := range st.ints("symbolic") {
			out = append(out, f.GlyphForSymbolicCode(c))
		}
		r["symbolic_glyphs"] = out
	}
	if st.has("glyph_names") {
		out := []string{}
		for _, g := range st.ints("glyph_names") {
			out = append(out, f.GlyphName(g))
		}
		r["glyph_names"] = out
	}
	if st.has("advances") {
		out := []float64{}
		for _, g := range st.ints("advances") {
			w, err := f.AdvanceWidth(g)
			if err != nil {
				return err
			}
			out = append(out, w)
		}
		r["advances"] = out
	}
	if st.has("try") {
		ok, vals := []bool{}, []float64{}
		for _, g := range st.ints("try") {
			w, good := f.TryAdvanceWidth(g)
			ok, vals = append(ok, good), append(vals, w)
		}
		r["try_ok"], r["try_values"] = ok, vals
	}
	return nil
}

func fwWidthPolicy(name string) onepdf.WidthPolicy {
	switch strings.ReplaceAll(name, "_", "") {
	case "keepprogram":
		return onepdf.WidthsKeepProgram
	case "refuse":
		return onepdf.WidthsRefuse
	}
	return onepdf.WidthsAdjustProgram
}

func (s *fwScript) stepEmbedProgram(st fwStep, r map[string]any) error {
	font, err := s.fontDict(st)
	if err != nil {
		return err
	}
	f, err := s.fontFile(st)
	if err != nil {
		return err
	}
	o := st.object("options")
	opts := []onepdf.EmbedOption{
		onepdf.WithSubsetting(o.boolean("subset", true)),
		onepdf.WithWidthPolicy(fwWidthPolicy(o.str("widths")), o.number("max_width_difference", 1)),
		onepdf.WithWriteToUnicode(o.boolean("write_to_unicode", true)),
	}
	if o.boolean("cids_are_glyph_ids", false) {
		opts = append(opts, onepdf.WithCIDsAreGlyphIDs())
	}
	if o.boolean("override_to_unicode", false) {
		opts = append(opts, onepdf.WithOverrideToUnicode())
	}
	if o.boolean("replace", false) {
		opts = append(opts, onepdf.WithReplaceProgram())
	}
	if o.boolean("ignore_restrictions", false) {
		opts = append(opts, onepdf.WithIgnoreEmbeddingRestrictions())
	}
	if strings.ReplaceAll(o.str("missing"), "_", "") == "refuse" {
		opts = append(opts, onepdf.WithMissingGlyphs(onepdf.MissingRefuse))
	}
	if o.has("codes") {
		opts = append(opts, onepdf.WithCodes(o.ints("codes")...))
	}
	if o.has("code_to_unicode") {
		opts = append(opts, onepdf.WithCodeToUnicode(fwCodeMap(o["code_to_unicode"])))
	}
	if o.has("glyph_for_code") {
		m := fwIntMap(o["glyph_for_code"])
		opts = append(opts, onepdf.WithGlyphForCode(func(code int) int { return m[code] }))
	}
	res, err := s.doc.EmbedFontProgram(font, f, opts...)
	if err != nil {
		return err
	}
	r["base_font"] = res.BaseFont
	r["symbolic"] = res.Symbolic
	r["to_unicode_written"] = res.ToUnicodeWritten
	r["font_file"] = res.FontFile.Number
	r["embedded_codes"] = fwInts(res.EmbeddedCodes)
	r["missing_codes"] = fwInts(res.MissingCodes)
	r["width_conflicts"] = fwInts(res.WidthConflicts)
	r["codes_without_unicode"] = fwInts(res.CodesWithoutUnicode)
	r["width_changes"] = fwChanges(res.WidthChanges)
	return nil
}

func (s *fwScript) stepAddMissing(st fwStep, r map[string]any) error {
	var opts []onepdf.ToUnicodeOption
	if st.has("choose") {
		m := fwCodeMap(st["choose"])
		opts = append(opts, onepdf.WithToUnicodeChooser(func(u onepdf.UnmappedCode) string { return m[u.Code] }))
	}
	rep, err := s.doc.AddMissingToUnicode(opts...)
	if err != nil {
		return err
	}
	r["codes_added"], r["fonts_changed"], r["fonts_with_unknown_codes"] = rep.CodesAdded, rep.FontsChanged, rep.FontsWithUnknownCodes
	entries := []any{}
	for _, e := range rep.Entries {
		entries = append(entries, map[string]any{"object": e.Object, "base_font": e.BaseFont, "codes_added": e.CodesAdded,
			"codes_from_caller": e.CodesFromCaller, "map_rewritten": e.MapRewritten, "codes_without_unicode": fwInts(e.CodesWithoutUnicode)})
	}
	r["entries"] = entries
	return nil
}

func fwRequests(raw json.RawMessage) []onepdf.FontRequest {
	var qs []fwStep
	json.Unmarshal(raw, &qs)
	var out []onepdf.FontRequest
	for _, q := range qs {
		name, family, std := q.str("font_name"), q.str("family"), q.str("standard")
		if name == "" {
			name = std
		}
		if name == "" {
			name = family
		}
		if family == "" {
			family = name
		}
		out = append(out, onepdf.FontRequest{Name: name, Family: family, Standard14: std, Ordering: q.str("ordering"),
			Bold: q.boolean("bold", false), Italic: q.boolean("italic", false), Serif: q.boolean("serif", false),
			FixedPitch: q.boolean("fixed", false), Symbolic: q.boolean("symbolic", false), Vertical: q.boolean("vertical", false)})
	}
	return out
}

func fwSeen(p *fwProvider) []any {
	out := []any{}
	for _, q := range p.seen {
		out = append(out, map[string]any{"font_name": q.Name, "family": q.Family, "standard": q.Standard14, "ordering": q.Ordering,
			"bold": q.Bold, "italic": q.Italic, "serif": q.Serif, "fixed": q.FixedPitch, "symbolic": q.Symbolic, "vertical": q.Vertical})
	}
	return out
}

func fwSubstitute(a *onepdf.Substitute) any {
	if a == nil {
		return nil
	}
	m := map[string]any{"name": a.Name, "cache_key": a.CacheKey, "face_index": a.FaceIndex, "length": len(a.Data),
		"fallbacks": len(a.Fallbacks), "has_code_point_map": a.MapCodePoint != nil}
	if a.MapCodePoint != nil {
		mapped := []int{}
		for _, cp := range []int{0x41, 0x61, 0x391, 0x3B1, 0x2022} {
			mapped = append(mapped, a.MapCodePoint(cp))
		}
		m["mapped"] = mapped
	}
	return m
}

func (s *fwScript) stepProviderState(st fwStep, r map[string]any) error {
	r["use_system_fonts"] = s.doc.SystemFonts()
	r["default_is_null"] = onepdf.DefaultFontProvider() == nil
	r["document_provider_null"] = s.doc.FontProvider() == nil
	if st.has("set_system_fonts") {
		// Installed fonts are a per-document option: report what a document opened with the
		// requested setting says.
		var probeOpts []onepdf.Option
		if st.boolean("set_system_fonts", true) {
			probeOpts = append(probeOpts, onepdf.WithSystemFonts())
		}
		probe, err := onepdf.OpenBytes(s.c.input, probeOpts...)
		if err != nil {
			return err
		}
		r["use_system_fonts_after"] = probe.SystemFonts()
	}
	if st.boolean("register_package", false) {
		fonts.Register()
		r["default_is_null_after"] = onepdf.DefaultFontProvider() == nil
	}
	if st.has("ask") {
		answers := []any{}
		def := onepdf.DefaultFontProvider()
		for _, q := range fwRequests(st["ask"]) {
			if def == nil {
				answers = append(answers, nil)
				continue
			}
			sub, _ := def.FindFont(q)
			answers = append(answers, fwSubstitute(sub))
		}
		r["answers"] = answers
	}
	return nil
}

func (s *fwScript) stepPackage(st fwStep, r map[string]any) error {
	r["name"] = "OnePdf.Fonts"
	faces := []any{}
	for _, f := range fonts.Faces() {
		d := f.Data()
		sum := sha256.Sum256(d)
		ff, err := onepdf.OpenFontFile(d, 0)
		if err != nil {
			return err
		}
		faces = append(faces, map[string]any{"name": f.Name, "family": f.Family, "bold": f.Bold, "italic": f.Italic,
			"length": len(d), "magic": strings.ToUpper(hex.EncodeToString(d[:4])), "sha256": hex.EncodeToString(sum[:]),
			"stream_length": len(d), "rights": ff.EmbeddingRights().String(), "postscript": ff.PostScriptName()})
	}
	r["faces"] = faces
	r["standard_names"] = fonts.StandardNames()
	if st.has("find") {
		var names []string
		json.Unmarshal(st["find"], &names)
		found := []any{}
		for _, n := range names {
			chain := fonts.Chain(n)
			cn := []string{}
			for _, f := range chain {
				cn = append(cn, f.Name)
			}
			var face any
			if len(chain) > 0 {
				face = chain[0].Name
			}
			found = append(found, map[string]any{"name": n, "found": len(chain) > 0, "face": face, "chain": cn})
		}
		r["found"] = found
	}
	if st.has("remap") {
		// The package maps Symbol's private-use code points through the substitute it returns for Symbol.
		out := []int{}
		sym, _ := fonts.Provider().FindFont(onepdf.FontRequest{Name: "Symbol", Family: "Symbol", Standard14: "Symbol"})
		for _, cp := range st.ints("remap") {
			if sym != nil && sym.MapCodePoint != nil {
				cp = sym.MapCodePoint(cp)
			}
			out = append(out, cp)
		}
		r["remapped"] = out
	}
	return nil
}

func (s *fwScript) stepEmbedSubstitutes(st fwStep, r map[string]any) error {
	o := st.object("options")
	opts := []onepdf.SubstituteOption{
		onepdf.WithSubstituteWidths(fwWidthPolicy(o.str("widths"))),
		onepdf.WithSubstituteSubsetting(o.boolean("subset", true)),
	}
	var script *fwProvider
	switch o.str("provider") {
	case "package":
		opts = append(opts, onepdf.WithSubstituteProvider(fonts.Provider()))
	case "script":
		if s.provider == nil {
			return fmt.Errorf("%w: no script provider", onepdf.ErrArgument)
		}
		script = s.provider
		opts = append(opts, onepdf.WithSubstituteProvider(script))
	}
	var asked []onepdf.SubstituteRequest
	if o.has("face_for_font") {
		var m map[string]string
		json.Unmarshal(o["face_for_font"], &m)
		opts = append(opts, onepdf.WithFaceForFont(func(q onepdf.SubstituteRequest) *onepdf.FontFile {
			asked = append(asked, q)
			name, ok := m[q.FontName]
			if !ok {
				return nil
			}
			data, err := s.file(name)
			if err != nil {
				return nil
			}
			f, err := onepdf.OpenFontFile(data, 0)
			if err != nil {
				return nil
			}
			return f
		}))
	}
	rep, err := s.doc.EmbedSubstituteFonts(opts...)
	if err != nil {
		return err
	}
	r["provider_missing"], r["embedded_count"], r["provider_message"] = rep.ProviderMissing, rep.EmbeddedCount, rep.ProviderMessage
	entries := []any{}
	for _, e := range rep.Entries {
		var failure any
		if e.Failure != 0 {
			failure = e.Failure.String()
		}
		entries = append(entries, map[string]any{"object": e.Object, "base_font": e.BaseFont, "outcome": e.Outcome.String(),
			"substitute": fwNullable(e.Substitute), "failure": failure, "message": e.Message, "from_caller": e.FromCaller,
			"missing_codes": fwInts(e.MissingCodes), "width_conflicts": fwInts(e.WidthConflicts), "width_changes": fwChanges(e.WidthChanges)})
	}
	r["entries"] = entries
	if script != nil {
		r["seen"] = fwSeen(script)
	}
	reqs := []any{}
	for _, q := range asked {
		reqs = append(reqs, map[string]any{"font_name": q.FontName, "base_font": q.BaseFont, "bold": q.Bold, "italic": q.Italic,
			"serif": q.Serif, "fixed": q.FixedPitch, "symbolic": q.Symbolic, "composite": q.Composite})
	}
	r["caller_requests"] = reqs
	return nil
}
