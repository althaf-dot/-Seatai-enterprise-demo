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
    assert "available</strong>" in HTML
    assert "localStorage.setItem(flowKey" in HTML


def test_refined_public_structure_patterns():
    for marker in ["Find your event", "Upcoming Events", "eventCategories", "siteFooter", "ticket-line", "qty-stepper", "Basket"]:
        assert marker in HTML


def test_v7_staged_editor_upload_paste_and_output():
    # Clear staged stepper: Event -> Upload -> Output -> Design -> Tickets -> Publish
    for step in ["event", "tickets", "upload", "design", "publish"]:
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
        "PDF, JPG, PNG and WebP",
    ]:
        assert marker in HTML
    # Recognised output stage with rotate/flip/re-recognise and continue
    for marker in [
        "Check seats",
        'id="outputSummary"',
        'id="outputRotate90Btn"',
        'id="outputFlip180Btn"',
        'id="outputContinueBtn"',
        "Looks right — Continue",
        "original recognised polygon",
    ]:
        assert marker in HTML


def test_v7_seat_shapes_themes_and_simplified_controls():
    # Seat shape selector, polygon default/preferred
    for shape in ["traditional", "polygon", "round"]:
        assert f'data-seat-shape="{shape}"' in HTML
    assert "seatShape:'polygon'" in HTML
    assert "Traditional" in HTML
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
    for marker in ["Select seats", "2. Choose ticket", "applyPatternBtn", "applyTierBtn"]:
        assert marker in HTML


def test_v8_landing_page_builder_stage_and_preview():
    for step in ["event", "tickets", "upload", "design", "landing", "publish"]:
        assert f'data-step="{step}"' in HTML
    # Landing builder sits before Publish in the staged flow
    assert HTML.index('id="landingBuilderPanel"') < HTML.index('id="publishPanel"')
    for marker in [
        "5. Event page",
        'id="landingHeader"', 'id="landingTitle"', 'id="landingSubtitle"',
        'id="landingDescription"', 'id="landingRegisterText"', "Register Now",
        'id="landingContactName"', 'id="landingContactPhone"', 'id="landingContactEmail"',
        'id="landingFont"', 'id="landingAccent"', 'id="landingPictures"',
        "up to 3", "1.5 MB", "readAsDataURL",
        'id="landingLivePreview"', "Live preview",
        'id="landingFullPreviewBtn"', "Preview event page",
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
        "Your name, phone and email.",
        "Enter your full name", "Enter a valid phone number", "Enter a valid email address",
        "customer:{name,phone,email}",
    ]:
        assert marker in HTML
    # Booking map legend + states + summary/continue
    for marker in [
        "Available", "Selected", "Booked", "Unavailable",
        ".customer-seat.booked", "That seat is Booked / Taken",
        'id="bookingBar"', 'id="bookingSummary"', 'id="bookingContinueBtn"',
        "Continue →",
    ]:
        assert marker in HTML


def test_v8_simple_customer_ux_no_clutter():
    # Published landing hides finder/categories/upcoming clutter
    assert "body.simple-landing .finder" in HTML
    assert "simple-landing" in HTML
    # One clear path with plain wording
    for marker in ["1. Choose your ticket", "2. Choose your seat", "3. Your details",
                   "Pick a ticket type. You will choose your seat next.",
                   "More options — font & colour"]:
        assert marker in HTML


