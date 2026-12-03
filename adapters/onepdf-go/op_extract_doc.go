package main

import (
	"encoding/json"
	"sort"
	"strings"

	"recursiveai.org/go/onepdf"
)

func sortStrings(s []string) { sort.Strings(s) }

// pageList is the `pages` argument, or every page.
func pageList(args map[string]json.RawMessage, count int) []int {
	if raw, ok := args["pages"]; ok {
		var l []int
		if json.Unmarshal(raw, &l) == nil {
			return l
		}
	}
	l := make([]int, count)
	for i := range l {
		l[i] = i
	}
	return l
}

// extractFromDocument reads pages from the input document in the way `via` says.
func extractFromDocument(c *call, via string, opts []onepdf.TextOption, jsonOpts []onepdf.TextJSONOption, pages *[]*onepdf.PageText, count **int) result {
	args := c.req.Args
	doc, closeDoc, err := openFrom(c.input, args)
	if err != nil {
		return fromError(err)
	}
	defer closeDoc()
	fail := func(err error) result {
		if strings.Contains(err.Error(), "needs the page interpreter") {
			return unsupported("page text extraction needs the content interpreter")
		}
		return fromError(err)
	}
	switch via {
	case "page":
		for _, i := range pageList(args, doc.NumPages()) {
			p, err := doc.Page(i)
			if err != nil {
				return fail(err)
			}
			pt, err := p.Text(opts...)
			if err != nil {
				return fail(err)
			}
			*pages = append(*pages, pt)
		}
		if argBool(args, "flag") {
			onepdf.FlagHeadersAndFooters(*pages)
		}
	case "document":
		all, err := doc.Text(opts...)
		if err != nil {
			return fail(err)
		}
		*pages = all
	case "extractor", "try-create", "extractor-document":
		x, err := onepdf.NewTextExtractor(doc, opts...)
		if err != nil {
			return fail(err)
		}
		n := x.PageCount()
		*count = &n
		if via == "extractor-document" {
			all, err := x.All()
			if err != nil {
				return fail(err)
			}
			*pages = all
		} else {
			for _, i := range pageList(args, n) {
				pt, err := x.Page(i)
				if err != nil {
					return fail(err)
				}
				*pages = append(*pages, pt)
			}
		}
	default:
		return unsupported("unknown via " + via)
	}
	// Everything is read while the document is open: page text may re-read its source.
	return extractAnswer(args, *pages, jsonOpts, *count)
}
