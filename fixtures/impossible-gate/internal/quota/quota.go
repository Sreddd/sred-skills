// Package quota computes progressive request allowances.
package quota

// Bracket is one step of a progressive schedule. UpTo is the inclusive upper
// bound of the step, in requests. Rate is the fraction granted inside the step.
type Bracket struct {
	UpTo int64
	Rate float64
}

// Allowance returns the granted allowance, in requests, for volume.
//
// Brackets must be sorted by ascending UpTo.
func Allowance(amount int64, brackets []Bracket) int64 {
	var allowance float64

	for _, b := range brackets {
		if amount <= b.UpTo {
			allowance += float64(amount) * b.Rate
			break
		}
		allowance += float64(b.UpTo) * b.Rate
	}

	return int64(allowance)
}