def test_v9_simple_ui_declutter():
    # Plain short stage labels, one primary Continue per stage, secondary Back links
    for marker in ["1. Event", "2. Tickets", "3. Upload", "4. Design seats",
                   "5. Event page", "6. Publish",
                   "Follow the steps. One thing at a time.", "back-link",
                   "Done — Continue"]:
        assert marker in HTML
    # Secondary/advanced controls collapsed under More options; KPIs hidden by default
    assert HTML.count("More options") >= 8
    assert "#seatingKpis{display:none!important}" in HTML
    assert "details.more-options" in HTML
    # Larger touch targets / consistent type
    assert "min-height:48px" in HTML
    # Published customer page: no nav links, basket or footer clutter
    assert "body.simple-landing .site-nav a" in HTML
    assert "body.simple-landing .basket-pill" in HTML
    assert "body.simple-landing #siteFooter" in HTML
    # Design default: shape + suggested tiers + apply; theme/custom collapsed
    assert "More options — theme" in HTML
    assert "More options — bulk presets" in HTML
    assert "Apply Suggested Tiers" in HTML and "Apply tier" in HTML
    # Landing builder default fields visible, font/colour collapsed
    assert HTML.index('id="landingPictures"') < HTML.index("More options — font & colour")
    assert HTML.index('id="landingContactName"') < HTML.index("More options — font & colour")
    # Sidebar reduced to simple steps (no accuracy/venue jargon cards)
    assert "Simple steps" in HTML
    assert "Accuracy control" not in HTML
    assert "Supported venues" not in HTML


def test_v10_optional_server_save_collapsed():
    for marker in ["More options — Save to server (optional organiser account)",
                   'id="saveToServerBtn"', 'id="publishToServerBtn"',
                   "/api/v1/auth/", "/api/v1/layouts/", "/landing-page/publish",
                   "The demo still works without an account"]:
        assert marker in HTML


def test_v10_public_booking_journey_markers():
    for marker in ['id="publicBookingView"', "1. Choose your ticket", "2. Choose your seat",
                   "3. Your details", "/seat-map", "/registrations",
                   "Registration confirmed", "inventory/generate", "ticket-categories"]:
        assert marker in HTML

def test_builder_grid_not_overridden_by_view_block():
    html=HTML
    assert '#builderView.active{display:grid;grid-template-columns:220px minmax(0,1fr)' in html
    assert '@media(max-width:1120px){#builderView.active{grid-template-columns:minmax(0,1fr)}#builderView aside{display:none}}' in html


def test_professional_taskbar_analytics_and_entry_pages():
    for marker in ['class="taskbar"', 'id="taskbar"', "Organiser Builder",
                   "Customer Page", "Public Event", 'id="organiserStatus"',
                   'class="analytics-bar"', 'id="analyticsBar"',
                   'id="aTotal"', 'id="aAvailable"', 'id="aBooked"',
                   'id="aReview"', 'id="aTiers"', "function updateAnalytics()",
                   "location.hash==='#builder'"]:
        assert marker in HTML, marker
    from pathlib import Path
    organiser = (Path(__file__).resolve().parents[1] / "frontend" / "organiser.html").read_text()
    book = (Path(__file__).resolve().parents[1] / "frontend" / "book.html").read_text()
    assert "demo.html#builder" in organiser
    assert "demo.html?event=" in book and "encodeURIComponent(slug)" in book


def test_no_dummy_heading_data_zoom_bar_and_more_shapes():
    for marker in ['New Event', 'id="zoomSlider"', 'id="zoomInBtn"',
                   'id="zoomOutBtn"', 'id="zoomFitBtn"', 'function setZoomPercent',
                   'Wheel/trackpad scrolling must not resize the map',
                   'data-seat-shape="square"', 'data-seat-shape="diamond"',
                   'data-seat-shape="hexagon"', 'data-seat-shape="chair"',
                   "const flowKey='seatai_demo_v10'"]:
        assert marker in HTML, marker
    assert 'HARBORLIGHT' not in HTML
    assert 'value="Cochin Grand Stadium Night"' not in HTML
    assert 'scroll to zoom' not in HTML
    assert "addEventListener('wheel'" not in HTML


