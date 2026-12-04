package main

import (
	"encoding/json"

	"recursiveai.org/go/onepdf/layout/hyphen"
)

func init() {
	register(&operation{name: "hyphenate", run: opHyphenate})
}

type hyphenOptions struct {
	MinWordLength *int `json:"min_word_length"`
	LeftMin       *int `json:"left_min"`
	RightMin      *int `json:"right_min"`
}

func (o hyphenOptions) list() []hyphen.Option {
	var out []hyphen.Option
	if o.MinWordLength != nil {
		out = append(out, hyphen.WithMinWordLength(*o.MinWordLength))
	}
	if o.LeftMin != nil {
		out = append(out, hyphen.WithLeftMin(*o.LeftMin))
	}
	if o.RightMin != nil {
		out = append(out, hyphen.WithRightMin(*o.RightMin))
	}
	return out
}

type hyphenArgs struct {
	Action          string        `json:"action"`
	Tags            []string      `json:"tags"`
	Language        string        `json:"language"`
	Words           []string      `json:"words"`
	Patterns        []string      `json:"patterns"`
	Exceptions      []string      `json:"exceptions"`
	Options         hyphenOptions `json:"options"`
	DefaultLanguage string        `json:"default_language"`
	Calls           []struct {
		Word     string  `json:"word"`
		Language *string `json:"language"`
	} `json:"calls"`
}

func hyphenAnswer(h *hyphen.Hyphenator, words []string) map[string]any {
	breaks := map[string]any{}
	for _, w := range words {
		breaks[w] = h.Breaks(w)
	}
	return map[string]any{"language": h.Language(), "left_min": h.LeftMin(), "right_min": h.RightMin(),
		"min_word_length": h.MinWordLength(), "breaks": breaks}
}

func opHyphenate(c *call) result {
	raw, _ := json.Marshal(c.req.Args)
	var a hyphenArgs
	if err := json.Unmarshal(raw, &a); err != nil {
		return result{"status": "crash", "detail": "bad arguments: " + err.Error()}
	}
	switch a.Action {
	case "languages":
		return result{"value": hyphen.Languages()}
	case "supported":
		m := map[string]any{}
		for _, t := range a.Tags {
			_, ok := hyphen.Resolve(t)
			m[t] = ok
		}
		return result{"value": m}
	case "resolve":
		m := map[string]any{}
		for _, t := range a.Tags {
			if id, ok := hyphen.Resolve(t); ok {
				m[t] = id
			} else {
				m[t] = nil
			}
		}
		return result{"value": m}
	case "breaks":
		h := hyphen.For(a.Language, a.Options.list()...)
		if h == nil {
			return result{"value": nil}
		}
		return result{"value": hyphenAnswer(h, a.Words)}
	case "custom":
		h, err := hyphen.New(a.Patterns, a.Exceptions, a.Options.list()...)
		if err != nil {
			return errorResult("other", err.Error())
		}
		return result{"value": hyphenAnswer(h, a.Words)}
	case "auto":
		h := hyphen.NewAuto(a.DefaultLanguage, a.Options.list()...)
		out := make([]any, 0, len(a.Calls))
		for _, call := range a.Calls {
			lang := ""
			if call.Language != nil {
				lang = *call.Language
			}
			out = append(out, h.Breaks(call.Word, lang))
		}
		return result{"value": out}
	}
	return unsupported("hyphenate action " + a.Action)
}
