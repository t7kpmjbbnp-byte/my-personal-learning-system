package main

import "testing"

func TestExceedsToolCallLimit(t *testing.T) {
	tests := []struct {
		name  string
		calls int
		limit int
		want  bool
	}{
		{name: "below limit", calls: 0, limit: 1, want: false},
		{name: "exactly at limit is allowed", calls: 1, limit: 1, want: false},
		{name: "one over limit trips guard", calls: 2, limit: 1, want: true},
		{name: "zero calls with zero limit", calls: 0, limit: 0, want: false},
		{name: "first call exceeds zero limit", calls: 1, limit: 0, want: true},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := exceedsToolCallLimit(tt.calls, tt.limit); got != tt.want {
				t.Fatalf("exceedsToolCallLimit(%d, %d) = %v, want %v", tt.calls, tt.limit, got, tt.want)
			}
		})
	}
}
