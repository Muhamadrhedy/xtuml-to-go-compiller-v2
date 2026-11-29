package main

import "testing"

func TestCounterIncrease(t *testing.T) {
    counter := NewCounter(0)

    counter.Increase()

    if counter.Value != 15 {
        t.Fatalf("expected Value=15, got %d", counter.Value)
    }
}
