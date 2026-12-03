package main

import "io"

func init() {
	register(&operation{name: "open_read", caps: []string{"open_read:edit"}, run: opOpenRead})
}

// opOpenRead reports the original bytes of the document. Edits go through the mutable
// view, which the library does not have yet, so a case that edits first is declined.
func opOpenRead(c *call) result {
	if e := argString(c.req.Args, "edit"); e != "" && e != "none" {
		return unsupported("the library has no editing view yet (edit " + e + ")")
	}
	doc, closeFn, err := openFrom(c.input, nil)
	if err != nil {
		return fromError(err)
	}
	defer closeFn()
	b, err := io.ReadAll(doc.Source())
	if err != nil {
		return fromError(err)
	}
	return result{"length": len(b), "sha256": sha(b)}
}
