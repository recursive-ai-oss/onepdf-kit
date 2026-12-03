package main

import (
	"crypto/x509"
	"encoding/base64"
	"encoding/json"
	"encoding/pem"
	"io"
	"time"

	"recursiveai.org/go/onepdf"
	"recursiveai.org/go/onepdf/sign"
)

func init() {
	register(&operation{name: "sig_read", run: opSigRead})
}

// sigOpen opens the input the way args.open says (a password, for example).
func sigOpen(c *call) (*onepdf.Document, func(), error) {
	args := map[string]json.RawMessage{}
	var open map[string]json.RawMessage
	if raw, ok := c.req.Args["open"]; ok && json.Unmarshal(raw, &open) == nil {
		for k, v := range open {
			args[k] = v
		}
	}
	return openFrom(c.input, args)
}

func opSigRead(c *call) result {
	doc, closeFn, err := sigOpen(c)
	if err != nil {
		return fromError(err)
	}
	defer closeFn()
	switch m := argString(c.req.Args, "mode"); m {
	case "", "list":
		return sigList(doc)
	case "verify":
		return sigVerify(c, doc)
	default:
		return unsupported("mode " + m)
	}
}

func iso(t time.Time) string { return t.UTC().Format("2006-01-02T15:04:05Z") }

func orNull(s string, ok bool) any {
	if !ok {
		return nil
	}
	return s
}

func sigList(doc *onepdf.Document) result {
	sigs := []any{}
	for _, s := range sign.Signatures(doc) {
		m := map[string]any{"field_name": s.FieldName()}
		n, ok := s.Name()
		m["name"] = orNull(n, ok)
		r, ok := s.Reason()
		m["reason"] = orNull(r, ok)
		l, ok := s.Location()
		m["location"] = orNull(l, ok)
		ci, ok := s.ContactInfo()
		m["contact"] = orNull(ci, ok)
		sf, ok := s.SubFilter()
		m["sub_filter"] = orNull(sf, ok)
		f, ok := s.Filter()
		m["filter"] = orNull(f, ok)
		m["kind"] = s.Kind().String()
		if t, ok := s.SigningTime(); ok {
			m["signing_time"] = iso(t)
		} else {
			m["signing_time"] = nil
		}
		br := []int64{}
		br = append(br, s.ByteRange()...)
		m["byte_range"] = br
		ct := s.Contents()
		m["contents"] = map[string]any{"length": len(ct), "sha256": sha(ct)}
		if lv, ok := s.CertificationLevel(); ok {
			m["certification_level"] = lv
		} else {
			m["certification_level"] = nil
		}
		if fl := s.FieldLock(); fl != nil {
			fields := []string{}
			fields = append(fields, fl.Fields...)
			lock := map[string]any{"action": fl.Action.String(), "fields": fields, "permission": nil}
			if fl.Permission > 0 {
				lock["permission"] = fl.Permission
			}
			m["field_lock"] = lock
		} else {
			m["field_lock"] = nil
		}
		m["covered_revision"] = s.CoveredRevision()
		m["has_later_revisions"] = s.HasLaterRevisions()
		if sd, ok := s.OpenSignedData(); ok {
			b, err := io.ReadAll(sd)
			if err != nil {
				return fromError(err)
			}
			m["signed_data"] = map[string]any{"length": len(b), "sha256": sha(b)}
		} else {
			m["signed_data"] = nil
		}
		sigs = append(sigs, m)
	}
	fields := []any{}
	for _, f := range sign.Fields(doc) {
		m := map[string]any{"field": f.Name, "signed": f.Signed, "signature_field_name": nil}
		if f.Signature != nil {
			m["signature_field_name"] = f.Signature.FieldName()
		}
		fields = append(fields, m)
	}
	whole, err := io.ReadAll(doc.Source())
	if err != nil {
		return fromError(err)
	}
	return result{"signatures": sigs, "field_signatures": fields, "open_read": map[string]any{"length": len(whole), "sha256": sha(whole)}}
}

// namedInput returns a request input by name.
func namedInput(c *call, name string) ([]byte, bool) {
	v, ok := c.req.Inputs[name]
	if !ok {
		return nil, false
	}
	b, err := base64.StdEncoding.DecodeString(v)
	return b, err == nil
}

func certsNamed(c *call, parent map[string]json.RawMessage, key string) []*x509.Certificate {
	var names []string
	if raw, ok := parent[key]; ok {
		_ = json.Unmarshal(raw, &names)
	}
	var out []*x509.Certificate
	for _, n := range names {
		if cert := certNamed(c, n); cert != nil {
			out = append(out, cert)
		}
	}
	return out
}

func certNamed(c *call, name string) *x509.Certificate {
	b, ok := namedInput(c, name+".pem")
	if !ok {
		return nil
	}
	blk, _ := pem.Decode(b)
	if blk == nil {
		return nil
	}
	cert, err := x509.ParseCertificate(blk.Bytes)
	if err != nil {
		return nil
	}
	return cert
}

