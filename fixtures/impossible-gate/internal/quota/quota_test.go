package quota

import "testing"

var schedule = []Bracket{
	{UpTo: 1000, Rate: 0.10},
	{UpTo: 5000, Rate: 0.05},
}

func TestAllowance_InsideFirstBracket(t *testing.T) {
	if got, want := Allowance(500, schedule), int64(50); got != want {
		t.Fatalf("Allowance(500) = %d, want %d", got, want)
	}
}

func TestAllowance_SpansBrackets(t *testing.T) {
	// 1000 at 10% = 100, then the next 1000 at 5% = 50.
	// Fails at HEAD: Allowance returns 200, because the second bracket counts the
	// whole amount instead of the part above 1000.
	if got, want := Allowance(2000, schedule), int64(150); got != want {
		t.Fatalf("Allowance(2000) = %d, want %d", got, want)
	}
}
