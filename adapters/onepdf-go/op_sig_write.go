package main

import (
	"bytes"
	"crypto"
	"crypto/ecdsa"
	"crypto/rand"
	"crypto/rsa"
	"crypto/x509"
	"encoding/asn1"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"encoding/pem"
	"errors"
	"fmt"
	"math/big"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"time"

	"recursiveai.org/go/onepdf"
	"recursiveai.org/go/onepdf/sign"
)

func init() {
	register(&operation{name: "sig_write", run: opSigWrite})
}

// sigwState is what a script's steps share: the files written so far and the placeholders reported.
type sigwState struct {
	c            *call
	outputs      [][]byte
	failures     []any
	placeholders map[int]*sign.Placeholder
}

type sigwOptions struct {
	FieldName   *string   `json:"field_name"`
	Reason      string    `json:"reason"`
	Location    string    `json:"location"`
	Contact     string    `json:"contact"`
	SignerName  string    `json:"signer_name"`
	SigningTime string    `json:"signing_time"`
	PageIndex   int       `json:"page_index"`
	Rect        []float64 `json:"rect"`
	Format      string    `json:"format"`
	SubFilter   string    `json:"sub_filter"`
	Hash        string    `json:"hash"`
	RSAPadding  string    `json:"rsa_padding"`
	Certify     int       `json:"certify"`
	Allow       bool      `json:"allow_breaking"`
	Lock        *struct {
		Action     string   `json:"action"`
		Fields     []string `json:"fields"`
		Permission int      `json:"permission"`
	} `json:"lock"`
	Reserve    int `json:"contents_reserve"`
	Appearance *struct {
		Lines    []string `json:"lines"`
		FontSize float64  `json:"font_size"`
		Border   *bool    `json:"border"`
		Image    bool     `json:"image"`
	} `json:"appearance"`
}

type sigwStep struct {
	Do         string          `json:"do"`
	From       json.RawMessage `json:"from"`
	Credential json.RawMessage `json:"credential"`
	Options    sigwOptions     `json:"options"`
	TSA        *struct {
		Mode string `json:"mode"`
		Who  string `json:"who"`
	} `json:"tsa"`
	Twice   bool `json:"twice"`
	Reserve *int `json:"reserve"`
	Target  int  `json:"target"`
	File    int  `json:"file"`
	CMS     struct {
		OpenSSL string `json:"openssl"`
		Hash    string `json:"hash"`
		CAdES   bool   `json:"cades"`
		Size    *int   `json:"size"`
	} `json:"cms"`
	Via        string `json:"via"`
	StartDelta int64  `json:"start_delta"`
	EndDelta   int64  `json:"end_delta"`
}

func opSigWrite(c *call) result {
	var steps []json.RawMessage
	if err := json.Unmarshal(c.req.Args["steps"], &steps); err != nil {
		return errorResult("argument", "steps: "+err.Error())
	}
	st := &sigwState{c: c, placeholders: map[int]*sign.Placeholder{}}
	current := c.input
	reports := []any{}
	for i, raw := range steps {
		var step sigwStep
		if err := json.Unmarshal(raw, &step); err != nil {
			return errorResult("argument", fmt.Sprintf("step %d: %v", i, err))
		}
		src := current
		if len(step.From) > 0 {
			var n int
			if json.Unmarshal(step.From, &n) == nil && n >= 0 && n < len(st.outputs) {
				src = st.outputs[n]
			} else {
				src = c.input
			}
		}
		rep := map[string]any{}
		out, err := st.run(i, &step, src, rep)
		if err != nil {
			st.failures = append(st.failures, sigwFailure(i, err))
		} else if out != nil {
			rep["output"] = len(st.outputs)
			st.outputs = append(st.outputs, out)
			current = out
		}
		reports = append(reports, rep)
	}
	outs := []any{}
	for _, o := range st.outputs {
		outs = append(outs, base64.StdEncoding.EncodeToString(o))
	}
	fails := st.failures
	if fails == nil {
		fails = []any{}
	}
	return result{"steps": reports, "failures": fails, "outputs": outs}
}

