package main

import (
	"bytes"
	"encoding/json"
	"io"

	"recursiveai.org/go/onepdf"
)

// limitsFromArgs reads args.limits, whose keys are the library's Limits field names.
func limitsFromArgs(args map[string]json.RawMessage) onepdf.Limits {
	var l onepdf.Limits
	raw, ok := args["limits"]
	if !ok {
		return l
	}
	var m map[string]int64
	if json.Unmarshal(raw, &m) != nil {
		return l
	}
	for k, v := range m {
		switch k {
		case "MaxObjects":
			l.MaxObjects = int(v)
		case "MaxDecodedStream":
			l.MaxDecodedStream = v
		case "MaxExpansionRatio":
			l.MaxExpansionRatio = v
		case "MaxNesting":
			l.MaxNesting = int(v)
		case "MaxRecursion":
			l.MaxRecursion = int(v)
		case "MaxOperators":
			l.MaxOperators = int(v)
		case "MaxFunctionOps":
			l.MaxFunctionOps = int(v)
		case "MaxImagePixels":
			l.MaxImagePixels = v
		case "MaxMetadata":
			l.MaxMetadata = v
		}
	}
	return l
}

// onlyReader hides every method but Read, so the library sees a stream that cannot seek.
type onlyReader struct{ r io.Reader }

func (o onlyReader) Read(p []byte) (int, error) { return o.r.Read(p) }

// openFrom opens data the way args.source says: bytes (default), path, stream (a seekable reader)
// or nonseekable. The cleanup releases the temporary file of a path source.
func openFrom(data []byte, args map[string]json.RawMessage) (*onepdf.Document, func(), error) {
	opts := []onepdf.Option{}
	if _, ok := args["limits"]; ok {
		opts = append(opts, onepdf.WithLimits(limitsFromArgs(args)))
	}
	if pw := argString(args, "password"); pw != "" {
		opts = append(opts, onepdf.WithPassword(pw))
	}
	nop := func() {}
	switch argString(args, "source") {
	case "path":
		path, cleanup, err := tempFile(data)
		if err != nil {
			return nil, nop, err
		}
		doc, err := onepdf.OpenFile(path, opts...)
		if err != nil {
			cleanup()
			return nil, nop, err
		}
		return doc, func() { doc.Close(); cleanup() }, nil
	case "stream":
		doc, err := onepdf.Open(bytes.NewReader(data), int64(len(data)), opts...)
		return doc, nop, err
	case "nonseekable":
		doc, err := onepdf.OpenReader(onlyReader{bytes.NewReader(data)}, opts...)
		return doc, nop, err
	}
	doc, err := onepdf.OpenBytes(data, opts...)
	return doc, nop, err
}
