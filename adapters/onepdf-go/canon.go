package main

import (
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"runtime/debug"
	"strings"

	"recursiveai.org/go/onepdf"
)

func libraryVersion() string {
	if bi, ok := debug.ReadBuildInfo(); ok {
		for _, d := range bi.Deps {
			if d.Path == "recursiveai.org/go/onepdf" && d.Version != "" && d.Version != "(devel)" {
				return d.Version
			}
		}
	}
	return "0.0.0-dev"
}

// errCategory maps a library error to the kit's error categories (docs/canonical-json.md).
func errCategory(err error) string {
	switch {
	case errors.Is(err, onepdf.ErrFormat):
		return "format"
	case errors.Is(err, onepdf.ErrLimit):
		return "limit"
	case errors.Is(err, onepdf.ErrPassword):
		return "password"
	case errors.Is(err, onepdf.ErrEncryption):
		return "encryption"
	case errors.Is(err, onepdf.ErrSourceChanged):
		return "source_changed"
	}
	return "other"
}

func fromError(err error) result {
	r := errorResult(errCategory(err), err.Error())
	var fe *onepdf.FormatError
	if errors.As(err, &fe) {
		e := r["error"].(map[string]any)
		e["object_number"], e["offset"] = fe.Object, fe.Offset
	}
	return r
}

// canonName writes a name as docs/canonical-json.md asks: bytes outside 0x21-0x7E, delimiters and # as #XX.
func canonName(s string) string {
	var sb strings.Builder
	for i := 0; i < len(s); i++ {
		c := s[i]
		if c < 0x21 || c > 0x7e || strings.IndexByte("()<>[]{}/%#", c) >= 0 {
			fmt.Fprintf(&sb, "#%02X", c)
		} else {
			sb.WriteByte(c)
		}
	}
	return sb.String()
}

func sha(b []byte) string {
	h := sha256.Sum256(b)
	return hex.EncodeToString(h[:])
}

// canon converts an object to its canonical JSON value.
func canon(o onepdf.Object) any {
	switch v := o.(type) {
	case nil:
		return nil
	case onepdf.Bool:
		return bool(v)
	case onepdf.Int:
		return int64(v)
	case onepdf.Real:
		return map[string]any{"real": float64(v)}
	case onepdf.String:
		return map[string]any{"string": hex.EncodeToString([]byte(v))}
	case onepdf.Name:
		return map[string]any{"name": canonName(string(v))}
	case onepdf.Ref:
		return map[string]any{"ref": []int{v.Number, v.Generation}}
	case *onepdf.Array:
		items := make([]any, 0, v.Len())
		for _, x := range v.All() {
			items = append(items, canon(x))
		}
		return items
	case *onepdf.Dict:
		return map[string]any{"dict": dictBody(v)}
	case *onepdf.Stream:
		return map[string]any{"stream": streamBody(v)}
	}
	return nil
}

// dictBody is a dictionary's entries as a JSON object; entries with a null value are left out.
func dictBody(d *onepdf.Dict) map[string]any {
	m := map[string]any{}
	for k, v := range d.All() {
		if v != nil {
			m[canonName(k)] = canon(v)
		}
	}
	return m
}

// dataFor holds the object numbers whose decoded bytes the request wants whole (args.data_for).
var dataFor = map[int]bool{}

func streamBody(s *onepdf.Stream) map[string]any {
	out := map[string]any{"dict": dictBody(s.Dict())}
	filters := []string{}
	for _, f := range s.Filters() {
		filters = append(filters, string(f.Name))
	}
	out["filters"] = filters
	raw, err := s.Raw()
	if err != nil {
		out["raw"] = map[string]any{"error": errCategory(err)}
	} else {
		out["raw"] = withData(map[string]any{"length": len(raw), "sha256": sha(raw)}, raw)
	}
	data, rest, err := s.DecodePartial()
	// Damaged filter data keeps the part that decoded and is not an error (docs/suite-repair.md);
	// only a limit, or damage that left nothing, is reported as one.
	if err != nil && errors.Is(err, onepdf.ErrFormat) && len(data) > 0 {
		err = nil
	}
	switch {
	case err != nil:
		out["decoded"] = map[string]any{"error": errCategory(err)}
	default:
		d := map[string]any{"length": len(data), "sha256": sha(data)}
		if dataFor[s.Ref().Number] && len(data) <= 1<<20 {
			d["data"] = base64.StdEncoding.EncodeToString(data)
		} else {
			d = withData(d, data)
		}
		out["decoded"] = d
		if len(rest) > 0 {
			out["undecoded_filter"] = string(rest[0].Name)
		}
	}
	return out
}

// withData adds the bytes (base64) to a length-and-hash entry when they are short, to make a failure readable.
func withData(m map[string]any, b []byte) map[string]any {
	if len(b) <= 4096 {
		m["data"] = base64.StdEncoding.EncodeToString(b)
	}
	return m
}

// argInt reads an integer argument, or def when it is absent.
func argInt(args map[string]json.RawMessage, key string, def int64) int64 {
	raw, ok := args[key]
	if !ok {
		return def
	}
	var n json.Number
	if json.Unmarshal(raw, &n) != nil {
		return def
	}
	if i, err := n.Int64(); err == nil {
		return i
	}
	if f, err := n.Float64(); err == nil {
		return int64(f)
	}
	return def
}

func argString(args map[string]json.RawMessage, key string) string {
	var s string
	if raw, ok := args[key]; ok {
		json.Unmarshal(raw, &s)
	}
	return s
}

// tempFile writes data to a file in a fresh temporary directory and returns its path and a cleanup.
func tempFile(data []byte) (string, func(), error) {
	dir, err := os.MkdirTemp("", "onepdf-kit-")
	if err != nil {
		return "", nil, err
	}
	path := dir + "/input.pdf"
	if err := os.WriteFile(path, data, 0o600); err != nil {
		os.RemoveAll(dir)
		return "", nil, err
	}
	return path, func() { os.RemoveAll(dir) }, nil
}
