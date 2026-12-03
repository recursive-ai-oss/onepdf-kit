package main

import (
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"strings"
	"sync"

	"recursiveai.org/go/onepdf"
	"recursiveai.org/go/onepdf/device"
	"recursiveai.org/go/onepdf/device/displaylist"
)

// The image side of the interpret operation: fixed test decoders, the log of
// what they were asked, and the registry steps with their probe.

type decoderCall struct {
	id  string
	req onepdf.ImageRequest
}

var (
	callsMu sync.Mutex
	calls   []decoderCall
)

func fnv64(b []byte) string {
	h := uint64(14695981039346656037)
	for _, x := range b {
		h = (h ^ uint64(x)) * 1099511628211
	}
	return fmt.Sprintf("%016x", h)
}

type decoderSpec struct {
	ID             string `json:"id"`
	Filter         string `json:"filter"`
	Width          int    `json:"width"`
	Height         int    `json:"height"`
	Components     int    `json:"components"`
	Bits           int    `json:"bits"`
	Samples        string `json:"samples"`
	AdobeTransform *int   `json:"adobe_transform"`
	HasAlpha       bool   `json:"has_alpha"`
}

// fixedDecoder ignores its input and answers the samples the case gives.
type fixedDecoder struct {
	spec    decoderSpec
	samples []byte
}

func newFixed(spec decoderSpec) *fixedDecoder {
	s, _ := hex.DecodeString(strings.ReplaceAll(spec.Samples, " ", ""))
	if spec.Bits == 0 {
		spec.Bits = 8
	}
	return &fixedDecoder{spec, s}
}

func (f *fixedDecoder) DecodeImage(req *onepdf.ImageRequest) (*onepdf.DecodedImage, error) {
	callsMu.Lock()
	r := *req
	r.Data = append([]byte(nil), req.Data...)
	r.Globals = append([]byte(nil), req.Globals...)
	calls = append(calls, decoderCall{f.spec.ID, r})
	callsMu.Unlock()
	out := &onepdf.DecodedImage{Width: f.spec.Width, Height: f.spec.Height, Components: f.spec.Components,
		BitsPerComponent: f.spec.Bits, Samples: f.samples, HasAlpha: f.spec.HasAlpha}
	if f.spec.AdobeTransform != nil {
		out.HasAdobe, out.AdobeTransform = true, *f.spec.AdobeTransform
	}
	return out, nil
}

// registerDecoders puts the case's decoders in the process-wide registry.
func registerDecoders(raw json.RawMessage) error {
	var specs []decoderSpec
	if err := json.Unmarshal(raw, &specs); err != nil {
		return err
	}
	for _, s := range specs {
		if err := onepdf.RegisterImageDecoder(s.Filter, newFixed(s)); err != nil {
			return err
		}
	}
	return nil
}

func decoderCalls() []any {
	callsMu.Lock()
	defer callsMu.Unlock()
	out := []any{}
	for _, c := range calls {
		m := map[string]any{"decoder": c.id, "filter": c.req.Filter, "data_length": len(c.req.Data), "data_fnv": fnv64(c.req.Data),
			"globals_length": len(c.req.Globals), "globals_fnv": fnv64(c.req.Globals),
			"declared_width": c.req.Width, "declared_height": c.req.Height, "declared_bits": c.req.BitsPerComponent}
		if c.req.ColorTransform >= 0 {
			m["color_transform"] = c.req.ColorTransform
		}
		out = append(out, m)
	}
	return out
}

// imageTee records into a display list and remembers each image's name, so
// a probe can ask the page's resources for the same streams again.
type imageTee struct {
	*displaylist.Recorder
	names []string
}

func (t *imageTee) DrawImage(img *device.Image, st *device.State) {
	t.names = append(t.names, img.Name)
	t.Recorder.DrawImage(img, st)
}

func registryOps(data []byte, pg *onepdf.Page, names []string, raw json.RawMessage) []any {
	var ops []struct {
		Op      string       `json:"op"`
		Target  string       `json:"target"`
		Filter  string       `json:"filter"`
		To      string       `json:"to"`
		Decoder *decoderSpec `json:"decoder"`
		Prefer  bool         `json:"prefer_encoded"`
	}
	_ = json.Unmarshal(raw, &ops)
	regs := map[string]*onepdf.ImageDecoders{"default": onepdf.DefaultImageDecoders()}
	out := []any{}
	for _, op := range ops {
		target := op.Target
		if target == "" {
			target = "default"
		}
		res := map[string]any{"op": op.Op}
		reg := regs[target]
		switch op.Op {
		case "register":
			var d onepdf.ImageDecoder
			if op.Decoder != nil {
				d = newFixed(*op.Decoder)
			}
			if err := reg.Register(op.Filter, d); errors.Is(err, onepdf.ErrNotImageCodec) {
				res["error"] = "argument"
			}
		case "unregister":
			res["removed"] = reg.Unregister(op.Filter)
		case "clone":
			regs[op.To] = reg.Clone()
		case "has":
			res["present"] = reg.Has(op.Filter)
		case "probe":
			res["images"] = probeImages(data, pg.Index(), names, reg, op.Prefer)
		}
		out = append(out, res)
	}
	return out
}

func probeImages(data []byte, page int, names []string, reg *onepdf.ImageDecoders, prefer bool) []any {
	images := []any{}
	doc, err := onepdf.OpenBytes(data, onepdf.WithImageDecoders(reg))
	if err != nil {
		return images
	}
	defer doc.Close()
	pg, err := doc.Page(page)
	if err != nil {
		return images
	}
	for _, name := range names {
		stm := pg.Resources().Dict("XObject").Stream(name)
		if stm == nil {
			continue
		}
		res := pg.Resources()
		img, err := stm.DecodeImage(onepdf.ImageOptions{PreferEncoded: prefer, Resources: func(n onepdf.Name) onepdf.Object {
			return res.Dict("ColorSpace").Get(string(n))
		}})
		m := map[string]any{"name": name}
		if err != nil || img.Kind == onepdf.ImageNone {
			m["none"] = true
			images = append(images, m)
			continue
		}
		decoded := img.Kind == onepdf.ImageDecoded || img.Kind == onepdf.ImageStencil
		m["decoded"], m["stencil"] = decoded, img.Kind == onepdf.ImageStencil
		m["width"], m["height"] = img.Width, img.Height
		m["alpha"], m["interpolate"] = img.Alpha != nil, img.Interpolate
		if img.Space.Components > 0 {
			m["components"] = img.Space.Components
		}
		if img.Kind == onepdf.ImageDecoded && len(img.Samples) > 0 {
			m["samples_fnv"] = fnv64(img.Samples)
		}
		// The codec's own input: the stored bytes after any filter in front of it.
		stored, rest, _ := stm.DecodePartial()
		filter, globals := "", []byte(nil)
		if len(rest) > 0 {
			switch rest[0].Name {
			case "DCTDecode", "JPXDecode", "JBIG2Decode":
				filter = string(rest[0].Name)
				if g := rest[0].Params.Stream("JBIG2Globals"); g != nil {
					globals, _ = g.Decode()
				}
			}
		}
		m["encoded_filter"] = filter
		m["encoded_length"], m["encoded_fnv"] = len(stored), fnv64(stored)
		m["globals_length"], m["globals_fnv"] = len(globals), fnv64(globals)
		m["intent"] = string(img.Intent)
		images = append(images, m)
	}
	return images
}
