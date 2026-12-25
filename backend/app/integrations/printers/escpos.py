"""ESC/POS Thermal Receipt & Kitchen Ticket (KOT) formatter."""
from typing import List


def format_thermal_receipt(
    *,
    restaurant_name: str,
    branch_name: str,
    gstin: str | None,
    invoice_number: str,
    items: List[dict],
    subtotal: float,
    cgst: float,
    sgst: float,
    grand_total: float,
) -> str:
    lines = [
        "=" * 32,
        restaurant_name.center(32),
        branch_name.center(32),
    ]
    if gstin:
        lines.append(f"GSTIN: {gstin}".center(32))
    lines.extend([
        "-" * 32,
        f"Invoice: {invoice_number}",
        "-" * 32,
    ])
    for it in items:
        name = str(it["description"])[:18].ljust(18)
        qty = str(it["quantity"]).rjust(3)
        amt = f"{it['line_total']:.2f}".rjust(9)
        lines.append(f"{name}{qty} {amt}")
    lines.extend([
        "-" * 32,
        f"{'Subtotal':<20}{subtotal:>12.2f}",
        f"{'CGST':<20}{cgst:>12.2f}",
        f"{'SGST':<20}{sgst:>12.2f}",
        "=" * 32,
        f"{'GRAND TOTAL':<20}{grand_total:>12.2f}",
        "=" * 32,
        "Thank you! Powered by PAAKGHAR".center(32),
    ])
    return "\n".join(lines)