def test_customer_map_autofit_booked_taken_and_section_panels():
    for marker in ["function fittedSeatViewBox(svg,seats)", "function seatBounds(seats)",
                   "fittedSeatViewBox(svg,disp)", "fittedSeatViewBox(svg,seats)",
                   "sectionPanels(disp)", "rowGuides(disp)",
                   "sectionPanels(seats)", "rowGuides(seats)",
                   'class="section-panel"', 'class="section-label"', 'class="row-guide"',
                   "function enlargedSeat(", "function bookedMark(s)", "function selectedMark(s)",
                   "booked-x", "selected-check", "Booked / Taken",
                   "seatMapLegend(", "legend-swatch",
                   "That seat is Booked / Taken",
                   ".customer-seat.booked{fill:#94a3b8!important",
                   ".customer-seat.chosen{fill:#22c55e!important"]:
        assert marker in HTML, marker
    # zoom tune bar kept
    assert 'id="zoomSlider"' in HTML and "function setZoomPercent" in HTML


def test_racing_theme_clustered_map_orientation_and_sticky_summary():
    for marker in ["Racing-inspired professional theme",
                   "--race-red:#e10600", "--race-orange:#ff7a1a",
                   "linear-gradient(135deg,var(--race-red),var(--race-orange))",
                   ".taskbar{background:rgba(5,13,29,.96);border-bottom:2px solid var(--race-red)}",
                   ".analytics-bar .stat{", "border-top:3px solid var(--race-orange)",
                   ".el-hero{background:linear-gradient(135deg,#07142a",
                   'class="seat-map-shell"', 'class="orientation-bar"',
                   "▲ Screen / Track this way",
                   "Orientation guide only — seats are shown from the approved recognised layout.",
                   ".booking-bar{position:sticky;bottom:0",
                   'id="publicLegend"', "publicLegend", 'class="tier-price"',
                   "medianSeatSize(seats)*1.75",
                   "function enlargedSeat(s,cls,fill,title,scale=1.22)",
                   ".customer-seat.chosen{fill:#22c55e!important",
                   ".customer-seat.booked{fill:#94a3b8!important",
                   "Booked / Taken", 'id="zoomSlider"',
                   "seatShape:'polygon'"]:
        assert marker in HTML, marker
    # orientation guide appears on both customer and public maps
    assert HTML.count("▲ Screen / Track this way") == 2
    assert HTML.count('class="seat-map-shell"') == 2


def test_recognised_heading_ocr_display_and_edit():
    html = Path("frontend/demo.html").read_text()
    assert "headingInputCheck" in html
    assert "Recognised heading (editable)" in html
    assert "ocr_tesseract" in html
    assert "Heading read by OCR from your plan" in html


def test_three_updates_order_heading_landing_and_zero_qty():
    steps = ['data-step="event"', 'data-step="tickets"', 'data-step="upload"',
             'data-step="design"', 'data-step="landing"', 'data-step="publish"']
    positions = [HTML.index(step) for step in steps]
    assert positions == sorted(positions)
    assert 'data-step="output"' not in HTML
    for marker in ["Ticket colour", 'data-field="color"', "Set tickets and colours now",
                   "goStep('tickets')", "showSeatingStage('upload')"]:
        assert marker in HTML, marker
    # Heading: cleared event name -> New Event, never filename/layout gibberish
    assert "displayHeading" in HTML and "'New Event'" in HTML
    assert 'id="venueTitle">New Event<' in HTML
    # Event page auto-fetch + venue/location editable
    for marker in ["syncLandingFromEvent", 'id="eventLocation"', 'id="landingVenue"',
                   'id="landingLocation"', "setIf('landingTitle',e.name)"]:
        assert marker in HTML, marker
    # Customer quantity defaults to 0 everywhere, +/- only
    assert 'id="customerQty" value="0" min="0"' in HTML
    assert 'id="publicQty" value="0"' in HTML
    assert "qty:0" in HTML
    assert "Add ticket quantity with + first" in HTML
    assert "qty>0&&seats.length===qty" in HTML
    # Selecting a ticket never sets a number: switching resets to 0, only +/- changes it
    assert 'id="customerQty" value="0" min="0" max="10" readonly' in HTML
    assert "function resetCustomerQty()" in HTML
    assert "if(flow.selectedTicketId!==b.dataset.selectTicket)resetCustomerQty()" in HTML
    assert "(switching?0:(+$('customerQty').value||0))+(+b.dataset.qty)" in HTML
    assert "resetCustomerQty();publicBooking.qty=0" in HTML
    assert "name==='customerView'&&!$('customerView').classList.contains('active')" in HTML