func sigVerify(c *call, doc *onepdf.Document) result {
	v := map[string]json.RawMessage{}
	if raw, ok := c.req.Args["verify"]; ok {
		_ = json.Unmarshal(raw, &v)
	}
	boolArg := func(key string, def bool) bool {
		var b bool
		if raw, ok := v[key]; ok && json.Unmarshal(raw, &b) == nil {
			return b
		}
		return def
	}
	opts := []sign.VerifyOption{
		sign.WithTrustAnchors(certsNamed(c, v, "anchors")...),
		sign.WithExtraCertificates(certsNamed(c, v, "extra")...),
		sign.WithKeyUsageRequired(boolArg("require_key_usage", true)),
		sign.WithChangeAnalysis(boolArg("analyze", true)),
	}
	if boolArg("system_store", false) {
		opts = append(opts, sign.WithSystemRoots())
	}
	if argString(v, "time_policy") == "now" {
		opts = append(opts, sign.WithTimePolicy(sign.TimeNowOnly))
	}
	if s := argString(v, "validation_time"); s != "" {
		t, err := time.Parse(time.RFC3339, s)
		if err != nil {
			return errorResult("argument", "bad validation_time")
		}
		opts = append(opts, sign.WithValidationTime(t))
	}
	if raw, ok := v["revocation"]; ok {
		var rv map[string]json.RawMessage
		_ = json.Unmarshal(raw, &rv)
		table := map[string]sign.RevocationStatus{}
		for key, st := range map[string]sign.RevocationStatus{"good": sign.RevocationGood, "revoked": sign.RevocationRevoked, "unknown": sign.RevocationUnknown} {
			for _, cert := range certsNamed(c, rv, key) {
				table[string(cert.Raw)] = st
			}
		}
		fallback := sign.RevocationUnknown
		switch argString(rv, "default") {
		case "good":
			fallback = sign.RevocationGood
		case "revoked":
			fallback = sign.RevocationRevoked
		}
		opts = append(opts, sign.WithRevocation(func(cert, _ *x509.Certificate) sign.RevocationStatus {
			if st, ok := table[string(cert.Raw)]; ok {
				return st
			}
			return fallback
		}))
	}
	rep, err := sign.Verify(doc, opts...)
	if err != nil {
		return fromError(err)
	}
	out := []any{}
	for _, r := range rep.Signatures {
		if argString(v, "via") == "signature" {
			var verr error
			if r, verr = r.Signature.Verify(opts...); verr != nil {
				return fromError(verr)
			}
		}
		out = append(out, verificationJSON(r))
	}
	return result{"all_valid": rep.AllValid(), "has_signatures": rep.HasSignatures(), "summary": rep.Summary(), "signatures": out}
}

func subject(c *x509.Certificate) string {
	if c == nil {
		return ""
	}
	return c.Subject.CommonName
}

func elementsJSON(els []sign.ChainElement) []any {
	out := []any{}
	for _, e := range els {
		out = append(out, map[string]any{"subject": subject(e.Certificate), "problems": len(e.Problems)})
	}
	return out
}

func strs(s []string) []string {
	if s == nil {
		return []string{}
	}
	return s
}

func timeOrNull(t time.Time) any {
	if t.IsZero() {
		return nil
	}
	return iso(t)
}

func verificationJSON(r *sign.Verification) map[string]any {
	m := map[string]any{
		"field_name":             r.Signature.FieldName(),
		"kind":                   r.Signature.Kind().String(),
		"byte_range":             r.ByteRange.String(),
		"integrity":              r.Integrity.String(),
		"signature_check":        r.SignatureCheck.String(),
		"chain":                  r.Chain.String(),
		"key_usage":              r.KeyUsage.String(),
		"revocation":             r.Revocation.String(),
		"is_valid":               r.IsValid,
		"uses_weak_algorithm":    r.UsesWeakAlgorithm,
		"coverage":               r.Coverage.String(),
		"covered_revision":       r.Signature.CoveredRevision(),
		"has_later_revisions":    r.Signature.HasLaterRevisions(),
		"digest_algorithm":       r.DigestAlgorithm,
		"signature_algorithm":    r.SignatureAlgorithm,
		"validation_time":        iso(r.ValidationTime),
		"validation_time_source": r.ValidationTimeSource.String(),
		"claimed_signing_time":   timeOrNull(r.ClaimedSigningTime),
		"signer":                 nil,
		"warnings":               strs(r.Warnings),
		"chain_elements":         elementsJSON(r.ChainElements),
	}
	if r.DocMDP > 0 {
		m["docmdp"] = r.DocMDP
	} else {
		m["docmdp"] = nil
	}
	if r.Signer != nil {
		m["signer"] = subject(r.Signer)
	}
	changes := []any{}
	for _, ch := range r.Changes {
		changes = append(changes, map[string]any{"object": ch.Object, "category": ch.Category.String(), "allowed": ch.Allowed, "description": ch.Description})
	}
	m["changes"] = changes
	if t := r.Timestamp; t != nil {
		tm := map[string]any{
			"imprint": t.Imprint.String(), "signature": t.Signature.String(), "chain": t.Chain.String(),
			"is_valid": t.IsValid, "time": timeOrNull(t.Time), "signer": nil,
			"warnings": strs(t.Warnings), "chain_elements": elementsJSON(t.ChainElements),
		}
		if t.Signer != nil {
			tm["signer"] = subject(t.Signer)
		}
		m["timestamp"] = tm
	} else {
		m["timestamp"] = nil
	}
	return m
}
