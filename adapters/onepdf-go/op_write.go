package main

import (
	"bytes"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"strconv"
	"strings"
	"time"

	"recursiveai.org/go/onepdf"
)

func init() {
	register(&operation{name: "save", run: opSave})
	register(&operation{name: "pageops", run: opSave})
}

// writeScript runs the steps of a save request (docs/suite-write.md) against one document.
type writeScript struct {
	args     map[string]json.RawMessage
	doc      *onepdf.Document
	inputs   map[string]string // the other documents of the request, base64, by name
	sources  map[string]*onepdf.Document
	parts    []*onepdf.Document // the documents a split produced; they are saved instead of doc
	vars     map[string]onepdf.Ref
	failures []map[string]any
	steps    []any
}

// errUnsupportedStep marks a step this adapter does not run yet (page operations, geometry).
type errUnsupportedStep string

func (e errUnsupportedStep) Error() string { return "step " + string(e) }

func opSave(c *call) result {
	s := &writeScript{args: c.req.Args, vars: map[string]onepdf.Ref{}}
	var open struct {
		Editing  *bool  `json:"editing"`
		Password string `json:"password"`
	}
	json.Unmarshal(c.req.Args["open"], &open)
	var create bool
	json.Unmarshal(c.req.Args["create"], &create)
	var sources map[string]json.RawMessage
	json.Unmarshal(c.req.Args["sources"], &sources)
	s.inputs = c.req.Inputs
	var err error
	if create {
		s.doc, err = onepdf.New()
	} else {
		var opts []onepdf.Option
		if open.Editing == nil || *open.Editing {
			opts = append(opts, onepdf.WithEditing())
		}
		if open.Password != "" {
			opts = append(opts, onepdf.WithPassword(open.Password))
		}
		s.doc, err = onepdf.OpenBytes(c.input, opts...)
	}
	if err != nil {
		return fromError(err)
	}
	if res := s.openSources(sources); res != nil {
		return res
	}
	var steps []json.RawMessage
	json.Unmarshal(c.req.Args["steps"], &steps)
	for i, raw := range steps {
		report := map[string]any{}
		err := s.step(raw, report)
		if err != nil {
			var un errUnsupportedStep
			if errors.As(err, &un) {
				return unsupported(un.Error())
			}
			kind, ok := failureKind(err)
			if !ok {
				return result{"status": "crash", "detail": fmt.Sprintf("step %d: %v", i, err)}
			}
			s.fail(i, kind, err)
		}
		s.steps = append(s.steps, report)
	}
	outputs, res := s.saveAll(len(steps))
	if res != nil {
		return res
	}
	return result{"steps": s.steps, "failures": s.failuresOrEmpty(), "outputs": outputs}
}

func (s *writeScript) failuresOrEmpty() []map[string]any {
	if s.failures == nil {
		return []map[string]any{}
	}
	return s.failures
}

func (s *writeScript) fail(step int, kind string, err error) {
	msg := err.Error()
	if len(msg) > 300 {
		msg = msg[:300]
	}
	s.failures = append(s.failures, map[string]any{"step": step, "kind": kind, "message": msg})
}

// failureKind maps the library's refusals to the kit's failure kinds; anything else is a defect.
func failureKind(err error) (string, bool) {
	switch {
	case errors.Is(err, onepdf.ErrArgument):
		return "argument", true
	case errors.Is(err, onepdf.ErrNotEditable), errors.Is(err, onepdf.ErrBuilderState):
		return "state", true
	case errors.Is(err, onepdf.ErrLimit):
		return "limit", true
	case errors.Is(err, onepdf.ErrPassword):
		return "password", true
	case errors.Is(err, onepdf.ErrEncryption):
		return "encryption", true
	case errors.Is(err, onepdf.ErrFormat):
		return "format", true
	}
	return "", false
}

// ---- values ---------------------------------------------------------------------------------------

