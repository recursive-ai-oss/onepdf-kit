package main

import (
	"sort"

	"recursiveai.org/go/onepdf"
)

func sortStrings(s []string) { sort.Strings(s) }

// extractFromDocument reads pages from the input document. Page text needs the
// content interpreter, which this build of the library does not have yet.
func extractFromDocument(c *call, via string, opts []onepdf.TextOption, jsonOpts []onepdf.TextJSONOption, pages *[]*onepdf.PageText, count **int) result {
	return unsupported("page text extraction needs the content interpreter")
}
