package main

import (
	"os"

	"recursiveai.org/go/onepdf"
)

func init() {
	register(&operation{name: "source_changed", run: opSourceChanged})
}

// opSourceChanged opens the file by path, changes it as args.mutation says, then reads the stored
// bytes of the stream args.object. A document must never answer from a file that changed under it.
func opSourceChanged(c *call) result {
	path, cleanup, err := tempFile(c.input)
	if err != nil {
		return result{"status": "crash", "detail": err.Error()}
	}
	defer cleanup()
	doc, err := onepdf.OpenFile(path)
	if err != nil {
		return fromError(err)
	}
	defer doc.Close()
	size := int64(len(c.input))
	switch m := argString(c.req.Args, "mutation"); m {
	case "none":
	case "append":
		f, err := os.OpenFile(path, os.O_APPEND|os.O_WRONLY, 0)
		if err == nil {
			f.WriteString("\n% appended after the document was opened\n")
			f.Close()
		}
	case "truncate":
		os.Truncate(path, size/2)
	case "shorten-by-one":
		os.Truncate(path, size-1)
	default:
		return unsupported("mutation " + m)
	}
	obj, err := doc.Object(int(argInt(c.req.Args, "object", 0)))
	if err != nil {
		return fromError(err)
	}
	s, ok := obj.(*onepdf.Stream)
	if !ok {
		return result{"status": "crash", "detail": "the object is not a stream"}
	}
	raw, err := s.Raw()
	if err != nil {
		return fromError(err)
	}
	return result{"length": len(raw), "sha256": sha(raw)}
}