func parseJSON(raw json.RawMessage) (any, error) {
	dec := json.NewDecoder(bytes.NewReader(raw))
	dec.UseNumber()
	var v any
	err := dec.Decode(&v)
	return v, err
}

// unescapeName reads the canonical form's #XX escapes.
func unescapeName(s string) string {
	if !strings.Contains(s, "#") {
		return s
	}
	var b []byte
	for i := 0; i < len(s); i++ {
		if s[i] == '#' && i+2 < len(s) {
			if n, err := strconv.ParseUint(s[i+1:i+3], 16, 8); err == nil {
				b = append(b, byte(n))
				i += 2
				continue
			}
		}
		b = append(b, s[i])
	}
	return string(b)
}

func (s *writeScript) value(v any) (onepdf.Object, error) {
	switch x := v.(type) {
	case nil:
		return nil, nil
	case bool:
		return onepdf.Bool(x), nil
	case json.Number:
		n, err := x.Int64()
		if err != nil {
			f, ferr := x.Float64()
			if ferr != nil {
				return nil, fmt.Errorf("%w: number %s", onepdf.ErrArgument, x)
			}
			return onepdf.Real(f), nil
		}
		return onepdf.Int(n), nil
	case []any:
		a := onepdf.NewArray()
		for _, e := range x {
			o, err := s.value(e)
			if err != nil {
				return nil, err
			}
			a.Append(o)
		}
		return a, nil
	case map[string]any:
		if r, ok := x["real"]; ok {
			f, _ := r.(json.Number).Float64()
			return onepdf.Real(f), nil
		}
		if h, ok := x["string"].(string); ok {
			b, err := hex.DecodeString(h)
			if err != nil {
				return nil, fmt.Errorf("%w: string hex", onepdf.ErrArgument)
			}
			return onepdf.String(b), nil
		}
		if t, ok := x["text"].(string); ok {
			return onepdf.TextString(t), nil
		}
		if n, ok := x["name"].(string); ok {
			return onepdf.Name(unescapeName(n)), nil
		}
		if r, ok := x["ref"].([]any); ok && len(r) == 2 {
			a, _ := r[0].(json.Number).Int64()
			g, _ := r[1].(json.Number).Int64()
			return onepdf.Ref{Number: int(a), Generation: int(g)}, nil
		}
		if n, ok := x["var"].(string); ok {
			ref, found := s.vars[n]
			if !found {
				return nil, fmt.Errorf("%w: no variable %s", onepdf.ErrArgument, n)
			}
			return ref, nil
		}
		if d, ok := x["dict"].(map[string]any); ok {
			dict := onepdf.NewDict()
			keys := make([]string, 0, len(d))
			for k := range d {
				keys = append(keys, k)
			}
			sortStrings(keys)
			for _, k := range keys {
				o, err := s.value(d[k])
				if err != nil {
					return nil, err
				}
				if o != nil {
					dict.Set(unescapeName(k), o)
				}
			}
			return dict, nil
		}
	}
	return nil, fmt.Errorf("%w: unknown value form", onepdf.ErrArgument)
}

func sortStrings(a []string) {
	for i := 1; i < len(a); i++ {
		for j := i; j > 0 && a[j] < a[j-1]; j-- {
			a[j], a[j-1] = a[j-1], a[j]
		}
	}
}

// ---- targets --------------------------------------------------------------------------------------

// pageDict returns the dictionary of page index by walking the page tree.
func pageDict(doc *onepdf.Document, index int) *onepdf.Dict {
	root := doc.Catalog().Dict("Pages")
	type frame struct {
		kids *onepdf.Array
		i    int
	}
	stack := []frame{{kids: root.Array("Kids")}}
	n := 0
	for len(stack) > 0 {
		f := &stack[len(stack)-1]
		if f.kids == nil || f.i >= f.kids.Len() {
			stack = stack[:len(stack)-1]
			continue
		}
		kid, _ := f.kids.Get(f.i).(*onepdf.Dict)
		f.i++
		if kid == nil {
			continue
		}
		if k := kid.Array("Kids"); k != nil {
			stack = append(stack, frame{kids: k})
			continue
		}
		if n == index {
			return kid
		}
		n++
	}
	return nil
}

