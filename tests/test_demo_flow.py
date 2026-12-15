from pathlib import Path

HTML = (Path(__file__).resolve().parents[1] / "frontend" / "demo.html").read_text()


def test_structural_flow_order_and_customer_registration():
    markers = [
        'id="landingView"',
        'id="eventBuilderPanel"',
        'id="outputStageBar"',
        'id="uploadStagePanel"',
        'id="designStagePanel"',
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


def test_v7_staged_editor_upload_paste_and_output():
    # Clear staged stepper: Event -> Upload -> Output -> Design -> Tickets -> Publish
    for step in ["event", "upload", "output", "design", "tickets", "publish"]:
        assert f'data-step="{step}"' in HTML
    assert "showSeatingStage" in HTML
    # Prominent upload path: drag/drop, choose file, Ctrl+V and paste button
    for marker in [
        'id="pasteDropZone"',
        'id="pasteBtn"',
        "Paste Screenshot / Image",
        "Ctrl",
        "navigator.clipboard.read",
        "addEventListener('paste'",
        "PDF, JPG/JPEG, PNG and WebP",
    ]:
        assert marker in HTML
    # Recognised output stage with rotate/flip/re-recognise and continue
    for marker in [
        "3. Recognised Output",
        'id="outputSummary"',
        'id="outputRotate90Btn"',
        'id="outputFlip180Btn"',
        'id="outputContinueBtn"',
        "Continue to Seating Design",
        "original recognised polygon",
    ]:
        assert marker in HTML


def test_v7_seat_shapes_themes_and_simplified_controls():
    # Seat shape selector, polygon default/preferred
    for shape in ["traditional", "polygon", "round"]:
        assert f'data-seat-shape="{shape}"' in HTML
    assert "seatShape:'polygon'" in HTML
    assert "Traditional Seat" in HTML
    assert "Recommended · recognised shape" in HTML
    # At least three themes
    for theme in ["midnight", "classic", "royal"]:
        assert f'data-seat-theme="{theme}"' in HTML
    # Shape applies to clean editor layout and customer selector; original
    # polygon is kept for the source overlay (useOriginal / showSource).
    assert "seatShapeElement" in HTML
    assert "state.showSource" in HTML
    assert "customer-seat" in HTML
    # Persisted in localStorage payload and JSON export
    assert "seatShape:state.seatShape" in HTML
    assert "seatTheme:state.seatTheme" in HTML
    assert "design:{seatShape:state.seatShape,seatTheme:state.seatTheme}" in HTML
    # Advanced controls collapsed; pattern/tier controls retained in design stage
    assert 'id="advancedEditor"' in HTML
    assert "<details" in HTML
    for marker in ["Pattern Selection", "Tier Priority & Ticket Price", "applyPatternBtn", "applyTierBtn"]:
        assert marker in HTML