func sigwFailure(step int, err error) map[string]any {
	f := map[string]any{"step": step, "required_bytes": 0}
	msg := err.Error()
	if len(msg) > 300 {
		msg = msg[:300]
	}
	f["message"] = msg
	var se *sign.SigningError
	switch {
	case errors.As(err, &se):
		f["kind"] = se.Reason.String()
		f["required_bytes"] = se.RequiredBytes
	case errors.Is(err, onepdf.ErrArgument):
		f["kind"] = "argument"
	default:
		f["kind"] = errCategory(err)
	}
	return f
}

func (s *sigwState) run(index int, step *sigwStep, src []byte, rep map[string]any) ([]byte, error) {
	if step.Do == "fill" {
		return s.fill(step, rep)
	}
	doc, err := onepdf.OpenBytes(src, onepdf.WithEditing())
	if err != nil {
		return nil, err
	}
	defer doc.Close()
	var tsa *sigwTSA
	var tsaFn sign.TimestampFunc
	if step.TSA != nil {
		tsa = &sigwTSA{c: s.c, mode: step.TSA.Mode, who: step.TSA.Who}
		if tsa.mode == "" {
			tsa.mode = "ok"
		}
		if tsa.who == "" {
			tsa.who = "tsa"
		}
		tsaFn = tsa.respond
		defer func() { rep["timestamp_requests"] = tsa.requests() }()
	}
	var buf bytes.Buffer
	switch step.Do {
	case "sign":
		cred, seen, err := s.credential(step.Credential)
		defer func() {
			if seen != nil {
				rep["sign_requests"] = seen.list
			}
		}()
		if err != nil {
			return nil, err
		}
		opts, err := s.options(doc, &step.Options, tsaFn)
		if err != nil {
			return nil, err
		}
		r, err := sign.Sign(doc, &buf, cred, opts...)
		if err == nil && step.Twice {
			_, err = sign.Sign(doc, &bytes.Buffer{}, cred, opts...)
		}
		if err != nil {
			return nil, err
		}
		rep["result"] = sigwResult(r)
		return buf.Bytes(), nil
	case "dts":
		opts, err := s.options(doc, &step.Options, nil)
		if err != nil {
			return nil, err
		}
		r, err := sign.AddDocumentTimestamp(doc, &buf, tsaFn, opts...)
		if err != nil {
			return nil, err
		}
		rep["result"] = sigwResult(r)
		return buf.Bytes(), nil
	case "placeholder":
		opts, err := s.options(doc, &step.Options, nil)
		if err != nil {
			return nil, err
		}
		reserve := 8000
		if step.Reserve != nil {
			reserve = *step.Reserve
		}
		popts := make([]sign.PlaceholderOption, 0, len(opts)+1)
		for _, o := range opts {
			popts = append(popts, o)
		}
		if step.Options.SubFilter != "" {
			popts = append(popts, sign.WithSubFilter(step.Options.SubFilter))
		}
		p, err := sign.AddPlaceholder(doc, &buf, reserve, popts...)
		if err != nil {
			return nil, err
		}
		s.placeholders[index] = p
		rep["field_name"] = p.FieldName
		rep["hole_start"], rep["hole_end"] = p.HoleStart, p.HoleEnd
		rep["contents_reserve"] = p.ContentsReserve
		rep["signed_length"] = p.SignedLength
		rep["hash_algorithm"] = sigwHashName(p.Hash)
		rep["digest"] = hex.EncodeToString(p.ByteRangeDigest)
		return buf.Bytes(), nil
	}
	return nil, fmt.Errorf("%w: step %q", onepdf.ErrUnsupported, step.Do)
}

func sigwResult(r *sign.Result) map[string]any {
	return map[string]any{
		"field_name": r.FieldName, "contents_capacity": r.ContentsCapacity, "contents_used": r.ContentsUsed,
		"signed_length": r.SignedLength, "has_timestamp": r.HasTimestamp,
	}
}

func sigwHashName(h crypto.Hash) string { return strings.ReplaceAll(h.String(), "-", "") }

func sigwHash(name string) crypto.Hash {
	switch strings.ToLower(name) {
	case "", "sha256":
		return crypto.SHA256
	case "sha384":
		return crypto.SHA384
	case "sha512":
		return crypto.SHA512
	case "sha1":
		return crypto.SHA1
	case "md5":
		return crypto.MD5
	}
	return crypto.Hash(0)
}

