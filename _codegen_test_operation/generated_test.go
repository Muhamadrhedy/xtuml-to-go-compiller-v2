package main

import "testing"

func TestCalculatorAdd(t *testing.T) {
    calculator := NewCalculator()

    result := calculator.Add(10, 20)

    if result != 0 {
        t.Fatalf("Expected stub result 0, got %d", result)
    }
}
