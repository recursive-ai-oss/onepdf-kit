package main

import (
	"encoding/hex"

	"recursiveai.org/go/onepdf"
)

func init() {
	register(&operation{name: "text_string", run: opTextString})
}

func opTextString(c *call) result {
	if _, ok := c.req.Args["decode_hex"]; ok {
		b, err := hex.DecodeString(argString(c.req.Args, "decode_hex"))
		if err != nil {
			return result{"status": "crash", "detail": "decode_hex is not hexadecimal"}
		}
		return result{"text": onepdf.String(b).Text()}
	}
	s := onepdf.TextString(argString(c.req.Args, "encode"))
	return result{"hex": hex.EncodeToString([]byte(s)), "text": s.Text()}
}
