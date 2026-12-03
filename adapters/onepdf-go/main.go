// Command adapter is the onepdf-go side of the onepdf kit: it reads JSON Lines requests on
// standard input, runs them through the library's public API and answers on standard output
// (docs/adapter-protocol.md). It never sees an expectation.
package main

import (
	"bufio"
	"bytes"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"runtime/debug"
	"sort"
)

// request is one line from the kit.
type request struct {
	Type   string                     `json:"type"`
	ID     string                     `json:"id"`
	Op     string                     `json:"op"`
	Input  string                     `json:"input"`
	Inputs map[string]string          `json:"inputs"`
	Args   map[string]json.RawMessage `json:"args"`
}

// result is what an operation returns: fields for an ok answer, or one of the other statuses.
type result map[string]any

// operation is one registered op. Each op_<name>.go fills the registry from init.
type operation struct {
	name string
	// caps are the extra capabilities (`<op>:<name>`) the operation declares.
	caps []string
	run  func(r *call) result
}

var registry = map[string]*operation{}

func register(op *operation) { registry[op.name] = op }

// call carries a decoded request to an operation.
type call struct {
	req   *request
	input []byte
}

func errorResult(category, message string) result {
	return result{"status": "error", "error": map[string]any{"category": category, "message": message}}
}

func unsupported(reason string) result {
	return result{"status": "unsupported", "reason": reason}
}

func main() {
	in := bufio.NewReaderSize(os.Stdin, 1<<20)
	out := bufio.NewWriterSize(os.Stdout, 1<<16)
	for {
		line, err := readLine(in)
		if len(bytes.TrimSpace(line)) > 0 {
			if done := handle(line, out); done {
				out.Flush()
				return
			}
			out.Flush()
		}
		if err != nil {
			return
		}
	}
}

// readLine reads one whole line however long it is.
func readLine(r *bufio.Reader) ([]byte, error) {
	var line []byte
	for {
		chunk, isPrefix, err := r.ReadLine()
		line = append(line, chunk...)
		if err != nil {
			return line, err
		}
		if !isPrefix {
			return line, nil
		}
	}
}

func handle(line []byte, out io.Writer) (done bool) {
	var req request
	dec := json.NewDecoder(bytes.NewReader(line))
	dec.UseNumber()
	if err := dec.Decode(&req); err != nil {
		writeJSON(out, map[string]any{"type": "error", "detail": err.Error()})
		return false
	}
	switch req.Type {
	case "hello":
		writeJSON(out, hello())
	case "bye":
		return true
	case "run":
		res := runOne(&req)
		res["id"] = req.ID
		writeJSON(out, res)
	}
	return false
}

func hello() map[string]any {
	var caps []string
	for name, op := range registry {
		caps = append(caps, name)
		caps = append(caps, op.caps...)
	}
	sort.Strings(caps)
	return map[string]any{"type": "hello", "protocol": 2, "name": "onepdf-go", "version": libraryVersion(), "language": "go", "capabilities": caps}
}

// runOne answers one request; a panic in the library is a crash of this request only.
func runOne(req *request) (res result) {
	defer func() {
		if r := recover(); r != nil {
			if os.Getenv("ONEPDF_KIT_TRACE") != "" {
				os.Stderr.Write(debug.Stack())
			}
			res = result{"status": "crash", "detail": fmt.Sprintf("panic: %v", r)}
		}
	}()
	op := registry[req.Op]
	if op == nil {
		return unsupported("no operation " + req.Op)
	}
	input, err := base64.StdEncoding.DecodeString(req.Input)
	if err != nil {
		return result{"status": "crash", "detail": "input is not base64"}
	}
	res = op.run(&call{req: req, input: input})
	if _, ok := res["status"]; !ok {
		res["status"] = "ok"
	}
	return res
}

func writeJSON(w io.Writer, v any) {
	b, err := json.Marshal(v)
	if err != nil {
		b, _ = json.Marshal(map[string]any{"type": "error", "detail": err.Error()})
	}
	w.Write(b)
	w.Write([]byte{'\n'})
}