func (s *writeScript) walk(raw json.RawMessage) (onepdf.Object, error) {
	var t struct {
		Object  *int            `json:"object"`
		Var     *string         `json:"var"`
		Catalog json.RawMessage `json:"catalog"`
		Page    *int            `json:"page"`
		Path    []any           `json:"path"`
	}
	dec := json.NewDecoder(bytes.NewReader(raw))
	dec.UseNumber()
	if err := dec.Decode(&t); err != nil {
		return nil, err
	}
	var cur onepdf.Object
	switch {
	case t.Object != nil:
		cur, _ = s.doc.Object(*t.Object)
	case t.Var != nil:
		ref, ok := s.vars[*t.Var]
		if !ok {
			return nil, fmt.Errorf("%w: no variable %s", onepdf.ErrArgument, *t.Var)
		}
		cur, _ = s.doc.Object(ref.Number)
	case t.Catalog != nil:
		cur = s.doc.Catalog()
	case t.Page != nil:
		if d := pageDict(s.doc, *t.Page); d != nil {
			cur = d
		}
	default:
		return nil, fmt.Errorf("%w: target needs object, catalog or page", onepdf.ErrArgument)
	}
	if cur == nil {
		return nil, fmt.Errorf("%w: no such object", onepdf.ErrArgument)
	}
	for _, p := range t.Path {
		switch k := p.(type) {
		case json.Number:
			i, _ := k.Int64()
			a, ok := cur.(*onepdf.Array)
			if !ok {
				return nil, fmt.Errorf("%w: path leads nowhere", onepdf.ErrArgument)
			}
			cur = a.Get(int(i))
		case string:
			switch c := cur.(type) {
			case *onepdf.Dict:
				cur = c.Get(k)
			case *onepdf.Stream:
				cur = c.Dict().Get(k)
			default:
				return nil, fmt.Errorf("%w: path leads nowhere", onepdf.ErrArgument)
			}
		}
		if cur == nil {
			return nil, fmt.Errorf("%w: path leads nowhere", onepdf.ErrArgument)
		}
	}
	return cur, nil
}

// ---- steps ----------------------------------------------------------------------------------------

type stepArgs struct {
	Do          string          `json:"do"`
	Key         string          `json:"key"`
	Value       json.RawMessage `json:"value"`
	Number      int             `json:"number"`
	As          string          `json:"as"`
	Store       bool            `json:"store"`
	Data        string          `json:"data"`
	Compress    bool            `json:"compress"`
	Dict        json.RawMessage `json:"dict"`
	Target      json.RawMessage `json:"target"`
	Action      string          `json:"action"`
	Index       *int            `json:"index"`
	Width       float64         `json:"width"`
	Height      float64         `json:"height"`
	Name        string          `json:"name"`
	Description string          `json:"description"`
	Mime        string          `json:"mime"`
	Created     string          `json:"created"`
	Modified    string          `json:"modified"`
	Relation    string          `json:"relationship"`
}

func (a *stepArgs) val(s *writeScript) (onepdf.Object, bool, error) {
	if len(a.Value) == 0 {
		return nil, false, nil
	}
	v, err := parseJSON(a.Value)
	if err != nil {
		return nil, false, err
	}
	o, err := s.value(v)
	return o, true, err
}

