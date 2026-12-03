package main

import (
	"encoding/base64"
	"encoding/json"

	"recursiveai.org/go/onepdf"
)

func init() {
	register(&operation{name: "dump", caps: []string{"dump:revisions"}, run: opDump})
}

// objectsIn lists the objects in the probe range as of one revision (or the newest when rev is nil).
func objectsIn(doc *onepdf.Document, rev *onepdf.Revision, first, last int) []any {
	out := []any{}
	for n := first; n <= last; n++ {
		var obj onepdf.Object
		var entry onepdf.XRefEntry
		var ok bool
		if rev != nil {
			obj, _ = rev.Object(n)
			entry, ok = rev.Lookup(n)
		} else {
			obj, _ = doc.Object(n)
			entry, ok = doc.XRef(n)
		}
		if obj == nil || !ok || entry.Kind == onepdf.EntryFree {
			continue
		}
		e := map[string]any{"number": n, "generation": entry.Generation, "offset": -1, "container": -1, "value": canon(obj)}
		if entry.Kind == onepdf.EntryInUse {
			e["offset"] = entry.Offset
		} else {
			e["container"] = entry.Container
		}
		out = append(out, e)
	}
	return out
}

func opDump(c *call) result {
	var probe []int
	json.Unmarshal(c.req.Args["probe"], &probe)
	if len(probe) != 2 {
		return result{"status": "crash", "detail": "args.probe must be [first, last]"}
	}
	var open map[string]json.RawMessage
	json.Unmarshal(c.req.Args["open"], &open)
	if open == nil {
		open = map[string]json.RawMessage{}
	}
	if pw := argString(c.req.Args, "open.password"); pw != "" {
		open["password"], _ = json.Marshal(pw)
	}
	clear(dataFor)
	var wanted []int
	json.Unmarshal(c.req.Args["data_for"], &wanted)
	for _, n := range wanted {
		dataFor[n] = true
	}
	doc, closeFn, err := openFrom(c.input, open)
	if err != nil {
		return fromError(err)
	}
	defer closeFn()
	res := result{"encrypted": doc.Encrypted(), "trailer": dictBody(doc.Trailer()), "objects": objectsIn(doc, nil, probe[0], probe[1])}
	if v := doc.Version(); v != (onepdf.Version{}) {
		res["version"] = v.String()
	} else {
		res["version"] = nil
	}
	var dataFor []int
	json.Unmarshal(c.req.Args["data_for"], &dataFor)
	if len(dataFor) > 0 {
		res["objects"] = withPartialData(doc, res["objects"].([]any), dataFor)
	}
	var want bool
	json.Unmarshal(c.req.Args["revisions"], &want)
	if want {
		revs := []any{}
		for _, r := range doc.Revisions() {
			r := r
			revs = append(revs, map[string]any{
				"index": r.Index(), "xref_offset": r.XRefOffset(), "xref_stream": r.IsXRefStream(),
				"end_offset": r.EndOffset(), "page_count": r.PageCount(), "trailer": dictBody(r.Trailer()),
				"objects": objectsIn(doc, &r, probe[0], probe[1]),
			})
		}
		res["revisions"] = revs
	}
	return res
}

// withPartialData answers, for the streams named in data_for, what the filters decoded before a
// damage stopped them: the case judges the bytes up to the damage, not the damage. Without damage
// the decoded entry is as it was.
func withPartialData(doc *onepdf.Document, objs []any, nums []int) []any {
	for _, o := range objs {
		e := o.(map[string]any)
		n := e["number"].(int)
		listed := false
		for _, x := range nums {
			listed = listed || x == n
		}
		if !listed {
			continue
		}
		obj, _ := doc.Object(n)
		s, ok := obj.(*onepdf.Stream)
		if !ok {
			continue
		}
		data, _, err := s.DecodePartial()
		if err != nil && len(data) == 0 {
			continue
		}
		body := e["value"].(map[string]any)["stream"].(map[string]any)
		entry := map[string]any{"length": len(data), "sha256": sha(data)}
		if len(data) <= 8<<20 {
			entry["data"] = base64.StdEncoding.EncodeToString(data)
		}
		body["decoded"] = entry
	}
	return objs
}
