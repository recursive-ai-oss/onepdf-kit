package main

// The two steps that read or rewrite what pages show and what programs hold:
// matching the widths of embedded CFF programs and the .notdef text finders.

func (s *fwScript) stepMatchWidths(st fwStep, r map[string]any) error {
	return errUnsupportedStep("match_widths")
}

func (s *fwScript) stepNotdef(op string, st fwStep, r map[string]any) error {
	return errUnsupportedStep(op)
}
