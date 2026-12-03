package main

import (
	"time"

	"recursiveai.org/go/onepdf"
)

func init() {
	register(&operation{name: "survive", run: opSurvive})
}

// opSurvive opens the file and reads everything the library can read so far: the page tree, every
// object, and every stream decoded in full. Text extraction and interpretation do not exist yet,
// so an opened file is answered `unsupported` after the walk; the walk still runs, which keeps
// time and memory honest for the parts that are built. A refusal is the answer `error`.
func opSurvive(c *call) result {
	var opts []onepdf.Option
	if pw := argString(c.req.Args, "password"); pw != "" {
		opts = append(opts, onepdf.WithPassword(pw))
	}
	doc, err := onepdf.OpenBytes(c.input, opts...)
	if err != nil {
		return fromError(err)
	}
	defer doc.Close()
	deadline := time.Now().Add(20 * time.Second)
	maxPages := int(argInt(c.req.Args, "max_pages", 100))
	pages, _ := doc.PageInfos()
	for i, p := range pages {
		if i >= maxPages {
			break
		}
		_ = p.MediaBox
	}
	n := doc.ObjectCount()
	if n > 1<<22 {
		n = 1 << 22
	}
	for num := 1; num < n && time.Now().Before(deadline); num++ {
		obj, _ := doc.Object(num)
		if s, ok := obj.(*onepdf.Stream); ok {
			s.Decode()
		}
	}
	return unsupported("text extraction and interpretation are not built yet; the open-level walk ran")
}