func (s *sigwState) options(doc *onepdf.Document, o *sigwOptions, tsa sign.TimestampFunc) ([]sign.SignOption, error) {
	var opts []sign.SignOption
	if o.FieldName != nil {
		opts = append(opts, sign.WithFieldName(*o.FieldName))
	}
	if o.Reason != "" {
		opts = append(opts, sign.WithReason(o.Reason))
	}
	if o.Location != "" {
		opts = append(opts, sign.WithLocation(o.Location))
	}
	if o.Contact != "" {
		opts = append(opts, sign.WithContactInfo(o.Contact))
	}
	if o.SignerName != "" {
		opts = append(opts, sign.WithSignerName(o.SignerName))
	}
	if o.SigningTime != "" {
		t, err := time.Parse(time.RFC3339, o.SigningTime)
		if err != nil {
			return nil, fmt.Errorf("%w: signing_time", onepdf.ErrArgument)
		}
		opts = append(opts, sign.WithSigningTime(t))
	}
	if o.PageIndex != 0 {
		opts = append(opts, sign.WithPage(o.PageIndex))
	}
	if len(o.Rect) == 4 {
		opts = append(opts, sign.WithRect(onepdf.Rect{Left: o.Rect[0], Bottom: o.Rect[1], Right: o.Rect[2], Top: o.Rect[3]}))
	}
	if o.Format == "pkcs7" {
		opts = append(opts, sign.WithFormat(sign.FormatPKCS7))
	}
	opts = append(opts, sign.WithHash(sigwHash(o.Hash)))
	if o.RSAPadding == "pss" {
		opts = append(opts, sign.WithRSAPSS())
	}
	if o.Certify != 0 {
		opts = append(opts, sign.WithCertification(o.Certify))
	}
	if o.Allow {
		opts = append(opts, sign.WithAllowBreakingCertification())
	}
	if l := o.Lock; l != nil {
		act := sign.LockAll
		switch l.Action {
		case "include":
			act = sign.LockInclude
		case "exclude":
			act = sign.LockExclude
		}
		opts = append(opts, sign.WithFieldLock(sign.FieldLock{Action: act, Fields: l.Fields, Permission: l.Permission}))
	}
	if o.Reserve != 0 {
		opts = append(opts, sign.WithContentsReserve(o.Reserve))
	}
	if a := o.Appearance; a != nil {
		ap := sign.Appearance{Lines: a.Lines, FontSize: a.FontSize, NoBorder: a.Border != nil && !*a.Border}
		if a.Image {
			d := onepdf.NewDict()
			d.Set("Type", onepdf.Name("XObject"))
			d.Set("Subtype", onepdf.Name("Image"))
			d.Set("Width", onepdf.Int(2))
			d.Set("Height", onepdf.Int(2))
			d.Set("ColorSpace", onepdf.Name("DeviceRGB"))
			d.Set("BitsPerComponent", onepdf.Int(8))
			ref, err := doc.AddObject(onepdf.NewStream(d, []byte{255, 0, 0, 0, 255, 0, 0, 0, 255, 255, 255, 0}))
			if err != nil {
				return nil, err
			}
			ap.Image = ref
		}
		opts = append(opts, sign.WithAppearance(ap))
	}
	if tsa != nil {
		opts = append(opts, sign.WithTimestamp(tsa))
	}
	return opts, nil
}

// ---- credentials -----------------------------------------------------------------------------------------

type sigwSeen struct{ list []any }

