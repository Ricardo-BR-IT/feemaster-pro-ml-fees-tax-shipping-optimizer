import json
import hashlib
import hmac
import re
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime, timezone
from typing import Any, Dict, Optional

class FeeMasterEngine:
    """Core domain logic for FeeMaster Pro - ML Fee & Tax Optimization."""
    
    FEES = {"classic": Decimal("0.11"), "premium": Decimal("0.19")}
    FIXED_COST_THRESHOLD = Decimal("79.00")
    FIXED_COST = Decimal("6.00")
    TAX_RATES = {"Simples": Decimal("0.06"), "Lucro Presumido": Decimal("0.16")}

    @classmethod
    def compute_fee_structure(cls, price: Decimal, listing_type: str) -> Dict[str, Any]:
        """Calculates ML fees including fixed cost tiers."""
        if price <= 0:
            return {"fee_amount": 0.0, "rate_applied": 0.0}
        rate = cls.FEES.get(listing_type, Decimal("0.19"))
        fee_pct = price * rate
        fixed = cls.FIXED_COST if price < cls.FIXED_COST_THRESHOLD else Decimal("0.00")
        total_fee = (fee_pct + fixed).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return {"fee_amount": float(total_fee), "rate_applied": float(rate)}

    @classmethod
    def estimate_tax(cls, net_revenue: Decimal, regime: str) -> Decimal:
        """Calculates tax liability based on regime."""
        return (net_revenue * cls.TAX_RATES.get(regime, Decimal("0.06"))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

def execute_action(action: str, payload: dict, tenant_ctx: dict) -> dict:
    """Executes domain-specific optimization logic."""
    try:
        price = Decimal(str(payload.get("price", 0)))
    except Exception:
        raise ValueError("Invalid price format")
        
    listing_type = payload.get("listing_type", "premium")
    regime = payload.get("tax_regime", "Simples")
    
    if action == "compute_fee_structure":
        return FeeMasterEngine.compute_fee_structure(price, listing_type)
    
    elif action == "estimate_tax_liability":
        fees = FeeMasterEngine.compute_fee_structure(price, listing_type)
        net = price - Decimal(str(fees["fee_amount"]))
        tax = FeeMasterEngine.estimate_tax(net, regime)
        return {"net_revenue": float(net), "estimated_tax": float(tax)}
    
    elif action == "optimize_shipping_deduction":
        is_full = payload.get("shipping_option") == "full"
        savings = (price * Decimal("0.05")) if is_full else Decimal("0.00")
        return {"optimized_shipping_cost": float(savings.quantize(Decimal("0.01"))), "status": "optimized"}
    
    return {"error": "Unknown action", "status": 400}

def handle_webhook(event_type: str, payload: dict, tenant_ctx: dict) -> dict:
    """Classifies and processes Mercado Livre webhooks."""
    handled = False
    result = {}
    
    if event_type in ["orders/paid", "order.created"]:
        result = execute_action("compute_fee_structure", payload, tenant_ctx)
        handled = True
    elif event_type == "invoice.payment_failed":
        result = {"alert": "Immediate action required: Payment failure detected."}
        handled = True
        
    return {
        "handled": handled,
        "event_type": event_type,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "data": result
    }

def verify_signature(secret: str, message: str, signature: str) -> bool:
    """Verifies HMAC-SHA256 signature for secure webhook delivery."""
    mac = hmac.new(secret.encode(), message.encode(), hashlib.sha256)
    return hmac.compare_digest(mac.hexdigest(), signature)

def get_api_client(tenant_ctx: dict) -> Optional[dict]:
    """Helper for authenticated ML API sync."""
    token = tenant_ctx.get("access_token")
    if not token:
        return None
    return {"status": "ready", "token_masked": f"{token[:4]}****"}

if __name__ == "__main__":
    sample_payload = {"listing_type": "premium", "price": 199.9, "tax_regime": "Simples", "shipping_option": "full"}
    print(json.dumps(execute_action("estimate_tax_liability", sample_payload, {})))