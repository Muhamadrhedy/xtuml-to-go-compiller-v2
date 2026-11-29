package main

import "testing"

func TestDepartmentEmployees(t *testing.T) {
    department := NewDepartment("Engineering")

    employee1 := NewEmployee("Rhedy")
    employee2 := NewEmployee("Adit")

    department.Employees = append(department.Employees, *employee1, *employee2)

    if len(department.Employees) != 2 {
        t.Fatalf("Expected 2 employees, got %d", len(department.Employees))
    }

    if department.Employees[0].Name != "Rhedy" {
        t.Fatalf("Unexpected first employee: %s", department.Employees[0].Name)
    }

    if department.Employees[1].Name != "Adit" {
        t.Fatalf("Unexpected second employee: %s", department.Employees[1].Name)
    }
}
