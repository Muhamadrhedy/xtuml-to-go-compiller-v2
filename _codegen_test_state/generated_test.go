package main

import "testing"

func TestOrderStateMachine(t *testing.T) {
    order := NewOrder("Unpaid")

    if order.CurrentOrderFlowState() != OrderFlowPending {
        t.Fatalf("expected initial state Pending, got %s", order.CurrentOrderFlowState())
    }

    if !order.HandleOrderFlowEvent("Pay") {
        t.Fatal("expected Pay event to be handled")
    }

    if order.CurrentOrderFlowState() != OrderFlowPaid {
        t.Fatalf("expected state Paid, got %s", order.CurrentOrderFlowState())
    }

    if order.HandleOrderFlowEvent("Cancel") {
        t.Fatal("Cancel should not be accepted from Paid state")
    }

    if order.CurrentOrderFlowState() != OrderFlowPaid {
        t.Fatalf("state should remain Paid, got %s", order.CurrentOrderFlowState())
    }
}