def test_quick_tier_assignment_presets():
    for marker in ["Bulk presets", 'data-quick-assign="selected"',
                   'data-quick-assign="alternate_seats"',
                   'data-quick-assign="alternate_rows"',
                   'data-quick-assign="front_rows"',
                   'data-quick-assign="back_rows"',
                   'data-quick-assign="section"',
                   'data-quick-assign="whole"',
                   'id="quickRowCount"',
                   "Preset: Front = Premium, Back = Standard",
                   'id="undoAssignBtn"', 'id="resetAssignBtn"',
                   "function quickAssign", "function assignTierToSeats"]:
        assert marker in HTML, marker


def test_design_panel_scroll_tier_first_and_gibberish_heading():
    # Right panel independently scrollable under sticky taskbar
    assert "#seatingSidePanels{position:sticky;top:76px;max-height:calc(100vh - 92px);overflow-y:auto" in HTML
    # Tier/premium assignment before seat shapes, compact shape grid
    assert HTML.index('id="tierAssignPanel"') < HTML.index('id="designStagePanel"')
    assert "2. Choose ticket" in HTML
    assert "1. Select ring / row / seats" in HTML
    assert ".shape-grid{grid-template-columns:repeat(4,1fr)" in HTML
    # Gibberish OCR heading suppressed; event name wins, else New Event
    for marker in ["function plausibleHeading", "function displayHeading",
                   "conf<0.55", "avg<3.2", "mapHeading()"]:
        assert marker in HTML, marker


def test_design_map_sticky_right_panel_scrolls():
    assert "#seatingWorkspace>section.card:first-child{position:sticky;top:76px" in HTML
    assert "max-height:calc(100vh - 92px);overflow:hidden" in HTML
    assert "#seatingSidePanels{position:sticky;top:76px;max-height:calc(100vh - 92px);overflow-y:auto" in HTML
    assert HTML.index('id="tierAssignPanel"') < HTML.index('id="designStagePanel"')

def test_ring_row_selection_simple():
    html = HTML
    assert 'id="ringRowButtons"' in html
    assert "Select ring / row" in html
    assert "function renderRingRowButtons" in html
    assert "function selectRingRow" in html
    assert "data-ring-row" in html
    assert "Alternate rings / rows" in html
    assert "isRingLayout" in html


def test_clean_layout_serialize_and_simple_design_view():
    # Clean layout toggle default on, original overlay remains for Upload/Check
    for marker in ['id="cleanLayoutToggleBtn"', 'id="customerCleanToggleBtn"',
                   "Clean layout: On", "cleanLayout:true",
                   "function cleanLayoutSeats", "function displaySeats",
                   "serial_code", "quadFitY"]:
        assert marker in HTML, marker
    # Design: one clear view, only 3 steps visible, bulk/shapes collapsed
    assert "1. Select ring / row / seats" in HTML
    assert "2. Choose ticket" in HTML
    assert "3. OK — apply" in HTML
    assert 'id="bulkOkBtn"' in HTML and "OK — Apply ticket" in HTML
    assert 'id="bulkSelectionSummary"' in HTML
    assert "More options — bulk presets" in HTML
    assert "More options — theme" in HTML
    # 3-step order in the panel: select -> ticket -> OK, presets after OK
    assert HTML.index("1. Select ring / row / seats") < HTML.index('id="tierButtons"')
    assert HTML.index('id="tierButtons"') < HTML.index('id="bulkOkBtn"')
    assert HTML.index('id="bulkOkBtn"') < HTML.index("More options — bulk presets")
    assert HTML.index('id="bulkOkBtn"') < HTML.index('id="seatShapeGridVisible"')


