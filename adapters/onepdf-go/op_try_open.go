package main

import (
	"errors"

	"recursiveai.org/go/onepdf"
)

func init() {
	register(&operation{name: "try_open", caps: []string{"try_open:path", "try_open:bytes", "try_open:stream", "try_open:nonseekable", "try_open:limits"}, run: opTryOpen})
}

// opTryOpen reports whether the file opens and, if not, the error's category and where it was found (-1 when unknown).
func opTryOpen(c *call) result {
	doc, closeFn, err := openFrom(c.input, c.req.Args)
	if err != nil {
		e := map[string]any{"category": errCategory(err), "message": err.Error(), "object_number": -1, "offset": -1}
		var fe *onepdf.FormatError
		if errors.As(err, &fe) {
			e["object_number"], e["offset"] = fe.Object, fe.Offset
		}
		return result{"opened": false, "error": e}
	}
	closeFn()
	_ = doc
	return result{"opened": true}
}
