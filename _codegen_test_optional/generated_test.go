package main

import "testing"

func TestOptionalManager(t *testing.T) {
    department := NewDepartment("Engineering")

    // Kondisi pertama: manager belum ditentukan.
    if department.Manager != nil {
        t.Fatal("Expected manager to be nil")
    }

    // Kondisi kedua: manager ditentukan.
    manager := NewEmployee("Rhedy")
    department.Manager = manager

    if department.Manager == nil {
        t.Fatal("Expected manager to be assigned")
    }

    if department.Manager.Name != "Rhedy" {
        t.Fatalf("Expected Rhedy, got %s", department.Manager.Name)
    }
}