func (s *writeScript) step(raw json.RawMessage, report map[string]any) error {
	var a stepArgs
	if err := json.Unmarshal(raw, &a); err != nil {
		return err
	}
	doc := s.doc
	switch a.Do {
	case "set_info":
		if len(a.Value) == 0 || string(a.Value) == "null" {
			return doc.RemoveInfo(a.Key)
		}
		var v string
		json.Unmarshal(a.Value, &v)
		return doc.SetInfo(a.Key, v)
	case "set_xmp":
		b, _ := base64.StdEncoding.DecodeString(a.Data)
		return doc.SetXMP(b)
	case "add_object":
		o, _, err := a.val(s)
		if err != nil {
			return err
		}
		ref, err := doc.AddObject(o)
		if err != nil {
			return err
		}
		if a.As != "" {
			s.vars[a.As] = ref
		}
		report["number"], report["generation"] = ref.Number, ref.Generation
	case "set_object":
		o, _, err := a.val(s)
		if err != nil {
			return err
		}
		return doc.SetObject(a.Number, o)
	case "remove_object":
		return doc.RemoveObject(a.Number)
	case "create_stream":
		data, _ := base64.StdEncoding.DecodeString(a.Data)
		st := onepdf.NewStream(onepdf.NewDict(), nil)
		if err := st.SetData(data, a.Compress); err != nil {
			return err
		}
		if len(a.Dict) > 0 {
			v, err := parseJSON(a.Dict)
			if err != nil {
				return err
			}
			if m, ok := v.(map[string]any); ok {
				keys := make([]string, 0, len(m))
				for k := range m {
					keys = append(keys, k)
				}
				sortStrings(keys)
				for _, k := range keys {
					o, err := s.value(m[k])
					if err != nil {
						return err
					}
					if err := st.Dict().Set(unescapeName(k), o); err != nil {
						return err
					}
				}
			}
		}
		if a.As != "" || a.Store {
			ref, err := doc.AddObject(st)
			if err != nil {
				return err
			}
			if a.As != "" {
				s.vars[a.As] = ref
			}
			report["number"] = ref.Number
		}
	case "stream_set_data", "stream_set_stored":
		t, err := s.walk(a.Target)
		if err != nil {
			return err
		}
		st, ok := t.(*onepdf.Stream)
		if !ok {
			return fmt.Errorf("%w: the target is not a stream", onepdf.ErrArgument)
		}
		data, _ := base64.StdEncoding.DecodeString(a.Data)
		if a.Do == "stream_set_data" {
			return st.SetData(data, a.Compress)
		}
		return st.SetStoredBytes(data)
	case "edit":
		return s.edit(&a)
	case "attach_file":
		data, _ := base64.StdEncoding.DecodeString(a.Data)
		at := onepdf.Attachment{Name: a.Name, Data: data, Description: a.Description, MIMEType: a.Mime, Relationship: onepdf.AFRelationship(a.Relation)}
		var err error
		if a.Created != "" {
			if at.Created, err = time.Parse(time.RFC3339, a.Created); err != nil {
				return err
			}
		}
		if a.Modified != "" {
			if at.Modified, err = time.Parse(time.RFC3339, a.Modified); err != nil {
				return err
			}
		}
		ref, err := doc.AttachFile(at)
		if err != nil {
			return err
		}
		report["number"] = ref.Number
	case "insert_blank":
		if a.Index == nil {
			return fmt.Errorf("%w: index", onepdf.ErrArgument)
		}
		if err := doc.InsertBlankPage(*a.Index, a.Width, a.Height); err != nil {
			return err
		}
		report["index"] = *a.Index
	case "remove_page":
		if a.Index == nil {
			return fmt.Errorf("%w: index", onepdf.ErrArgument)
		}
		return doc.RemovePage(*a.Index)
	case "report_doc":
		report["page_count"] = doc.PageCount()
		report["editable"] = doc.Editable()
		report["encrypted"] = doc.Encrypted()
		report["revisions"] = len(doc.Revisions())
		if v := doc.Version(); v != (onepdf.Version{}) {
			report["version"] = v.String()
		}
	default:
		return s.pageStep(&a, raw, report)
	}
	return nil
}

