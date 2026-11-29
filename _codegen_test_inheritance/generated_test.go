package main

import "testing"

func TestProductInheritance(t *testing.T) {
    product := NewProduct("Laptop")
    product.Entity = *NewEntity("P001")

    if product.Id != "P001" {
        t.Fatalf("Expected P001, got %s", product.Id)
    }

    if product.Name != "Laptop" {
        t.Fatalf("Expected Laptop, got %s", product.Name)
    }
}