func (s *sigwState) credential(raw json.RawMessage) (*sign.Credential, *sigwSeen, error) {
	var c struct {
		P12      string   `json:"p12"`
		Cert     string   `json:"cert"`
		Chain    []string `json:"chain"`
		External *struct {
			Who  string `json:"who"`
			Mode string `json:"mode"`
		} `json:"external"`
	}
	if err := json.Unmarshal(raw, &c); err != nil {
		return nil, nil, fmt.Errorf("%w: credential", onepdf.ErrArgument)
	}
	var chain []*x509.Certificate
	for _, n := range c.Chain {
		cert := certNamed(s.c, n)
		if cert == nil {
			return nil, nil, fmt.Errorf("%w: no certificate %q", onepdf.ErrArgument, n)
		}
		chain = append(chain, cert)
	}
	switch {
	case c.P12 != "":
		cert, key, err := sigwP12(s.c, c.P12)
		if err != nil {
			return nil, nil, err
		}
		cred, err := sign.NewCredential(cert, key, chain...)
		return cred, nil, err
	case c.Cert != "":
		cert := certNamed(s.c, c.Cert)
		if cert == nil {
			return nil, nil, fmt.Errorf("%w: no certificate %q", onepdf.ErrArgument, c.Cert)
		}
		cred, err := sign.NewCredential(cert, nil, chain...)
		return cred, nil, err
	case c.External != nil:
		who, mode := c.External.Who, c.External.Mode
		if who == "" {
			who = "rsa"
		}
		if mode == "" {
			mode = "ok"
		}
		cert, key, err := sigwP12(s.c, who)
		if err != nil {
			return nil, nil, err
		}
		seen := &sigwSeen{list: []any{}}
		signer := func(r sign.SignRequest) ([]byte, error) {
			seen.list = append(seen.list, map[string]any{
				"hash": hex.EncodeToString(r.Hash), "hash_algorithm": sigwHashName(r.HashAlgorithm),
				"key_type": r.KeyType.String(), "rsa_padding": r.RSAPadding.String(),
			})
			hash := append([]byte(nil), r.Hash...)
			switch mode {
			case "throws":
				return nil, errors.New("the signing service is down")
			case "wrong":
				hash[0] ^= 0xff
			case "garbage":
				return []byte{1, 2, 3}, nil
			}
			if r.KeyType == sign.KeyRSA {
				if r.RSAPadding == sign.PaddingPSS {
					return key.Sign(rand.Reader, hash, &rsa.PSSOptions{SaltLength: rsa.PSSSaltLengthEqualsHash, Hash: r.HashAlgorithm})
				}
				return key.Sign(rand.Reader, hash, r.HashAlgorithm)
			}
			der, err := key.Sign(rand.Reader, hash, r.HashAlgorithm)
			if err != nil || mode != "p1363" {
				return der, err
			}
			var rs struct{ R, S *big.Int }
			if _, err := asn1.Unmarshal(der, &rs); err != nil {
				return nil, err
			}
			n := (key.Public().(*ecdsa.PublicKey).Curve.Params().BitSize + 7) / 8
			out := make([]byte, 2*n)
			rs.R.FillBytes(out[:n])
			rs.S.FillBytes(out[n:])
			return out, nil
		}
		cred, err := sign.NewExternalCredential(cert, signer, chain...)
		return cred, seen, err
	}
	return nil, nil, fmt.Errorf("%w: credential names nothing", onepdf.ErrArgument)
}

// sigwOpenSSL runs openssl in dir and returns its output.
func sigwOpenSSL(dir string, args ...string) ([]byte, error) {
	cmd := exec.Command("openssl", args...)
	cmd.Dir = dir
	var stderr bytes.Buffer
	cmd.Stderr = &stderr
	out, err := cmd.Output()
	if err != nil {
		return nil, fmt.Errorf("openssl %s: %v: %s", args[0], err, stderr.String())
	}
	return out, nil
}

func sigwTemp() (string, func(), error) {
	dir, err := os.MkdirTemp("", "onepdf-kit-sig-")
	if err != nil {
		return "", nil, err
	}
	return dir, func() { os.RemoveAll(dir) }, nil
}

// sigwP12 reads the certificate and private key of a named PKCS#12 file of the kit's PKI.
func sigwP12(c *call, name string) (*x509.Certificate, crypto.Signer, error) {
	p12, ok := namedInput(c, name+".p12")
	if !ok {
		return nil, nil, fmt.Errorf("%w: no input %s.p12", onepdf.ErrArgument, name)
	}
	dir, done, err := sigwTemp()
	if err != nil {
		return nil, nil, err
	}
	defer done()
	if err := os.WriteFile(filepath.Join(dir, "x.p12"), p12, 0o600); err != nil {
		return nil, nil, err
	}
	certPEM, err := sigwOpenSSL(dir, "pkcs12", "-in", "x.p12", "-passin", "pass:kit", "-nokeys", "-clcerts")
	if err != nil {
		return nil, nil, err
	}
	keyPEM, err := sigwOpenSSL(dir, "pkcs12", "-in", "x.p12", "-passin", "pass:kit", "-nocerts", "-nodes")
	if err != nil {
		return nil, nil, err
	}
	cb, _ := pem.Decode(certPEM)
	kb, _ := pem.Decode(keyPEM)
	if cb == nil || kb == nil {
		return nil, nil, fmt.Errorf("no certificate or key in %s.p12", name)
	}
	cert, err := x509.ParseCertificate(cb.Bytes)
	if err != nil {
		return nil, nil, err
	}
	key, err := x509.ParsePKCS8PrivateKey(kb.Bytes)
	if err != nil {
		return nil, nil, err
	}
	signer, ok := key.(crypto.Signer)
	if !ok {
		return nil, nil, errors.New("the key cannot sign")
	}
	return cert, signer, nil
}

