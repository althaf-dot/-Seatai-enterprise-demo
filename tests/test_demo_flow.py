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
    for marker in ["1. Choose your ticket", "2. Choose your seat", "Confirm Registration"]:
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


def test_v8_landing_page_builder_stage_and_preview():
    for step in ["event", "upload", "output", "design", "tickets", "landing", "publish"]:
        assert f'data-step="{step}"' in HTML
    # Landing builder sits before Publish in the staged flow
    assert HTML.index('id="landingBuilderPanel"') < HTML.index('id="publishPanel"')
    for marker in [
        "6. Landing Page Builder",
        'id="landingHeader"', 'id="landingTitle"', 'id="landingSubtitle"',
        'id="landingDescription"', 'id="landingRegisterText"', "Register Now",
        'id="landingContactName"', 'id="landingContactPhone"', 'id="landingContactEmail"',
        'id="landingFont"', 'id="landingAccent"', 'id="landingPictures"',
        "up to 3", "1.5 MB", "readAsDataURL",
        'id="landingLivePreview"', "Live preview",
        'id="landingFullPreviewBtn"', "Preview Full Landing Page",
        'id="eventLanding"', "el-header", "el-gallery", "el-contact", "Contact Us",
        "landingHtml", "data-landing-register",
    ]:
        assert marker in HTML
    # Persisted in localStorage payload and JSON export
    assert "payload.landing=flow.landing" in HTML
    assert "landing:readLanding()" in HTML


def test_v8_tier_customisation_presets_and_custom_tiers():
    for marker in [
        "tierPresets", "suggestedTierPreset", "renderSuggestedTiers",
        'id="applySuggestedTiersBtn"', "Apply Suggested Tiers",
        'id="saveCustomTierBtn"', "Save Custom Tier",
        'id="tierColor"', 'id="tierPriority"', "Priority (1 = highest)",
        "Exclusive", "Gold", "Silver",  # racing/F1 preset
        "Platinum", "Economy",  # theatre preset
        "VIP",  # stadium preset
        "tierCounts", "seats available",
        "sortedTierEntries",
    ]:
        assert marker in HTML
    # Ticket Builder maps whatever tiers exist (incl. custom) dynamically
    assert "Object.keys(tiers)" in HTML
    assert "payload.tiers=tiers" in HTML


def test_v8_minimal_registration_and_booking_map():
    # Only name, phone, email — in that order — with validation
    assert HTML.index('id="customerName"') < HTML.index('id="customerPhone"') < HTML.index('id="customerEmail"')
    for marker in [
        "Only name, phone number and email are needed",
        "Enter your full name", "Enter a valid phone number", "Enter a valid email address",
        "customer:{name,phone,email}",
    ]:
        assert marker in HTML
    # Booking map legend + states + summary/continue
    for marker in [
        "Available", "Selected", "Booked", "Unavailable",
        ".customer-seat.booked", "That seat is already booked",
        'id="bookingBar"', 'id="bookingSummary"', 'id="bookingContinueBtn"',
        "Continue to Registration",
    ]:
        assert marker in HTML


def test_v8_simple_customer_ux_no_clutter():
    # Published landing hides finder/categories/upcoming clutter
    assert "body.simple-landing .finder" in HTML
    assert "simple-landing" in HTML
    # One clear path with plain wording
    for marker in ["1. Choose your ticket", "2. Choose your seat", "3. Your details",
                   "Pick a ticket type. You will choose your seat next.",
                   "Optional — pictures, font, colour & contact"]:
        assert marker in HTML
