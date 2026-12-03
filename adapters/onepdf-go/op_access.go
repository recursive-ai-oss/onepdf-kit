package main

import (
	"encoding/json"
	"fmt"

	"recursiveai.org/go/onepdf"
)

func init() {
	register(&operation{name: "access", caps: []string{"access:revisions"}, run: opAccess})
}

type query struct {
	At       []json.RawMessage `json:"at"`
	Call     string            `json:"call"`
	Key      *string           `json:"key"`
	Index    *int              `json:"index"`
	Default  json.RawMessage   `json:"default"`
	Revision *int              `json:"revision"`
	Ref      []int             `json:"ref"`
}

// target is what a query's `at` path reaches: the value, and the last reference followed to get it.
type target struct {
	obj   onepdf.Object
	ident onepdf.Ref
}

func opAccess(c *call) result {
	doc, closeFn, err := openFrom(c.input, nil)
	if err != nil {
		return fromError(err)
	}
	defer closeFn()
	var qs []json.RawMessage
	json.Unmarshal(c.req.Args["queries"], &qs)
	answers := []any{}
	for _, raw := range qs {
		var q query
		if err := json.Unmarshal(raw, &q); err != nil {
			return result{"status": "crash", "detail": err.Error()}
		}
		answers = append(answers, answer(doc, &q))
	}
	return result{"answers": answers}
}

func answer(doc *onepdf.Document, q *query) any {
	if q.Call == "resolve" {
		ref := onepdf.Ref{Number: q.Ref[0], Generation: q.Ref[1]}
		if q.Revision != nil {
			return canon(revisionAt(doc, *q.Revision).Resolve(ref))
		}
		return canon(doc.Resolve(ref))
	}
	t := walk(doc, q)
	if q.Call == "identity" {
		return identity(doc, q, t.ident)
	}
	var dict *onepdf.Dict
	var arr *onepdf.Array
	switch v := t.obj.(type) {
	case *onepdf.Dict:
		dict = v
	case *onepdf.Stream:
		dict = v.Dict()
	case *onepdf.Array:
		arr = v
	}
	key := ""
	if q.Key != nil {
		key = *q.Key
	}
	idx := -1
	if q.Index != nil {
		idx = *q.Index
	}
	// get reads the element the query names, resolved or as stored.
	get := func(resolved bool) onepdf.Object {
		switch {
		case dict != nil && q.Key != nil:
			if resolved {
				return dict.Get(key)
			}
			return dict.Raw(key)
		case arr != nil && q.Index != nil:
			if resolved {
				return arr.Get(idx)
			}
			return arr.Raw(idx)
		}
		return nil
	}
	defInt := func() int64 { n, _ := json.Number(q.Default).Int64(); return n }
	defReal := func() float64 { f, _ := json.Number(q.Default).Float64(); return f }
	defBool := func() bool { return string(q.Default) == "true" }
	switch q.Call {
	case "get", "item":
		return canon(get(true))
	case "raw":
		return canon(get(false))
	case "int":
		if dict != nil {
			return dict.IntOr(key, defInt())
		}
		if arr != nil {
			return arr.Int(idx, defInt())
		}
		return defInt()
	case "real":
		if dict != nil {
			return map[string]any{"real": dict.RealOr(key, defReal())}
		}
		if arr != nil {
			return map[string]any{"real": arr.Real(idx, defReal())}
		}
		return map[string]any{"real": defReal()}
	case "bool":
		if dict != nil {
			return dict.BoolOr(key, defBool())
		}
		return defBool()
	case "name":
		var n onepdf.Name
		var ok bool
		if dict != nil {
			n, ok = dict.Name(key)
		} else if arr != nil {
			n, ok = arr.Name(idx)
		}
		if !ok {
			return nil
		}
		return canon(n)
	case "string":
		if dict != nil {
			if s, ok := dict.Text(key); ok {
				return canon(s)
			}
		}
		return nil
	case "array":
		if dict != nil {
			if a := dict.Array(key); a != nil {
				return canon(a)
			}
		}
		return nil
	case "dict":
		if dict != nil {
			if d := dict.Dict(key); d != nil {
				return canon(d)
			}
		}
		return nil
	case "stream":
		if dict != nil {
			if s := dict.Stream(key); s != nil {
				return canon(s)
			}
		}
		return nil
	case "has":
		return dict != nil && dict.Has(key)
	case "keys":
		out := []any{}
		if dict != nil {
			for _, k := range dict.Keys() {
				out = append(out, canonName(k))
			}
		}
		return out
	case "entries":
		out := []any{}
		if dict != nil {
			for k, v := range dict.All() {
				out = append(out, []any{canonName(k), canon(v)})
			}
		}
		return out
	case "count":
		if dict != nil {
			return dict.Len()
		}
		return arr.Len()
	case "items":
		out := []any{}
		if arr != nil {
			for _, v := range arr.Resolved() {
				out = append(out, canon(v))
			}
		}
		return out
	}
	return fmt.Sprintf("unknown call %q", q.Call)
}

