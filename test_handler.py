import pytest
from decimal import Decimal
from handler import execute_action, handle_webhook

def test_compute_fee_structure_invariants():
    """Test primary action with standard payload and verify fee calculations."""
    payload = {
        "listing_type": "premium",
        "price": 199.9,
        "category_id": "MLB1234",
        "tax_regime": "Simples",
        "shipping_option": "full",
        "units_sold_last_month": 350,
        "has_promotion": False
    }
    result = execute_action("compute_fee_structure", payload, {})
    
    # 199.9 * 0.19 = 37.981 -> 37.98
    assert result["fee_amount"] == 37.98
    assert result["rate_applied"] == 0.19
    assert isinstance(result["fee_amount"], float)

def test_secondary_actions_edge_cases():
    """Test tax liability and shipping optimization with B2B edge cases."""
    # Test Tax Liability
    payload_tax = {"price": 1000.0, "listing_type": "classic", "tax_regime": "Lucro Presumido"}
    # Fee: 1000 * 0.11 = 110.00. Net: 890.00. Tax: 890 * 0.16 = 142.40
    tax_result = execute_action("estimate_tax_liability", payload_tax, {})
    assert tax_result["net_revenue"] == 890.0
    assert tax_result["estimated_tax"] == 142.40

    # Test Shipping Optimization
    payload_ship = {"price": 500.0, "shipping_option": "full"}
    ship_result = execute_action("optimize_shipping_deduction", payload_ship, {})
    assert ship_result["optimized_shipping_cost"] == 25.00
    assert ship_result["status"] == "optimized"

def test_handle_webhook_integration():
    """Verify webhook classification logic."""
    payload = {"price": 100.0}
    
    # Test valid event
    res_paid = handle_webhook("orders/paid", payload, {})
    assert res_paid["handled"] is True
    assert res_paid["event_type"] == "orders/paid"
    assert "data" in res_paid
    
    # Test unknown event
    res_unknown = handle_webhook("unknown.event", payload, {})
    assert res_unknown["handled"] is False
    assert res_unknown["data"] == {}

def test_boundary_and_invalid_values():
    """Test resilience against zero, negative, and malformed inputs."""
    # Zero price
    zero_res = execute_action("compute_fee_structure", {"price": 0}, {})
    assert zero_res["fee_amount"] == 0.0
    
    # Negative price (should return 0 per logic)
    neg_res = execute_action("compute_fee_structure", {"price": -50}, {})
    assert neg_res["fee_amount"] == 0.0
    
    # Invalid price format
    with pytest.raises(ValueError, match="Invalid price format"):
        execute_action("compute_fee_structure", {"price": "abc"}, {})
        
    # Unknown action
    unknown_action = execute_action("invalid_action", {"price": 10}, {})
    assert unknown_action["status"] == 400
    assert "error" in unknown_action

def test_fixed_cost_threshold():
    """Verify the fixed cost logic boundary (79.00)."""
    # Below threshold (78.99) -> includes 6.00 fixed cost
    # 78.99 * 0.11 = 8.6889 -> 8.69 + 6.00 = 14.69
    below = execute_action("compute_fee_structure", {"price": 78.99, "listing_type": "classic"}, {})
    assert below["fee_amount"] == 14.69
    
    # At threshold (79.00) -> no fixed cost
    # 79.00 * 0.11 = 8.69
    at = execute_action("compute_fee_structure", {"price": 79.00, "listing_type": "classic"}, {})
    assert at["fee_amount"] == 8.69