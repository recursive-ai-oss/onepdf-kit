package main

import "recursiveai.org/go/onepdf/tag"

// roleOf names a standard structure type; a name that is not one gives the zero Role, which
// the plan refuses.
func roleOf(name string) tag.Role {
	r, _ := tag.ParseRole(name)
	return r
}

// scopeOf names a header scope; anything else is no scope.
func scopeOf(name string) tag.Scope {
	for s := tag.ScopeNone; s <= tag.ScopeBoth; s++ {
		if s.String() == name {
			return s
		}
	}
	return tag.ScopeNone
}
