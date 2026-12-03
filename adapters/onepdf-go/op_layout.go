package main

import (
	"encoding/base64"
)

func init() {
	register(&operation{name: "layout", run: opLayout})
}

func lcArgs(c *call) map[string]any {
	a := map[string]any{}
	for k, v := range c.req.Args {
		a[k] = lcDecode(v)
	}
	return a
}

func opLayout(c *call) result {
	return lcRun(func() result {
		a := lcArgs(c)
		inputs := lcInputs(c)
		doc := lcObj(a["document"])
		var res result
		func() {
			defer func() {
				if r := recover(); r != nil {
					if e, ok := r.(lcError); ok {
						res = lcErrorResult(e.err)
						return
					}
					panic(r)
				}
			}()
			d1 := lcCompose(doc, inputs)
			first, diags, err := d1.write()
			if err != nil {
				res = lcErrorResult(err)
				return
			}
			second, _, err := lcCompose(doc, inputs).write()
			if err != nil {
				res = lcErrorResult(err)
				return
			}
			msgs := []string{}
			for _, d := range diags {
				msgs = append(msgs, d.Message)
			}
			res = result{"pdf": base64.StdEncoding.EncodeToString(first), "pdf_again": base64.StdEncoding.EncodeToString(second), "diagnostics": msgs}
		}()
		return res
	})
}
