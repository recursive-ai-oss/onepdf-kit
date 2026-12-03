package main

import (
	"encoding/json"

	"recursiveai.org/go/onepdf"
)

func init() {
	register(&operation{name: "resolve", run: opResolve})
}

// opResolve answers lookups: references (`resolve`), a dictionary key of an object (`get`) and objects by number (`objects`).
func opResolve(c *call) result {
	doc, closeFn, err := openFrom(c.input, nil)
	if err != nil {
		return fromError(err)
	}
	defer closeFn()
	res := result{}
	var refs [][2]int
	if json.Unmarshal(c.req.Args["resolve"], &refs) == nil && refs != nil {
		out := []any{}
		for _, r := range refs {
			out = append(out, canon(doc.Resolve(onepdf.Ref{Number: r[0], Generation: r[1]})))
		}
		res["resolved"] = out
	}
	var gets [][]json.RawMessage
	if json.Unmarshal(c.req.Args["get"], &gets) == nil && gets != nil {
		out := []any{}
		for _, g := range gets {
			var num int
			var key string
			if len(g) != 2 || json.Unmarshal(g[0], &num) != nil || json.Unmarshal(g[1], &key) != nil {
				out = append(out, nil)
				continue
			}
			obj, _ := doc.Object(num)
			if d, ok := obj.(*onepdf.Dict); ok {
				out = append(out, canon(d.Get(key)))
			} else {
				out = append(out, nil)
			}
		}
		res["got"] = out
	}
	var nums []int
	if json.Unmarshal(c.req.Args["objects"], &nums) == nil && nums != nil {
		out := []any{}
		for _, n := range nums {
			obj, _ := doc.Object(n)
			out = append(out, canon(obj))
		}
		res["objects"] = out
	}
	return res
}
