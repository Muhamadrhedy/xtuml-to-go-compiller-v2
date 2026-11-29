package main

import "testing"

func TestCalculatorAdd(t *testing.T) {
    calculator := NewCalculator()

    result := calculator.Add(10, 20)

    if result != 30 {
        t.Fatalf("Expected 30, got %d", result)
    }
}
