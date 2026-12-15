from pathlib import Path

HTML = (Path(__file__).resolve().parents[1] / "frontend" / "demo.html").read_text()


def test_structural_flow_order_and_customer_registration():
    markers = [
        'id="landingView"',
        'id="eventBuilderPanel"',
        '2A. Seating Setup — Upload & Analyse',
        '2B. Seating Selector',
        '2C. Tier Priority',
        'id="ticketBuilderPanel"',
        'id="publishPanel"',
    ]
    positions = [HTML.index(marker) for marker in markers]
    assert positions == sorted(positions)
    for marker in ["1. Select ticket type", "2. Select your seat", "Confirm Registration"]:
        assert marker in HTML


def test_ticket_builder_maps_audience_to_tier_and_availability():
    assert "Who is it for?" in HTML
    assert "ticketAvailability" in HTML
    assert "available</strong> from finalised seating" in HTML
    assert "localStorage.setItem(flowKey" in HTML


def test_refined_public_structure_patterns():
    for marker in ["Find your event", "Upcoming Events", "eventCategories", "siteFooter", "ticket-line", "qty-stepper", "Basket"]:
        assert marker in HTML