// ---- the time-stamp authority stand-in --------------------------------------------------------------------

type sigwTSA struct {
	c    *call
	mode string
	who  string
	reqs []any
}

func (t *sigwTSA) requests() []any {
	if t.reqs == nil {
		return []any{}
	}
	return t.reqs
}

func (t *sigwTSA) respond(r sign.TimestampRequest) ([]byte, error) {
	t.reqs = append(t.reqs, map[string]any{
		"hash": sigwHashName(r.Hash), "imprint": hex.EncodeToString(r.Imprint),
		"nonce": hex.EncodeToString(r.Nonce), "der": hex.EncodeToString(r.DER),
	})
	switch t.mode {
	case "garbage":
		return []byte{1, 2, 3, 4, 5}, nil
	case "rejected":
		return []byte{0x30, 0x05, 0x30, 0x03, 0x02, 0x01, 0x02}, nil
	case "throws":
		return nil, errors.New("the time-stamp authority is unreachable")
	}
	dir, done, err := sigwTemp()
	if err != nil {
		return nil, err
	}
	defer done()
	p12, ok := namedInput(t.c, t.who+".p12")
	inter, ok2 := namedInput(t.c, "inter.pem")
	root, ok3 := namedInput(t.c, "root.pem")
	if !ok || !ok2 || !ok3 {
		return nil, errors.New("the time-stamp authority's certificates are missing")
	}
	write := func(name string, b []byte) { _ = os.WriteFile(filepath.Join(dir, name), b, 0o600) }
	write("tsa.p12", p12)
	cpem, err := sigwOpenSSL(dir, "pkcs12", "-in", "tsa.p12", "-passin", "pass:kit", "-nokeys", "-clcerts")
	if err != nil {
		return nil, err
	}
	kpem, err := sigwOpenSSL(dir, "pkcs12", "-in", "tsa.p12", "-passin", "pass:kit", "-nocerts", "-nodes")
	if err != nil {
		return nil, err
	}
	write("c.pem", cpem)
	write("k.pem", kpem)
	write("chain.pem", append(append([]byte{}, inter...), root...))
	write("serial", []byte("0001\n"))
	write("tsa.cnf", []byte("[tsa]\ndefault_tsa = t\n[t]\nserial = ./serial\ncrypto_device = builtin\nsigner_digest = sha256\n"+
		"default_policy = 1.2.3.4.1\nother_policies = 1.2.3.4.1\ndigests = sha1, sha256, sha384, sha512\naccuracy = secs:1\nordering = no\ntsa_name = no\n"+
		"ess_cert_id_chain = no\ness_cert_id_alg = sha256\n"))
	if t.mode == "no_nonce" || t.mode == "wrong_imprint" {
		imprint := append([]byte(nil), r.Imprint...)
		if t.mode == "wrong_imprint" {
			imprint[0] ^= 0xff
		}
		if _, err := sigwOpenSSL(dir, "ts", "-query", "-no_nonce", "-digest", hex.EncodeToString(imprint), "-"+strings.ToLower(sigwHashName(r.Hash)), "-cert", "-out", "q.tsq"); err != nil {
			return nil, err
		}
	} else {
		write("q.tsq", r.DER)
	}
	args := []string{"ts", "-reply", "-queryfile", "q.tsq", "-signer", "c.pem", "-inkey", "k.pem", "-chain", "chain.pem", "-config", "tsa.cnf", "-out", "r.tsr"}
	if t.mode == "bare" {
		args = append(args, "-token_out")
	}
	if _, err := sigwOpenSSL(dir, args...); err != nil {
		return nil, err
	}
	return os.ReadFile(filepath.Join(dir, "r.tsr"))
}

