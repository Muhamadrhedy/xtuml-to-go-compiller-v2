package main

import "testing"

func TestOneToOneAssociation(t *testing.T) {
    department := NewDepartment("Engineering")

    department.Employee = *NewEmployee("Rhedy")

    if department.Employee.Name != "Rhedy" {
        t.Fatalf("Expected Rhedy, got %s", department.Employee.Name)
    }
}