// walk follows q.At: an object number, "trailer" or "catalog", then dictionary keys (or
// {"dictionary": key}) and array indexes, each through the resolving getter.
func walk(doc *onepdf.Document, q *query) target {
	var t target
	if len(q.At) == 0 {
		return t
	}
	var rev onepdf.Revision
	hasRev := q.Revision != nil
	if hasRev {
		rev = revisionAt(doc, *q.Revision)
	}
	var first any
	json.Unmarshal(q.At[0], &first)
	switch f := first.(type) {
	case string:
		trailer := doc.Trailer()
		if hasRev {
			trailer = rev.Trailer()
		}
		if f == "trailer" {
			t.obj = trailer
		} else {
			t.obj = trailer.Get("Root")
			if r, ok := trailer.Raw("Root").(onepdf.Ref); ok {
				t.ident = r
			}
		}
	case float64:
		num := int(f)
		var obj onepdf.Object
		var e onepdf.XRefEntry
		if hasRev {
			obj, _ = rev.Object(num)
			e, _ = rev.Lookup(num)
		} else {
			obj, _ = doc.Object(num)
			e, _ = doc.XRef(num)
		}
		t.obj = obj
		if obj != nil {
			t.ident = onepdf.Ref{Number: num, Generation: e.Generation}
		}
	}
	for _, step := range q.At[1:] {
		var dict *onepdf.Dict
		var arr *onepdf.Array
		switch v := t.obj.(type) {
		case *onepdf.Dict:
			dict = v
		case *onepdf.Stream:
			dict = v.Dict()
		case *onepdf.Array:
			arr = v
		}
		var s any
		json.Unmarshal(step, &s)
		var raw, next onepdf.Object
		switch k := s.(type) {
		case string:
			if dict != nil {
				raw, next = dict.Raw(k), dict.Get(k)
			}
		case float64:
			if arr != nil {
				raw, next = arr.Raw(int(k)), arr.Get(int(k))
			}
		case map[string]any:
			if key, ok := k["dictionary"].(string); ok && dict != nil {
				raw = dict.Raw(key)
				if d := dict.Dict(key); d != nil {
					next = d
				}
			}
		}
		t.ident = onepdf.Ref{}
		if r, ok := raw.(onepdf.Ref); ok {
			t.ident = r
		}
		t.obj = next
	}
	return t
}

func identity(doc *onepdf.Document, q *query, ref onepdf.Ref) any {
	if ref.IsZero() {
		return map[string]any{"ref": nil, "container": -1, "offset": -1}
	}
	var e onepdf.XRefEntry
	var ok bool
	if q.Revision != nil {
		e, ok = revisionAt(doc, *q.Revision).Lookup(ref.Number)
	} else {
		e, ok = doc.XRef(ref.Number)
	}
	out := map[string]any{"ref": []int{ref.Number, ref.Generation}, "container": -1, "offset": -1}
	if ok {
		switch e.Kind {
		case onepdf.EntryInUse:
			out["offset"] = e.Offset
		case onepdf.EntryCompressed:
			out["container"] = e.Container
		}
	}
	return out
}

// revisionAt returns revision i; the cases only name revisions that exist.
func revisionAt(doc *onepdf.Document, i int) onepdf.Revision {
	return doc.Revisions()[i]
}