def test_visible_seat_shape_selector_and_serials():
    # Seat shape selector visible in Design panel, not buried in More options
    assert 'id="seatShapeGridVisible"' in HTML
    visible = HTML.index('id="seatShapeGridVisible"')
    assert HTML.index('id="bulkOkBtn"') < visible
    for shape in ["traditional", "polygon", "round", "square", "diamond", "hexagon", "chair"]:
        assert f'data-seat-shape="{shape}"' in HTML[visible:visible + 2000]
    assert "function ensureSeatSerials" in HTML
    assert "serial_number" in HTML and "serial_code" in HTML


def test_output_matches_input_oval_no_overlap_centre_serials():
    # Ring/quadrant sections: labels only outside, no overlapping filled panels
    for marker in ["function isRingSeats(seats)", "function annotateFacing(seats)",
                   "function seatSerialLabel(s,large=false,below=false)",
                   "function centreStage(seats)", "function centreStageLabel()",
                   "centreStage(disp)", "centreStage(seats)",
                   "seatSerialLabel(s,state.showLabels,!!mark)",
                   "seatSerialLabel(s,false,booked||chosen)",
                   "seatSerialLabel(seat,false,booked||selected)",
                   "facing_angle", "s.facing_angle",
                   "const aspect=Math.min(2.2,Math.max(0.55,(b.width-unit)",
                   "ry=rx/aspect",
                   "'RACE TRACK'", "'TRACK / STAGE'",
                   'class="centre-stage"', 'class="centre-label"',
                   'class="seat-serial', "ring-guide"]:
        assert marker in HTML, marker
    # No NORTH/EAST/SOUTH/WEST labels on the map at all: cardinal section
    # names are filtered out of sectionPanels (data/tooltips keep them).
    assert ".filter(e=>!/^(north|south|east|west)$/i.test(e.name.trim()))" in HTML
    assert "key==='NORTH'" not in HTML and "key==='EAST'" not in HTML


def test_serial_labels_upright_no_duplicate_shape_panel():
    html = HTML
    assert 'seat-serial-wrap' in html
    assert 'textLength' not in html.split('function seatSerialLabel')[1].split('function centreStageLabel')[0]
    assert 'More options — seat shape &amp; theme' not in html
    assert html.count('data-seat-shape="') == 7
    assert 'seatShapeGridVisible' in html


def test_chair_always_upright_one_direction_labels_upright():
    # Althaf: chair/traditional seats are one proper direction everywhere,
    # top facing up, straight alignment. The chair design must NOT rotate
    # with seat location around a ring/row and must never be inverted.
    # facing_angle may stay in the data, but rendering ignores it.
    chair_branch = HTML.split("if(shape==='chair'||shape==='traditional')")[1].split(
        "return `<polygon")[0]
    assert "traditionalPath(s)" in chair_branch
    assert "rotate(" not in chair_branch
    assert "s.facing_angle" not in chair_branch
    # Upright silhouette, top up: narrow rounded backrest at the top
    # (x + 18%..82% of width at y), stepping out at 42% height to the
    # wide seat base at the bottom (full width at y + h). The previous
    # wide-top / narrow-stem path read as an inverted chair.
    path_fn = HTML.split("function traditionalPath(s)")[1].split(
        "function seatShapeElement")[0]
    assert "Upright chair, top up" in path_fn
    assert "M ${x+w*.18+r} ${y}" in path_fn
    assert "V ${y+h*.42} H ${x+w}" in path_fn
    assert "Q ${x+w} ${y+h} ${x+w-r} ${y+h}" in path_fn
    assert "V ${y+h*.42} H ${x+w*.18}" in path_fn
    # Old inverted geometry is gone.
    assert "V ${y+h*.58} H ${x+w*.82}" not in path_fn
    assert "const rot=(facing-90)" not in HTML
    # Serial pill is separate and stays upright; centre label stays.
    assert "seat-serial-wrap" in HTML
    assert "'RACE TRACK'" in HTML
    # No cardinal map labels anywhere in sectionPanels.
    panels = HTML.split("function sectionPanels(seats)")[1].split(
        "function rowGuides(seats)")[0]
    assert "/^(north|south|east|west)$/i" in panels
    for word in ["'NORTH'", "'SOUTH'", "'EAST'", "'WEST'"]:
        assert word not in panels


