package main

import "testing"

func TestDogImplementsAnimal(t *testing.T) {
    var animal Animal = NewDog()

    if animal == nil {
        t.Fatal("Dog gagal digunakan sebagai Animal")
    }

    animal.MakeSound()
}
