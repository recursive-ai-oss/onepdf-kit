package main

import (
	"io"

	"recursiveai.org/go/onepdf"
)

func init() {
	register(&operation{name: "open_read", caps: []string{"open_read:edit"}, run: opOpenRead})
}

// opOpenRead reports the original bytes of the document after the edit the case asks for: an
// edit never changes what Source returns.
func opOpenRead(c *call) result {
	edit := argString(c.req.Args, "edit")
	var opts []onepdf.Option
	if edit != "" && edit != "none" {
		opts = append(opts, onepdf.WithEditing())
	}
	doc, err := onepdf.OpenBytes(c.input, opts...)
	if err != nil {
		return fromError(err)
	}
	switch edit {
	case "", "none":
	case "set_info":
		err = doc.SetInfo("Title", "Changed after opening")
	case "remove_object":
		err = doc.RemoveObject(int(argInt(c.req.Args, "object", 0)))
	case "set_object":
		err = doc.SetObject(int(argInt(c.req.Args, "object", 0)), onepdf.Int(42))
	default:
		return unsupported("edit " + edit)
	}
	if err != nil {
		return fromError(err)
	}
	b, err := io.ReadAll(doc.Source())
	if err != nil {
		return fromError(err)
	}
	return result{"length": len(b), "sha256": sha(b)}
}