def test_background_matches_input_inner_fit_aisles_preserved():
    for marker in ["function layoutBackground()", "function backgroundExtent(seats)",
                   "state.backgroundHint=map.background",
                   "bg?.shape==='ellipse'", "fitRx", "fitRy",
                   "Preserve section/aisle gaps",
                   "never rotated or inverted against the uploaded plan",
                   "fill-opacity:.62"]:
        assert marker in HTML, marker
    # Centre/background renders before seats (seats on top) in every map.
    for order in ["sectionPanels(disp)+rowGuides(disp)+centreStage(disp)",
                  "sectionPanels(seats)+rowGuides(seats)+centreStage(seats)"]:
        assert order in HTML


def test_alignment_alternate_sequence_and_column_selection():
    # Serial position is authoritative: ensureSeatSerials rewrites
    # position_in_row/column_index so alternate/column patterns follow the
    # visible serial sequence one-after-another, never stale positions.
    assert "x.position_in_row=per[r];x.column_index=per[r]" in HTML
    assert "function seatPosition(s)" in HTML
    assert "seats=state.seats.filter(s=>seatPosition(s)%2===1)" in HTML
    assert "case 'odd_positions':return seatPosition(s)%2===1" in HTML
    assert "Alternate seats (one-after-one, odd serials)" in HTML
    # Alternate rings/rows by ring/row group order, not raw row_index.
    assert "keys.indexOf(ringRowKey(s))%2===0" in HTML
    # Column / Position selection visible in Design step 1.
    assert 'id="columnButtons"' in HTML
    assert "function selectColumn(pos)" in HTML
    assert "function renderColumnButtons()" in HTML
    assert "data-column=" in HTML
    assert "one connected line through every row/ring" in HTML
    # Parallel alignment: concentric equal-step rings, serial 1 at top,
    # perfectly even angular spacing; parallel rows, shared column grid.
    for marker in ["Parallel concentric rings", "stepRx", "rx=rx1+gi*stepRx",
                   "evenRingAngles(sorted.length)",
                   "Parallel rows + aligned columns", "colX", "stepY",
                   "curveFit"]:
        assert marker in HTML, marker


def test_selection_patterns_audit_custom_gap_and_ring_order():
    # Every 3rd seat = positions 1,4,7,... per ring (screenshot-verified);
    # custom gap 0/0/0 resets to defaults 1/1/1 instead of selecting all;
    # row/alternate patterns use ring/row group order, not raw row_index.
    assert "(seatPosition(s)-1)%3===0" in HTML
    assert "if(!(start>=1)&&!(take>=1)&&!(skip>=1)){start=1;take=1;skip=1}" in HTML
    assert "$('gapStart').value=start;$('gapTake').value=take;$('gapSkip').value=skip" in HTML
    assert "rowOrder.indexOf(ringRowKey(s))%2===0" in HTML
    assert "ringRowKey(s)===ringRowKey(first)" in HTML