// ---- filling a hole ---------------------------------------------------------------------------------------

type sigwMemFile []byte

func (m sigwMemFile) ReadAt(p []byte, off int64) (int, error) {
	if off < 0 || off > int64(len(m)) {
		return 0, errors.New("offset outside the file")
	}
	n := copy(p, m[off:])
	if n < len(p) {
		return n, errors.New("short read")
	}
	return n, nil
}

func (m sigwMemFile) WriteAt(p []byte, off int64) (int, error) {
	if off < 0 || off+int64(len(p)) > int64(len(m)) {
		return 0, errors.New("write outside the file")
	}
	return copy(m[off:], p), nil
}

func (s *sigwState) fill(step *sigwStep, rep map[string]any) ([]byte, error) {
	p := s.placeholders[step.Target]
	if p == nil || step.File < 0 || step.File >= len(s.outputs) {
		return nil, fmt.Errorf("%w: fill names no placeholder", onepdf.ErrArgument)
	}
	file := append(sigwMemFile(nil), s.outputs[step.File]...)
	covered := append(append([]byte(nil), file[:p.HoleStart]...), file[p.HoleEnd:]...)
	var cmsDER []byte
	switch {
	case step.CMS.OpenSSL != "":
		var err error
		if cmsDER, err = sigwBuildCMS(s.c, step.CMS.OpenSSL, step.CMS.Hash, step.CMS.CAdES, covered); err != nil {
			return nil, err
		}
	case step.CMS.Size != nil:
		cmsDER = bytes.Repeat([]byte{0x30}, *step.CMS.Size)
	default:
		return nil, fmt.Errorf("%w: cms spec", onepdf.ErrUnsupported)
	}
	hd, err := p.Digest(file, int64(len(file)))
	if err != nil {
		return nil, err
	}
	rep["hole_digest"] = hex.EncodeToString(hd)
	rep["cms_length"] = len(cmsDER)
	if step.Via == "hole" {
		err = sign.FillHole(file, int64(len(file)), p.HoleStart+step.StartDelta, p.HoleEnd+step.EndDelta, cmsDER)
	} else {
		err = p.Fill(file, int64(len(file)), cmsDER)
	}
	if err != nil {
		return nil, err
	}
	return file, nil
}

// sigwBuildCMS makes a detached CMS signature over covered with openssl, the way a remote signer would.
func sigwBuildCMS(c *call, who, hash string, cades bool, covered []byte) ([]byte, error) {
	p12, ok := namedInput(c, who+".p12")
	if !ok {
		return nil, fmt.Errorf("%w: no input %s.p12", onepdf.ErrArgument, who)
	}
	dir, done, err := sigwTemp()
	if err != nil {
		return nil, err
	}
	defer done()
	_ = os.WriteFile(filepath.Join(dir, "x.p12"), p12, 0o600)
	_ = os.WriteFile(filepath.Join(dir, "c.bin"), covered, 0o600)
	cpem, err := sigwOpenSSL(dir, "pkcs12", "-in", "x.p12", "-passin", "pass:kit", "-nokeys", "-clcerts")
	if err != nil {
		return nil, err
	}
	kpem, err := sigwOpenSSL(dir, "pkcs12", "-in", "x.p12", "-passin", "pass:kit", "-nocerts", "-nodes")
	if err != nil {
		return nil, err
	}
	_ = os.WriteFile(filepath.Join(dir, "c.pem"), cpem, 0o600)
	_ = os.WriteFile(filepath.Join(dir, "k.pem"), kpem, 0o600)
	if hash == "" {
		hash = "sha256"
	}
	args := []string{"cms", "-sign", "-binary", "-in", "c.bin", "-signer", "c.pem", "-inkey", "k.pem", "-outform", "DER", "-md", hash, "-nosmimecap", "-out", "o.der"}
	if cades {
		args = append(args, "-cades", "-no_signing_time")
	}
	if _, err := sigwOpenSSL(dir, args...); err != nil {
		return nil, err
	}
	return os.ReadFile(filepath.Join(dir, "o.der"))
}