func (s *writeScript) edit(a *stepArgs) error {
	t, err := s.walk(a.Target)
	if err != nil {
		return err
	}
	val, _, err := a.val(s)
	if err != nil {
		return err
	}
	idx := 0
	if a.Index != nil {
		idx = *a.Index
	}
	dictOf := func() (*onepdf.Dict, error) {
		switch x := t.(type) {
		case *onepdf.Dict:
			return x, nil
		case *onepdf.Stream:
			return x.Dict(), nil
		}
		return nil, fmt.Errorf("%w: the target is not a dictionary", onepdf.ErrArgument)
	}
	arrayOf := func() (*onepdf.Array, error) {
		if x, ok := t.(*onepdf.Array); ok {
			return x, nil
		}
		return nil, fmt.Errorf("%w: the target is not an array", onepdf.ErrArgument)
	}
	switch a.Action {
	case "dict_set":
		d, err := dictOf()
		if err != nil {
			return err
		}
		return d.Set(unescapeName(a.Key), val)
	case "dict_remove":
		d, err := dictOf()
		if err != nil {
			return err
		}
		return d.Delete(unescapeName(a.Key))
	case "array_append", "array_insert", "array_set", "array_remove", "array_clear":
		arr, err := arrayOf()
		if err != nil {
			return err
		}
		switch a.Action {
		case "array_append":
			return arr.Append(val)
		case "array_insert":
			return arr.Insert(idx, val)
		case "array_set":
			return arr.SetAt(idx, val)
		case "array_remove":
			return arr.RemoveAt(idx)
		}
		return arr.Clear()
	}
	return errUnsupportedStep("edit " + a.Action)
}

// ---- saving ---------------------------------------------------------------------------------------

func foldASCII(s string) string {
	b := []byte(s)
	for i, c := range b {
		if c >= 'A' && c <= 'Z' {
			b[i] = c + 32
		}
	}
	return string(b)
}

var permissionNames = map[string]onepdf.Permissions{
	"print": onepdf.PermPrint, "modifycontents": onepdf.PermModify, "copycontent": onepdf.PermCopy,
	"modifyannotations": onepdf.PermAnnotate, "fillforms": onepdf.PermFillForms,
	"extractforaccessibility": onepdf.PermAccessibility, "assembledocument": onepdf.PermAssemble,
	"printhighquality": onepdf.PermPrintHighQuality, "none": 0, "all": onepdf.PermissionsAll,
}

func parsePermissions(raw json.RawMessage) (onepdf.Permissions, error) {
	var n json.Number
	if json.Unmarshal(raw, &n) == nil {
		i, err := n.Int64()
		return onepdf.Permissions(uint32(int32(i))), err
	}
	var names []string
	if err := json.Unmarshal(raw, &names); err != nil {
		return 0, err
	}
	var p onepdf.Permissions
	for _, nm := range names {
		f, ok := permissionNames[foldASCII(nm)]
		if !ok {
			return 0, fmt.Errorf("permission %q", nm)
		}
		p |= f
	}
	return p, nil
}