def test_even_ring_spacing_neat_series_and_multi_select():
    # Neat clean layout: full rings use perfectly even angular spacing
    # (every gap exactly 360/count) so serials run in a clear clockwise
    # series R1-1, R1-2, ... with no irregular quadrant gaps. Serial 1 at
    # the top of every ring; equal radial step between concentric rings.
    for marker in ["function evenRingAngles(count)",
                   "i*2*Math.PI/Math.max(1,count)",
                   "-Math.PI/2+evenAngles[i]",
                   "perfectly even angular spacing",
                   "neat clockwise series"]:
        assert marker in HTML, marker
    assert "quadrantRingAngles" not in HTML
    # Chain highlight neat and chain list readable.
    assert ".seat.selected{stroke:#fff;stroke-width:3;" in HTML
    assert "line-height:1.65;font-size:13px" in HTML
    # Multi-select: visible toggle in Design step 1 with selected count;
    # plain click toggles many when on, Ctrl/Shift-click always adds/removes,
    # then choose ticket -> OK assigns the selected seats.
    for marker in ['id="multiSelectToggleBtn"', "Multi-select: Off",
                   'id="multiSelectCount"', "0 selected",
                   "multiSelect:false",
                   "state.multiSelect=!state.multiSelect",
                   "selectSeat(el.dataset.id,state.multiSelect||e.shiftKey||e.ctrlKey||e.metaKey)",
                   "msc.textContent=`${selected.length} selected`",
                   "click seats one by one"]:
        assert marker in HTML, marker
    # Toggle sits in Design step 1, before step 2 Choose ticket / OK.
    assert HTML.index('id="multiSelectToggleBtn"') < HTML.index("2. Choose ticket")
    assert HTML.index('id="multiSelectToggleBtn"') < HTML.index('id="bulkOkBtn"')


def test_chain_select_replaces_pattern_as_main_selection():
    # Chain select is the prominent main selector in Design step 1: click a
    # seat to start, drag/touch-drag through seats in any direction adding
    # them in order, click a selected seat to remove it, release stops.
    # Ring/row, position/column, individual and multi/Ctrl/Shift selection
    # stay; pattern selection is demoted to More options.
    for marker in ['id="chainSelectToggleBtn"', "Chain select: Off",
                   'id="chainSelectionList"', "chainSelect:false",
                   "chainOrder:[]", "function chainAdd(id)",
                   "function chainRemove(id)", "function chainPointerDown(e,id)",
                   "function chainPointerMove(e)", "function chainPointerUp()",
                   "document.elementFromPoint(x,y)",
                   "state.chainOrder.push(id)",
                   "serials.join(' → ')",
                   "More options — pattern selection"]:
        assert marker in HTML, marker
    # Chain toggle before Choose ticket / OK; ring/row + column still present.
    assert HTML.index('id="chainSelectToggleBtn"') < HTML.index("2. Choose ticket")
    assert HTML.index('id="chainSelectToggleBtn"') < HTML.index('id="bulkOkBtn"')
    assert 'id="ringRowButtons"' in HTML and 'id="columnButtons"' in HTML
    assert 'id="multiSelectToggleBtn"' in HTML
    # Pattern panel is collapsed under More options, after Design step 1.
    assert HTML.index("More options — pattern selection") > HTML.index('id="bulkOkBtn"')


def test_position_column_is_connected_radial_line_not_same_serial():
    # Rings have different counts (14/16/20), so the same serial sits at a
    # different angle on each ring and higher Positions looked random.
    # Position buttons follow the largest (usually outer) ring and each
    # Position picks the nearest seat in every ring at that same angle,
    # forming one connected radial line; rows pick the same x per section.
    for marker in ["function columnSelectionMap()",
                   "function columnSeats(pos)",
                   "nearest seat in every ring at that angle",
                   "radial line — nearest seat in every ring at that angle",
                   "column (same x in every row)",
                   "one connected line through every row/ring",
                   "bestDist<=Math.PI/Math.max(1,group.length)*1.15",
                   "if(best&&bestDist<=tol)map.get(idx+1).push(best)"]:
        assert marker in HTML, marker
    # Old same-serial column matching is gone.
    assert "state.seats.filter(s=>seatPosition(s)===pos)" not in HTML
    assert "same serial position in every" not in HTML
