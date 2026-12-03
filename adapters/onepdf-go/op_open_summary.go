package main

func init() {
	register(&operation{name: "open_summary", caps: []string{"open_summary:path", "open_summary:bytes", "open_summary:stream", "open_summary:nonseekable"}, run: opOpenSummary})
}

func opOpenSummary(c *call) result {
	doc, closeFn, err := openFrom(c.input, c.req.Args)
	if err != nil {
		return fromError(err)
	}
	defer closeFn()
	res := result{
		"object_count": doc.ObjectCount(), "page_count": doc.PageCount(), "revisions": doc.RevisionCount(),
		"trailer": dictBody(doc.Trailer()), "catalog": map[string]any{},
	}
	if cat := doc.Catalog(); cat != nil {
		res["catalog"] = dictBody(cat)
	}
	if v := doc.Version(); v != "" {
		res["version"] = v
	} else {
		res["version"] = nil
	}
	return res
}