// saveOptions reads args.save.options. A refusal that the Go API cannot even express (encryption "set"
// with no settings) is reported as the argument failure it is.
func saveOptions(raw json.RawMessage) ([]onepdf.SaveOption, error) {
	var o struct {
		Compress      *bool           `json:"compress"`
		ObjectStreams *bool           `json:"object_streams"`
		XRef          string          `json:"xref"`
		MinVersion    string          `json:"minimum_version"`
		DocumentID    string          `json:"document_id"`
		Encryption    string          `json:"encryption"`
		NewEncryption json.RawMessage `json:"new_encryption"`
	}
	if len(raw) > 0 {
		if err := json.Unmarshal(raw, &o); err != nil {
			return nil, err
		}
	}
	var opts []onepdf.SaveOption
	if o.Compress != nil {
		opts = append(opts, onepdf.WithCompressedStreams(*o.Compress))
	}
	if o.ObjectStreams != nil {
		opts = append(opts, onepdf.WithObjectStreams(*o.ObjectStreams))
	}
	switch o.XRef {
	case "table":
		opts = append(opts, onepdf.WithXRefFormat(onepdf.XRefTable))
	case "stream":
		opts = append(opts, onepdf.WithXRefFormat(onepdf.XRefStream))
	}
	if o.MinVersion != "" {
		v, err := onepdf.ParseVersion(o.MinVersion)
		if err != nil {
			return nil, err
		}
		opts = append(opts, onepdf.WithMinimumVersion(v))
	}
	if o.DocumentID != "" {
		id, err := hex.DecodeString(o.DocumentID)
		if err != nil {
			return nil, err
		}
		opts = append(opts, onepdf.WithDocumentID(id))
	}
	switch o.Encryption {
	case "", "keep":
	case "remove":
		opts = append(opts, onepdf.WithoutEncryption())
	case "set":
		if len(o.NewEncryption) == 0 {
			return nil, fmt.Errorf("%w: encryption set needs settings", onepdf.ErrArgument)
		}
		var n struct {
			Cipher          string          `json:"cipher"`
			User            string          `json:"user"`
			Owner           string          `json:"owner"`
			Permissions     json.RawMessage `json:"permissions"`
			EncryptMetadata *bool           `json:"encrypt_metadata"`
		}
		if err := json.Unmarshal(o.NewEncryption, &n); err != nil {
			return nil, err
		}
		c := onepdf.CipherAES256
		switch n.Cipher {
		case "", "aes256":
		case "aes128":
			c = onepdf.CipherAES128
		case "rc4":
			c = onepdf.CipherRC4
		case "none":
			c = onepdf.CipherNone
		default:
			return nil, fmt.Errorf("%w: cipher %s", onepdf.ErrArgument, n.Cipher)
		}
		var eo []onepdf.EncryptOption
		if len(n.Permissions) > 0 && string(n.Permissions) != "null" {
			p, err := parsePermissions(n.Permissions)
			if err != nil {
				return nil, fmt.Errorf("%w: %v", onepdf.ErrArgument, err)
			}
			eo = append(eo, onepdf.WithPermissions(p))
		}
		if n.EncryptMetadata != nil && !*n.EncryptMetadata {
			eo = append(eo, onepdf.WithClearMetadata())
		}
		opts = append(opts, onepdf.WithEncryption(c, n.User, n.Owner, eo...))
	default:
		return nil, fmt.Errorf("%w: encryption %s", onepdf.ErrArgument, o.Encryption)
	}
	return opts, nil
}

func (s *writeScript) saveAll(stepCount int) ([]string, result) {
	outputs := []string{}
	var save struct {
		Mode    string          `json:"mode"`
		Options json.RawMessage `json:"options"`
		Times   int             `json:"times"`
	}
	json.Unmarshal(s.args["save"], &save)
	if save.Mode == "" {
		save.Mode = "full"
	}
	if save.Mode == "none" {
		return outputs, nil
	}
	if save.Times <= 0 {
		save.Times = 1
	}
	docs := s.parts
	if docs == nil {
		docs = []*onepdf.Document{s.doc}
	}
	for k := 0; k < save.Times; k++ {
		for _, doc := range docs {
			opts, err := saveOptions(save.Options)
			if err == nil {
				var buf bytes.Buffer
				if save.Mode == "incremental" {
					err = doc.SaveIncremental(&buf, opts...)
				} else {
					err = doc.Save(&buf, opts...)
				}
				if err == nil {
					outputs = append(outputs, base64.StdEncoding.EncodeToString(buf.Bytes()))
					continue
				}
			}
			kind, ok := failureKind(err)
			if !ok {
				return nil, result{"status": "crash", "detail": "save: " + err.Error()}
			}
			s.fail(stepCount, kind, err)
		}
	}
	return outputs, nil
}
