/**
 * SeatAI Enterprise — Interactive Prototype Logic
 * Demonstration-only client-side application using LocalStorage, Chart.js, and simulated AI rules.
 */

(function () {
  'use strict';

  const STORAGE_KEY = 'seatai_enterprise_demo_v1';

  // Centralized Sample Dataset Configuration (easy to modify)
  const SECTION_CONFIG = [
    { name: 'VIP Front', rows: ['A', 'B'], seatsPerRow: 8, price: 120, yOffset: 10 },
    { name: 'Main Floor', rows: ['C', 'D', 'E'], seatsPerRow: 8, price: 80, yOffset: 40 },
    { name: 'East Balcony', rows: ['F', 'G'], seatsPerRow: 8, price: 55, yOffset: 75 },
    { name: 'West Balcony', rows: ['H', 'I'], seatsPerRow: 8, price: 55, yOffset: 105 }
  ];

  // Historical 6-day baseline trends (Day 7 "Today" is computed dynamically from live bookings)
  const HISTORICAL_TREND_BASELINE = [
    { label: '6d ago', bookings: 18 },
    { label: '5d ago', bookings: 22 },
    { label: '4d ago', bookings: 19 },
    { label: '3d ago', bookings: 27 },
    { label: '2d ago', bookings: 31 },
    { label: 'Yesterday', bookings: 29 }
  ];

  const BOOKING_PERIODS = ['Morning', 'Afternoon', 'Evening', 'Night'];

  const SAMPLE_CUSTOMERS = [
    { name: 'Aarav Patel', email: 'aarav.patel@example.com', phone: '+1-555-0101' },
    { name: 'Elena Rostova', email: 'elena.r@example.com', phone: '+1-555-0102' },
    { name: 'Marcus Chen', email: 'm.chen@example.com', phone: '+1-555-0103' },
    { name: 'Sophia Alverez', email: 'sophia.a@example.com', phone: '+1-555-0104' },
    { name: 'Liam OConnor', email: 'liam.oc@example.com', phone: '+1-555-0105' },
    { name: 'Nadia Hassan', email: 'nadia.h@example.com', phone: '+1-555-0106' },
    { name: 'David Kim', email: 'david.kim@example.com', phone: '+1-555-0107' },
    { name: 'Claire Dubois', email: 'claire.d@example.com', phone: '+1-555-0108' },
    { name: 'Omar Farooq', email: 'omar.f@example.com', phone: '+1-555-0109' },
    { name: 'Hannah Brooks', email: 'hannah.b@example.com', phone: '+1-555-0110' }
  ];

  // Pre-assigned initial statuses so the demo looks realistic on first load
  const INITIAL_OCCUPIED_IDS = [
    'A1', 'A2', 'A4', 'A5', 'B2', 'B3', 'B6',
    'C1', 'C2', 'C3', 'C5', 'C6', 'D1', 'D4', 'D5', 'D7', 'E2', 'E3',
    'F1', 'F2', 'F5', 'G3', 'H2', 'H4', 'I1'
  ];

  const INITIAL_RESERVED_IDS = [
    'A3', 'B1', 'B7', 'C4', 'D2', 'D8', 'E6', 'F4', 'G6', 'H5', 'I4'
  ];

  const INITIAL_PERIOD_MAP = {
    A1: 'Evening', A2: 'Evening', A3: 'Evening', A4: 'Afternoon', A5: 'Evening',
    B1: 'Night', B2: 'Evening', B3: 'Evening', B6: 'Afternoon', B7: 'Evening',
    C1: 'Evening', C2: 'Morning', C3: 'Evening', C4: 'Afternoon', C5: 'Evening', C6: 'Night',
    D1: 'Afternoon', D2: 'Evening', D4: 'Evening', D5: 'Morning', D7: 'Evening', D8: 'Night',
    E2: 'Evening', E3: 'Afternoon', E6: 'Evening',
    F1: 'Morning', F2: 'Evening', F4: 'Afternoon', F5: 'Evening', G3: 'Night', G6: 'Evening',
    H2: 'Afternoon', H4: 'Evening', H5: 'Morning', I1: 'Evening', I4: 'Night'
  };

  function buildDefaultState() {
    const seats = [];
    const bookings = [];
    let refCounter = 1001;
    let custIdx = 0;

    SECTION_CONFIG.forEach((sec) => {
      sec.rows.forEach((rowLetter, rowIdx) => {
        for (let num = 1; num <= sec.seatsPerRow; num++) {
          const id = `${rowLetter}${num}`;
          let status = 'available';
          if (INITIAL_OCCUPIED_IDS.includes(id)) status = 'occupied';
          else if (INITIAL_RESERVED_IDS.includes(id)) status = 'reserved';

          const confidence = Number((0.93 + ((num + rowIdx) % 7) * 0.009).toFixed(3));
          const seat = {
            id,
            section: sec.name,
            row: rowLetter,
            number: num,
            status,
            price: sec.price,
            coordinates: {
              x: num * 12,
              y: sec.yOffset + rowIdx * 10
            },
            confidence
          };
          seats.push(seat);

          if (status === 'occupied' || status === 'reserved') {
            const cust = SAMPLE_CUSTOMERS[custIdx % SAMPLE_CUSTOMERS.length];
            custIdx++;
            bookings.push({
              reference: `BK-2026-${refCounter++}`,
              seatId: id,
              section: sec.name,
              customerName: cust.name,
              customerEmail: cust.email,
              customerPhone: cust.phone,
              period: INITIAL_PERIOD_MAP[id] || 'Evening',
              price: sec.price,
              status: status === 'occupied' ? 'Confirmed' : 'Reserved',
              timestamp: new Date(Date.now() - (refCounter - 1000) * 1800000).toISOString()
            });
          }
        }
      });
    });

    // Add 3 sample historical cancelled bookings for analytics richness
    bookings.push(
      {
        reference: 'BK-2026-0991',
        seatId: 'F7',
        section: 'East Balcony',
        customerName: 'Jordan Vance',
        customerEmail: 'j.vance@example.com',
        customerPhone: '+1-555-0188',
        period: 'Morning',
        price: 55,
        status: 'Cancelled',
        timestamp: new Date(Date.now() - 86400000).toISOString()
      },
      {
        reference: 'BK-2026-0992',
        seatId: 'H8',
        section: 'West Balcony',
        customerName: 'Priya Nair',
        customerEmail: 'priya.n@example.com',
        customerPhone: '+1-555-0192',
        period: 'Afternoon',
        price: 55,
        status: 'Cancelled',
        timestamp: new Date(Date.now() - 72000000).toISOString()
      },
      {
        reference: 'BK-2026-0993',
        seatId: 'E8',
        section: 'Main Floor',
        customerName: 'Ethan Cole',
        customerEmail: 'ethan.c@example.com',
        customerPhone: '+1-555-0199',
        period: 'Evening',
        price: 80,
        status: 'Cancelled',
        timestamp: new Date(Date.now() - 54000000).toISOString()
      }
    );

    const avgConf = seats.reduce((sum, s) => sum + s.confidence, 0) / seats.length;

    return {
      seats,
      bookings,
      recognition: {
        lastRun: new Date().toISOString(),
        camera: 'CAM-01',
        avgConfidence: Number((avgConf * 100).toFixed(1)),
        scanned: true
      }
    };
  }

  // Application State
  let appState = loadState();
  let selectedSeatId = null;
  let activeSection = 'dashboard';
  const charts = {};

  function loadState() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed && Array.isArray(parsed.seats) && Array.isArray(parsed.bookings)) {
          return parsed;
        }
      }
    } catch (err) {
      console.warn('Failed to parse LocalStorage state, restoring defaults.', err);
    }
    const fresh = buildDefaultState();
    saveState(fresh);
    return fresh;
  }

  function saveState(stateToSave = appState) {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(stateToSave));
    } catch (err) {
      console.error('Failed to save to LocalStorage:', err);
    }
  }

  // Utility helpers
  function formatDateTime(iso) {
    if (!iso) return '--';
    const d = new Date(iso);
    return d.toLocaleString(undefined, {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function showToast(message, type = 'info') {
    const container = document.getElementById('toastContainer');
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.textContent = message;
    container.appendChild(toast);
    setTimeout(() => {
      toast.remove();
    }, 3600);
  }

  function getSeatStats() {
    const total = appState.seats.length;
    const available = appState.seats.filter((s) => s.status === 'available').length;
    const occupied = appState.seats.filter((s) => s.status === 'occupied').length;
    const reserved = appState.seats.filter((s) => s.status === 'reserved').length;
    const engaged = occupied + reserved;
    const occupancyPct = total > 0 ? Math.round((engaged / total) * 100) : 0;
    return { total, available, occupied, reserved, engaged, occupancyPct };
  }

  function getStatusBadge(status) {
    const s = String(status).toLowerCase();
    if (s === 'available') return '<span class="badge badge-available">Available</span>';
    if (s === 'occupied' || s === 'confirmed') return `<span class="badge badge-occupied">${escapeHtml(status)}</span>`;
    if (s === 'reserved') return '<span class="badge badge-reserved">Reserved</span>';
    return `<span class="badge badge-cancelled">${escapeHtml(status)}</span>`;
  }

  // Navigation
  const SECTION_META = {
    dashboard: {
      title: 'Dashboard',
      subtitle: 'Executive overview of venue capacity, recognition status, and booking activity'
    },
    recognition: {
      title: 'Seat Recognition',
      subtitle: 'Simulated AI seat detection console with confidence scoring and future CV integration'
    },
    booking: {
      title: 'Seat Booking',
      subtitle: 'Interactive seat selection, double-booking prevention, and LocalStorage persistence'
    },
    analytics: {
      title: 'Seat Intelligence',
      subtitle: 'Best Seat & Premium recommendations derived strictly from your recognized seating layout'
    },
    insights: {
      title: 'AI Insights',
      subtitle: 'Rule-based operational intelligence and future ML/Gemini integration roadmap'
    },
    architecture: {
      title: 'Proposed Architecture',
      subtitle: 'Target production stack: OpenCV, YOLO, PaddleOCR, PostgreSQL, and PostGIS'
    }
  };

  function navigateTo(sectionKey) {
    if (!SECTION_META[sectionKey]) return;
    activeSection = sectionKey;

    document.querySelectorAll('.nav-item').forEach((btn) => {
      btn.classList.toggle('active', btn.dataset.section === sectionKey);
    });

    document.querySelectorAll('.section-view').forEach((view) => {
      view.classList.toggle('active', view.id === `section-${sectionKey}`);
    });

    document.getElementById('pageTitle').textContent = SECTION_META[sectionKey].title;
    document.getElementById('pageSubtitle').textContent = SECTION_META[sectionKey].subtitle;

    // Close mobile sidebar if open
    document.getElementById('sidebar').classList.remove('open');

    renderAll();
  }

  // Render Functions
  function renderDashboard() {
    const stats = getSeatStats();
    document.getElementById('kpiTotalSeats').textContent = stats.total;
    document.getElementById('kpiAvailableSeats').textContent = stats.available;
    document.getElementById('kpiOccupiedSeats').textContent = stats.occupied;
    document.getElementById('kpiReservedSeats').textContent = stats.reserved;
    document.getElementById('kpiOccupancyPct').textContent = `${stats.occupancyPct}%`;
    document.getElementById('kpiOccupancyBreakdown').textContent = `${stats.engaged} of ${stats.total} seats engaged`;
    document.getElementById('sidebarSeatCount').textContent = `${stats.total} Seats Configured`;

    document.getElementById('dashRecConfidence').textContent = `${appState.recognition.avgConfidence}%`;
    document.getElementById('dashRecTimestamp').textContent = formatDateTime(appState.recognition.lastRun);
    document.getElementById('dashRecCount').textContent = `${stats.total} / ${stats.total}`;

    // Recent Booking Activity (top 6 sorted by timestamp desc)
    const recent = [...appState.bookings]
      .sort((a, b) => new Date(b.timestamp) - new Date(a.timestamp))
      .slice(0, 6);

    const tbody = document.getElementById('dashRecentBookingsBody');
    if (recent.length === 0) {
      tbody.innerHTML = '<tr><td colspan="7" class="empty-state">No booking activity recorded yet.</td></tr>';
    } else {
      tbody.innerHTML = recent
        .map(
          (b) => `
          <tr>
            <td><strong>${escapeHtml(b.reference)}</strong></td>
            <td>${escapeHtml(b.seatId)}</td>
            <td>${escapeHtml(b.section)}</td>
            <td>${escapeHtml(b.customerName)}</td>
            <td>${escapeHtml(b.period)}</td>
            <td>${getStatusBadge(b.status)}</td>
            <td>${formatDateTime(b.timestamp)}</td>
          </tr>
        `
        )
        .join('');
    }

    renderDashboardChart(stats);
  }

  function renderDashboardChart(stats) {
    const canvas = document.getElementById('dashboardOverviewChart');
    if (!canvas || typeof Chart === 'undefined') return;

    if (charts.dashboardOverview) {
      charts.dashboardOverview.data.datasets[0].data = [stats.available, stats.occupied, stats.reserved];
      charts.dashboardOverview.update();
      return;
    }

    charts.dashboardOverview = new Chart(canvas, {
      type: 'doughnut',
      data: {
        labels: ['Available', 'Occupied', 'Reserved'],
        datasets: [
          {
            data: [stats.available, stats.occupied, stats.reserved],
            backgroundColor: ['#10b981', '#ef4444', '#f59e0b'],
            borderWidth: 2,
            borderColor: '#ffffff'
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { position: 'right' }
        }
      }
    });
  }

  function renderSeatMap(containerId, options = {}) {
    const container = document.getElementById(containerId);
    const {
      interactive = false,
      showScannedOverlay = false,
      sectionFilter = 'ALL',
      statusFilter = 'ALL'
    } = options;

    const sectionsToRender = SECTION_CONFIG.filter(
      (sec) => sectionFilter === 'ALL' || sec.name === sectionFilter
    );

    if (sectionsToRender.length === 0) {
      container.innerHTML = '<div class="empty-state">No sections match the selected filter.</div>';
      return;
    }

    container.innerHTML = sectionsToRender
      .map((sec) => {
        const secSeats = appState.seats.filter((s) => s.section === sec.name);
        const filteredSeats = secSeats.filter(
          (s) => statusFilter === 'ALL' || s.status === statusFilter
        );

        const availCount = secSeats.filter((s) => s.status === 'available').length;

        const seatsHtml =
          filteredSeats.length > 0
            ? filteredSeats
                .map((seat) => {
                  const isSelected = interactive && selectedSeatId === seat.id;
                  const classes = [
                    'seat-btn',
                    seat.status,
                    isSelected ? 'selected' : '',
                    showScannedOverlay && appState.recognition.scanned ? 'ai-scanned' : ''
                  ]
                    .filter(Boolean)
                    .join(' ');

                  const title = `${seat.id} (${seat.section}) - ${seat.status.toUpperCase()} | $${seat.price} | Conf: ${(seat.confidence * 100).toFixed(1)}%`;

                  return `<button type="button" class="${classes}" data-seat-id="${seat.id}" title="${escapeHtml(title)}" ${
                    interactive ? '' : 'disabled'
                  }>${seat.id}</button>`;
                })
                .join('')
            : '<div style="grid-column: 1 / -1; font-size: 12px; color: var(--text-muted); padding: 8px 0;">No seats match this status filter in this section.</div>';

        return `
          <div class="seat-section-box">
            <div class="seat-section-header">
              <span>${escapeHtml(sec.name)}</span>
              <span class="seat-section-meta">$${sec.price} &bull; ${availCount}/${secSeats.length} Available</span>
            </div>
            <div class="seat-grid">${seatsHtml}</div>
          </div>
        `;
      })
      .join('');
  }

  function renderRecognition() {
    renderReconWorkspace();
  }

  function renderBookingSection() {
    const usePdfBooking =
      typeof reconLayout !== 'undefined' &&
      reconLayout &&
      reconLayout.confirmed &&
      bookingMode === 'pdf';

    const pdfView = document.getElementById('pdfBookingView');
    const legacyView = document.getElementById('legacyBookingView');
    const switchBanner = document.getElementById('switchToPdfBookingBanner');
    const activeSourceLabel = document.getElementById('bookingActiveSourceLabel');

    if (usePdfBooking) {
      pdfView.style.display = 'block';
      legacyView.style.display = 'none';
      if (activeSourceLabel) {
        activeSourceLabel.textContent = `Active Venue: Confirmed PDF Layout (${reconLayout.seats.length} seats)`;
      }
      renderPdfBookingView();
    } else {
      pdfView.style.display = 'none';
      legacyView.style.display = 'block';
      if (switchBanner) {
        switchBanner.style.display =
          typeof reconLayout !== 'undefined' && reconLayout && reconLayout.confirmed ? 'flex' : 'none';
      }
      if (activeSourceLabel) {
        activeSourceLabel.textContent = 'Active Venue: Default 72-Seat Demo Layout';
      }

      const secFilter = document.getElementById('bookingSectionFilter').value;
      const statusFilter = document.getElementById('bookingStatusFilter').value;

      renderSeatMap('bookingSeatMap', {
        interactive: true,
        sectionFilter: secFilter,
        statusFilter: statusFilter
      });

      renderBookingPanel();
    }

    renderBookingTable();
  }

  function getSeatPrice(seat) {
    if (seat && typeof seat.price === 'number' && seat.price > 0) return seat.price;
    if (reconLayout && Array.isArray(reconLayout.categories) && seat && seat.category) {
      const cat = reconLayout.categories.find((c) => c.name === seat.category);
      if (cat && typeof cat.price === 'number') return cat.price;
    }
    return 0;
  }

  function renderDynamicLegend(containerId, categories, includeUnassigned = false) {
    const el = document.getElementById(containerId);
    if (!el) return;
    const catItems = (categories || [])
      .map(
        (c) =>
          `<span><span class="cat-dot" style="background:${escapeHtml(c.color)};border-color:${escapeHtml(c.stroke)};"></span>${escapeHtml(c.name)}</span>`
      )
      .join('');
    el.innerHTML = `
      ${includeUnassigned ? '<span><span class="cat-dot cat-unassigned"></span>Unassigned</span>' : ''}
      ${catItems}
      <span><span class="cat-dot" style="background:#ffedd5;border-color:#ea580c;"></span>Held</span>
      <span><span class="cat-dot cat-booked"></span>Booked</span>
      <span><span class="cat-dot cat-blocked"></span>Blocked</span>
    `;
  }

  function renderPdfBookingView() {
    const svgEl = document.getElementById('pdfBookingSvg');
    if (!svgEl || !reconLayout || !window.PDFReconstructor) return;

    const availCount = reconLayout.seats.filter((s) => s.availability === 'Available').length;
    document.getElementById('pdfBookingCountsLabel').textContent =
      `${availCount} of ${reconLayout.seats.length} Available`;

    renderDynamicLegend('pdfBookingDynamicLegend', reconLayout.categories, false);

    const viewResult = window.PDFReconstructor.computeViewClassifications(
      reconLayout.seats,
      reconLayout.stage,
      reconLayout.obstructions || []
    );

    const highlightIds = new Set(pdfBookingSelectedIds);
    if (pdfBookingInspectId) highlightIds.add(pdfBookingInspectId);

    window.PDFReconstructor.renderReconstructedSvg(svgEl, reconLayout, {
      selectedIds: highlightIds,
      viewScores: viewResult.scores,
      showSeatNumbers: true,
      showCategories: true,
      showBestView: bookShowView,
      viewport: bookViewport
    });

    const viewBanner = document.getElementById('pdfBookingViewLegend');
    if (bookShowView) {
      viewBanner.innerHTML = `<div><strong>Estimated 2D Sightline Classification:</strong> ${escapeHtml(viewResult.summary)}</div>`;
      viewBanner.style.display = 'flex';
    } else {
      viewBanner.style.display = 'none';
    }

    const panel = document.getElementById('pdfBookingPanelBody');
    if (pdfBookingInspectId) {
      const seat = reconLayout.seats.find((s) => (s.uid || s.id) === pdfBookingInspectId || s.id === pdfBookingInspectId);
      const seatKey = seat ? seat.uid || seat.id : pdfBookingInspectId;
      const activeBooking = appState.bookings.find(
        (b) =>
          (b.seatUid === seatKey || b.seatId === (seat ? seat.id : '')) &&
          b.status !== 'Cancelled' &&
          b.source === 'PDF Layout'
      );
      if (!seat || seat.availability === 'Available') {
        pdfBookingInspectId = null;
      } else {
        const vInfo = viewResult.scores.get(seatKey);
        panel.innerHTML = `
          <div style="padding: 12px 14px; background: #f8fafc; border: 1px solid var(--border-color); border-radius: 8px; margin-bottom: 14px;">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px;">
              <strong style="font-size: 16px;">Seat ${escapeHtml(seat.id)}</strong>
              ${getStatusBadge(seat.availability)}
            </div>
            <div style="font-size: 12px; color: var(--text-secondary);">
              Section: <strong>${escapeHtml(seat.section || 'Unassigned')}</strong> &bull; Row <strong>${escapeHtml(seat.row || '--')}</strong> &bull; Category: <strong>${escapeHtml(seat.category || 'Unassigned')}</strong> &bull; Price: <strong>$${getSeatPrice(seat)}</strong>
            </div>
            ${vInfo ? `<div style="font-size: 11px; color: var(--text-muted); margin-top: 4px;">Est. View: <strong>${escapeHtml(vInfo.viewClass)}</strong> (${escapeHtml(vInfo.reason)})</div>` : ''}
          </div>
          <div class="notice-banner notice-warning" style="margin-bottom: 14px;">
            <div><strong>Double-Booking Prevented:</strong> This seat is <strong>${escapeHtml(seat.availability)}</strong> and cannot be selected for a new booking.</div>
          </div>
          ${
            activeBooking
              ? `<div style="font-size: 13px; display: flex; flex-direction: column; gap: 6px; margin-bottom: 14px;">
                   <div><strong>Reference:</strong> ${escapeHtml(activeBooking.reference)}</div>
                   <div><strong>Customer:</strong> ${escapeHtml(activeBooking.customerName)}</div>
                   <div><strong>Email:</strong> ${escapeHtml(activeBooking.customerEmail)}</div>
                   <div><strong>Period:</strong> ${escapeHtml(activeBooking.period)}</div>
                 </div>
                 <button type="button" class="btn btn-danger" id="cancelPdfBookingBtn" data-ref="${escapeHtml(activeBooking.reference)}" style="width: 100%;">Cancel Booking &amp; Release Seat</button>`
              : '<div style="font-size: 12px; color: var(--text-muted);">No local booking record attached (status set by organizer).</div>'
          }
        `;
        const cancelBtn = document.getElementById('cancelPdfBookingBtn');
        if (cancelBtn) {
          cancelBtn.addEventListener('click', () => {
            const ref = cancelBtn.dataset.ref;
            pdfBookingInspectId = null;
            cancelBookingByRef(ref);
          });
        }
        return;
      }
    }

    if (pdfBookingSelectedIds.size === 0) {
      panel.innerHTML = `
        <div class="empty-state">
          Select one or more <strong>Available</strong> seats on the theatre SVG map to book, or click a <strong>Booked / Held</strong> seat to inspect and release.
        </div>
      `;
      return;
    }

    const selectedSeats = reconLayout.seats.filter((s) => pdfBookingSelectedIds.has(s.uid || s.id));
    const totalPrice = selectedSeats.reduce((sum, s) => sum + getSeatPrice(s), 0);

    panel.innerHTML = `
      <div style="padding: 12px 14px; background: #f8fafc; border: 1px solid var(--border-color); border-radius: 8px; margin-bottom: 14px;">
        <div style="font-size: 13px; font-weight: 700; margin-bottom: 6px;">Selected Seats (${selectedSeats.length})</div>
        <div style="display: flex; flex-direction: column; gap: 4px; max-height: 120px; overflow-y: auto; font-size: 12px; color: var(--text-secondary);">
          ${selectedSeats
            .map((s) => {
              const vInfo = viewResult.scores.get(s.uid || s.id);
              return `<div><strong>${escapeHtml(s.id)}</strong> (${escapeHtml(s.section || '--')} / Row ${escapeHtml(s.row || '--')}) &bull; ${escapeHtml(s.category || 'Unassigned')} &bull; $${getSeatPrice(s)}${vInfo ? ` &bull; ${escapeHtml(vInfo.viewClass)}` : ''}</div>`;
            })
            .join('')}
        </div>
        <div style="font-size: 14px; font-weight: 700; margin-top: 8px; color: var(--primary);">
          Demo Total: $${totalPrice}
        </div>
      </div>
      <form id="pdfMultiBookingForm">
        <div class="form-group">
          <label for="pdfCustName">Customer Full Name *</label>
          <input type="text" id="pdfCustName" class="form-control" required placeholder="e.g. Jordan Taylor" />
        </div>
        <div class="form-group">
          <label for="pdfCustEmail">Customer Email *</label>
          <input type="email" id="pdfCustEmail" class="form-control" required placeholder="e.g. jordan@company.com" />
        </div>
        <div class="form-group">
          <label for="pdfBookingPeriod">Session Period</label>
          <select id="pdfBookingPeriod" class="form-control">
            ${BOOKING_PERIODS.map((p) => `<option value="${p}" ${p === 'Evening' ? 'selected' : ''}>${p}</option>`).join('')}
          </select>
        </div>
        <div class="form-group">
          <label for="pdfBookingActionType">Booking Type</label>
          <select id="pdfBookingActionType" class="form-control">
            <option value="Booked">Confirm Booking (Booked)</option>
            <option value="Held">Temporary Hold (Held)</option>
          </select>
        </div>
        <button type="submit" class="btn btn-primary" style="width: 100%;">Confirm Local Demo Booking (${selectedSeats.length} seat${selectedSeats.length > 1 ? 's' : ''})</button>
      </form>
    `;

    document.getElementById('pdfMultiBookingForm').addEventListener('submit', (e) => {
      e.preventDefault();
      const customerName = document.getElementById('pdfCustName').value.trim();
      const customerEmail = document.getElementById('pdfCustEmail').value.trim();
      const period = document.getElementById('pdfBookingPeriod').value;
      const targetState = document.getElementById('pdfBookingActionType').value === 'Held' ? 'Held' : 'Booked';
      if (!customerName || !customerEmail) {
        showToast('Please enter customer name and email.', 'error');
        return;
      }

      const unavailable = selectedSeats.filter((s) => s.availability !== 'Available');
      if (unavailable.length > 0) {
        showToast(`Double-booking prevented: ${unavailable.map((u) => u.id).join(', ')} no longer available.`, 'error');
        pdfBookingSelectedIds.clear();
        renderBookingSection();
        return;
      }

      const ref = `BK-PDF-${Math.floor(1000 + Math.random() * 9000)}`;
      selectedSeats.forEach((s) => {
        s.availability = targetState;
        appState.bookings.unshift({
          reference: selectedSeats.length > 1 ? `${ref}-${s.id}` : ref,
          seatUid: s.uid || s.id,
          seatId: s.id,
          section: s.section || 'PDF Venue',
          customerName,
          customerEmail,
          customerPhone: 'N/A',
          period,
          price: getSeatPrice(s),
          status: targetState === 'Held' ? 'Held' : 'Confirmed',
          source: 'PDF Layout',
          timestamp: new Date().toISOString()
        });
      });

      pdfBookingSelectedIds.clear();
      saveState();
      try {
        localStorage.setItem(RECON_STORAGE_KEY, JSON.stringify(reconLayout));
      } catch (err) {
        console.warn('Could not persist PDF booking to LocalStorage:', err);
      }
      renderAll();
      showToast(`Confirmed local demo ${targetState.toLowerCase()} ${ref} for ${selectedSeats.length} seat(s).`, 'success');
    });
  }

  function renderBookingPanel() {
    const panel = document.getElementById('bookingPanelBody');
    if (!selectedSeatId) {
      panel.innerHTML = `
        <div class="empty-state">
          Select a seat from the interactive map on the left to view seat details, create a booking, or cancel an existing reservation.
        </div>
      `;
      return;
    }

    const seat = appState.seats.find((s) => s.id === selectedSeatId);
    if (!seat) {
      selectedSeatId = null;
      return;
    }

    const activeBooking = appState.bookings.find(
      (b) => b.seatId === seat.id && b.status !== 'Cancelled'
    );

    const headerHtml = `
      <div style="padding: 12px 14px; background: #f8fafc; border: 1px solid var(--border-color); border-radius: 8px; margin-bottom: 16px;">
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px;">
          <strong style="font-size: 16px;">Seat ${escapeHtml(seat.id)}</strong>
          ${getStatusBadge(seat.status)}
        </div>
        <div style="font-size: 12px; color: var(--text-secondary);">
          Section: <strong>${escapeHtml(seat.section)}</strong> &bull; Row ${escapeHtml(seat.row)} &bull; Price: <strong>$${seat.price}</strong>
        </div>
        <div style="font-size: 11px; color: var(--text-muted); margin-top: 4px;">
          Spatial Coords (PostGIS Demo): (${seat.coordinates.x}, ${seat.coordinates.y})
        </div>
      </div>
    `;

    if (seat.status === 'available') {
      panel.innerHTML = `
        ${headerHtml}
        <form id="seatBookingForm">
          <div class="form-group">
            <label for="custName">Customer Full Name *</label>
            <input type="text" id="custName" class="form-control" required placeholder="e.g. Jordan Taylor" />
          </div>
          <div class="form-group">
            <label for="custEmail">Customer Email *</label>
            <input type="email" id="custEmail" class="form-control" required placeholder="e.g. jordan@company.com" />
          </div>
          <div class="form-group">
            <label for="custPhone">Phone Number</label>
            <input type="tel" id="custPhone" class="form-control" placeholder="e.g. +1-555-0140" />
          </div>
          <div class="form-group">
            <label for="bookingPeriod">Session Period</label>
            <select id="bookingPeriod" class="form-control">
              ${BOOKING_PERIODS.map((p) => `<option value="${p}" ${p === 'Evening' ? 'selected' : ''}>${p}</option>`).join('')}
            </select>
          </div>
          <div class="form-group">
            <label for="bookingType">Booking Status</label>
            <select id="bookingType" class="form-control">
              <option value="occupied">Confirmed (Occupied)</option>
              <option value="reserved">Hold (Reserved)</option>
            </select>
          </div>
          <button type="submit" class="btn btn-primary" style="width: 100%;">Confirm Booking ($${seat.price})</button>
        </form>
      `;

      document.getElementById('seatBookingForm').addEventListener('submit', handleBookingSubmit);
    } else {
      panel.innerHTML = `
        ${headerHtml}
        <div class="notice-banner notice-warning" style="margin-bottom: 14px;">
          <div>
            <strong>Double-Booking Prevented:</strong> This seat is currently <strong>${escapeHtml(seat.status)}</strong> and cannot be booked until released.
          </div>
        </div>
        ${
          activeBooking
            ? `
          <div style="font-size: 13px; display: flex; flex-direction: column; gap: 6px; margin-bottom: 16px;">
            <div><strong>Reference:</strong> ${escapeHtml(activeBooking.reference)}</div>
            <div><strong>Customer:</strong> ${escapeHtml(activeBooking.customerName)}</div>
            <div><strong>Email:</strong> ${escapeHtml(activeBooking.customerEmail)}</div>
            <div><strong>Period:</strong> ${escapeHtml(activeBooking.period)}</div>
            <div><strong>Booked At:</strong> ${formatDateTime(activeBooking.timestamp)}</div>
          </div>
          <button type="button" class="btn btn-danger" id="cancelSelectedBookingBtn" data-ref="${escapeHtml(activeBooking.reference)}" style="width: 100%;">
            Cancel Booking &amp; Release Seat
          </button>
        `
            : '<div class="empty-state">No active booking record linked.</div>'
        }
      `;

      const cancelBtn = document.getElementById('cancelSelectedBookingBtn');
      if (cancelBtn) {
        cancelBtn.addEventListener('click', () => cancelBookingByRef(cancelBtn.dataset.ref));
      }
    }
  }

  function handleBookingSubmit(e) {
    e.preventDefault();
    const seat = appState.seats.find((s) => s.id === selectedSeatId);
    if (!seat) return;

    // Double-booking guard
    if (seat.status !== 'available') {
      showToast(`Double-booking prevented: Seat ${seat.id} is already ${seat.status}.`, 'error');
      renderBookingPanel();
      return;
    }

    const customerName = document.getElementById('custName').value.trim();
    const customerEmail = document.getElementById('custEmail').value.trim();
    const customerPhone = document.getElementById('custPhone').value.trim() || 'N/A';
    const period = document.getElementById('bookingPeriod').value;
    const bookingType = document.getElementById('bookingType').value;

    if (!customerName || !customerEmail) {
      showToast('Please enter customer name and email.', 'error');
      return;
    }

    const refNum = Math.floor(1000 + Math.random() * 9000);
    const reference = `BK-2026-${refNum}`;

    seat.status = bookingType === 'reserved' ? 'reserved' : 'occupied';

    appState.bookings.unshift({
      reference,
      seatId: seat.id,
      section: seat.section,
      customerName,
      customerEmail,
      customerPhone,
      period,
      price: seat.price,
      status: bookingType === 'reserved' ? 'Reserved' : 'Confirmed',
      timestamp: new Date().toISOString()
    });

    saveState();
    renderAll();
    showToast(`Booking ${reference} confirmed for Seat ${seat.id}.`, 'success');
  }

  function cancelBookingByRef(reference) {
    const booking = appState.bookings.find((b) => b.reference === reference && b.status !== 'Cancelled');
    if (!booking) {
      showToast('Booking record not found or already cancelled.', 'error');
      return;
    }

    booking.status = 'Cancelled';
    if (booking.source === 'PDF Layout' && reconLayout) {
      const pdfSeat = reconLayout.seats.find(
        (s) => (booking.seatUid && (s.uid || s.id) === booking.seatUid) || s.id === booking.seatId
      );
      if (pdfSeat) {
        pdfSeat.availability = 'Available';
        try {
          localStorage.setItem(RECON_STORAGE_KEY, JSON.stringify(reconLayout));
        } catch (err) {
          console.warn('Could not update PDF layout storage on cancel:', err);
        }
      }
    } else {
      const seat = appState.seats.find((s) => s.id === booking.seatId);
      if (seat) {
        seat.status = 'available';
      }
    }

    saveState();
    renderAll();
    showToast(`Booking ${reference} cancelled. Seat ${booking.seatId} is now available.`, 'info');
  }

  function renderBookingTable() {
    const query = document.getElementById('bookingSearchInput').value.trim().toLowerCase();
    const tbody = document.getElementById('bookingRecordsBody');

    const filtered = [...appState.bookings]
      .sort((a, b) => new Date(b.timestamp) - new Date(a.timestamp))
      .filter((b) => {
        if (!query) return true;
        return (
          b.reference.toLowerCase().includes(query) ||
          b.seatId.toLowerCase().includes(query) ||
          b.customerName.toLowerCase().includes(query) ||
          b.section.toLowerCase().includes(query)
        );
      });

    if (filtered.length === 0) {
      tbody.innerHTML = '<tr><td colspan="9" class="empty-state">No booking records match your search.</td></tr>';
      return;
    }

    tbody.innerHTML = filtered
      .map(
        (b) => `
        <tr>
          <td><strong>${escapeHtml(b.reference)}</strong></td>
          <td>${escapeHtml(b.seatId)}</td>
          <td>${escapeHtml(b.section)}</td>
          <td>${escapeHtml(b.customerName)}</td>
          <td>${escapeHtml(b.customerEmail)}</td>
          <td>${escapeHtml(b.period)}</td>
          <td>$${b.price}</td>
          <td>${getStatusBadge(b.status)}</td>
          <td>
            ${
              b.status !== 'Cancelled'
                ? `<button type="button" class="btn btn-danger btn-sm cancel-row-btn" data-ref="${escapeHtml(b.reference)}">Cancel</button>`
                : '<span style="color: var(--text-muted); font-size: 12px;">Released</span>'
            }
          </td>
        </tr>
      `
      )
      .join('');
  }

  // Seat Intelligence (driven strictly by actual recognized layout — no dummy data)
  let rejectedPremiumUids = new Set();

  function renderAnalytics() {
    renderSeatIntelligence();
  }

  function renderSeatIntelligence() {
    const container = document.getElementById('seatIntelligenceContent');
    if (!container || !window.PDFReconstructor) return;

    if (!reconLayout || !Array.isArray(reconLayout.seats) || reconLayout.seats.length === 0) {
      container.innerHTML = `
        <div class="empty-state">
          Upload, drop, or paste a seating layout in <strong>Seat Recognition</strong> to generate Best Seat and Premium recommendations.
        </div>
      `;
      return;
    }

    const intel = window.PDFReconstructor.computeSeatIntelligence(reconLayout);
    const cats = reconLayout.categories || window.PDFReconstructor.DEFAULT_CATEGORIES;
    const premCat = cats.find((c) => /premium/i.test(c.name)) || cats[0];

    const bestCardsHtml = intel.sections
      .map((sec) => {
        const idsText = sec.bestSeats.length
          ? sec.bestSeats.map((b) => `${escapeHtml(b.id)} (Row ${escapeHtml(b.row || '--')})`).join(', ')
          : 'None within forward <=48° cone';
        const sampleReason = sec.bestSeats[0] ? sec.bestSeats[0].reason : 'Adjust stage orientation or obstructions to evaluate.';
        return `
          <div style="padding: 12px; border: 1px solid var(--border-color); border-radius: 8px; background: #f8fafc;">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;">
              <strong>${escapeHtml(sec.sectionName)}</strong>
              <span class="badge badge-available">${sec.bestSeats.length} Best Seat(s)</span>
            </div>
            <div style="font-size: 12px; color: var(--text-primary); margin-bottom: 4px;">${idsText}</div>
            <div style="font-size: 11px; color: var(--text-muted);">${escapeHtml(sampleReason)}</div>
          </div>
        `;
      })
      .join('');

    const premCardsHtml = intel.sections
      .map((sec) => {
        const activeSuggestions = sec.premiumSuggested.filter((p) => !rejectedPremiumUids.has(p.uid));
        const idsText = activeSuggestions.length
          ? activeSuggestions.map((p) => escapeHtml(p.id)).join(', ')
          : 'No unrejected suggestions in this section';
        return `
          <div style="padding: 12px; border: 1px solid var(--border-color); border-radius: 8px; background: #f8fafc;">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;">
              <strong>${escapeHtml(sec.sectionName)}</strong>
              <span class="badge badge-reserved">${activeSuggestions.length} Suggested</span>
            </div>
            <div style="font-size: 12px; color: var(--text-primary); margin-bottom: 8px;">Seat IDs: ${idsText}</div>
            <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;">
              <button type="button" class="btn btn-primary btn-sm accept-prem-btn" data-section="${escapeHtml(sec.sectionName)}" ${activeSuggestions.length === 0 ? 'disabled' : ''}>
                Accept as ${escapeHtml(premCat ? premCat.name : 'Premium')} ($${premCat ? Number(premCat.price) || 0 : 150})
              </button>
              <button type="button" class="btn btn-secondary btn-sm reject-prem-btn" data-section="${escapeHtml(sec.sectionName)}" ${activeSuggestions.length === 0 ? 'disabled' : ''}>
                Reject Suggestions
              </button>
            </div>
          </div>
        `;
      })
      .join('');

    const tableRowsHtml = intel.sections
      .map((sec) => {
        const assignedStr = Object.entries(sec.catCounts)
          .map(([k, v]) => `${escapeHtml(k)}: ${v.count}${k !== 'Unassigned' ? ` ($${v.price})` : ''}`)
          .join(' • ');
        const bestIds = sec.bestSeats.map((b) => b.id).slice(0, 8).join(', ') + (sec.bestSeats.length > 8 ? '...' : '');
        const premIds = sec.premiumSuggested
          .filter((p) => !rejectedPremiumUids.has(p.uid))
          .map((p) => p.id)
          .slice(0, 8)
          .join(', ');

        return `
          <tr>
            <td><strong>${escapeHtml(sec.sectionName)}</strong></td>
            <td>${sec.totalSeats}</td>
            <td>${sec.availableSeats}</td>
            <td>${sec.bestSeats.length} ${bestIds ? `<div style="font-size:11px;color:var(--text-muted);">${escapeHtml(bestIds)}</div>` : ''}</td>
            <td>${sec.premiumSuggested.filter((p) => !rejectedPremiumUids.has(p.uid)).length} ${premIds ? `<div style="font-size:11px;color:var(--text-muted);">${escapeHtml(premIds)}</div>` : ''}</td>
            <td>${sec.uncertainCount} / ${sec.unassignedCount}</td>
            <td style="font-size:12px;">${assignedStr}</td>
          </tr>
        `;
      })
      .join('');

    container.innerHTML = `
      <div class="notice-banner notice-info" style="margin-bottom: 16px;">
        <div>
          <strong>2D Sightline Estimate:</strong> ${escapeHtml(intel.summary)} Recommendations are advisory; organizer-confirmed categories and prices remain separate.
        </div>
      </div>

      <div class="grid-2" style="margin-bottom: 18px;">
        <div>
          <h3 style="font-size: 14px; margin-bottom: 10px;">A. Best Seat Recommendations (${intel.bestTotal} Available)</h3>
          <div style="display:flex;flex-direction:column;gap:10px;">${bestCardsHtml}</div>
        </div>
        <div>
          <h3 style="font-size: 14px; margin-bottom: 10px;">B. Premium Seat Recommendations (${intel.premiumSuggestedTotal} Suggested)</h3>
          <div style="display:flex;flex-direction:column;gap:10px;">${premCardsHtml}</div>
        </div>
      </div>

      <h3 style="font-size: 14px; margin-bottom: 10px;">C. Section-Level Analysis (Recognized Layout &amp; Connected Bookings)</h3>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Section</th>
              <th>Total Seats</th>
              <th>Available</th>
              <th>Best Seats</th>
              <th>Suggested Premium</th>
              <th>Uncertain / Unassigned</th>
              <th>Organizer-Assigned Categories &amp; Pricing</th>
            </tr>
          </thead>
          <tbody>${tableRowsHtml}</tbody>
        </table>
      </div>
    `;

    container.querySelectorAll('.accept-prem-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const secName = btn.dataset.section;
        const sec = intel.sections.find((s) => s.sectionName === secName);
        if (!sec || !premCat) return;
        const targetUids = new Set(sec.premiumSuggested.filter((p) => !rejectedPremiumUids.has(p.uid)).map((p) => p.uid));
        let count = 0;
        reconLayout.seats.forEach((s) => {
          if (targetUids.has(s.uid || s.id)) {
            s.category = premCat.name;
            s.price = Number(premCat.price) || 0;
            count++;
          }
        });
        renderAll();
        showToast(`Assigned ${count} seat(s) in ${secName} to ${premCat.name} ($${premCat.price}).`, 'success');
      });
    });

    container.querySelectorAll('.reject-prem-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const secName = btn.dataset.section;
        const sec = intel.sections.find((s) => s.sectionName === secName);
        if (!sec) return;
        sec.premiumSuggested.forEach((p) => rejectedPremiumUids.add(p.uid));
        renderSeatIntelligence();
        showToast(`Rejected Premium suggestions for ${secName}.`, 'info');
      });
    });
  }

  function updateOrCreateChart(canvasId, config) {
    const canvas = document.getElementById(canvasId);
    if (!canvas) return;
    if (charts[canvasId]) {
      charts[canvasId].data = config.data;
      charts[canvasId].update();
    } else {
      charts[canvasId] = new Chart(canvas, config);
    }
  }

  // Simulated AI Insights (Deterministic Rule Engine)
  function renderAIInsights() {
    const container = document.getElementById('aiInsightsContainer');
    const stats = getSeatStats();
    const activeBookings = appState.bookings.filter((b) => b.status !== 'Cancelled');
    const cancelledBookings = appState.bookings.filter((b) => b.status === 'Cancelled');

    // Peak Period Rule
    const periodCounts = {};
    BOOKING_PERIODS.forEach((p) => (periodCounts[p] = 0));
    activeBookings.forEach((b) => {
      periodCounts[b.period] = (periodCounts[b.period] || 0) + 1;
    });
    const sortedPeriods = Object.entries(periodCounts).sort((a, b) => b[1] - a[1]);
    const topPeriod = sortedPeriods[0];
    const topPeriodShare =
      activeBookings.length > 0 ? Math.round((topPeriod[1] / activeBookings.length) * 100) : 0;

    // Underutilized Section Rule
    const sectionUtilization = SECTION_CONFIG.map((sec) => {
      const secSeats = appState.seats.filter((s) => s.section === sec.name);
      const engaged = secSeats.filter((s) => s.status !== 'available').length;
      const pct = Math.round((engaged / secSeats.length) * 100);
      return { name: sec.name, pct, available: secSeats.length - engaged };
    }).sort((a, b) => a.pct - b.pct);

    const lowestSec = sectionUtilization[0];
    const highestSec = sectionUtilization[sectionUtilization.length - 1];

    // Cancellation Rule
    const cancelRate =
      appState.bookings.length > 0
        ? Math.round((cancelledBookings.length / appState.bookings.length) * 100)
        : 0;

    const insights = [
      {
        title: 'Peak-Hour Identification',
        tag: `${topPeriod[0]} (${topPeriodShare}%)`,
        severity: 'warn',
        body: `${topPeriod[0]} sessions show the highest booking demand (${topPeriod[1]} active bookings, ${topPeriodShare}% of total). Consider prioritizing availability and dynamic pricing during peak hours.`
      },
      {
        title: 'Occupancy Trend Assessment',
        tag: `${stats.occupancyPct}% Engaged`,
        severity: stats.occupancyPct >= 70 ? 'good' : 'info',
        body:
          stats.occupancyPct >= 70
            ? `Overall venue occupancy is strong at ${stats.occupancyPct}% (${stats.occupied} occupied, ${stats.reserved} reserved). Prepare overflow seating or waitlist workflows.`
            : `Overall venue occupancy is currently ${stats.occupancyPct}% with ${stats.available} seats still available for immediate booking.`
      },
      {
        title: 'Underutilized Section Detected',
        tag: `${lowestSec.name} (${lowestSec.pct}%)`,
        severity: 'warn',
        body: `${lowestSec.name} has the lowest utilization at ${lowestSec.pct}% (${lowestSec.available} seats open), compared to ${highestSec.name} at ${highestSec.pct}%. Recommend targeted promotional bundles for ${lowestSec.name}.`
      },
      {
        title: 'Cancellation & No-Show Pattern',
        tag: `${cancelRate}% Rate`,
        severity: cancelRate > 15 ? 'warn' : 'good',
        body:
          cancelRate > 15
            ? `Cancellation rate is elevated at ${cancelRate}% (${cancelledBookings.length} cancelled). Consider automated SMS/email check-in reminders.`
            : `Cancellation rate is healthy at ${cancelRate}% (${cancelledBookings.length} cancelled records). Current reservation hold policies are performing well.`
      },
      {
        title: 'Booking Recommendation',
        tag: 'Actionable',
        severity: 'info',
        body: `For group bookings seeking immediate confirmation, route customers to ${lowestSec.name} where ${lowestSec.available} seats remain open.`
      }
    ];

    container.innerHTML = insights
      .map(
        (item) => `
        <div class="insight-card ${item.severity}">
          <div class="insight-header">
            <span class="insight-title">${escapeHtml(item.title)}</span>
            <span class="badge badge-info">${escapeHtml(item.tag)}</span>
          </div>
          <p class="insight-body">${escapeHtml(item.body)}</p>
        </div>
      `
      )
      .join('');
  }

  // =========================================================================
  // PDF RECOGNITION & INTERACTIVE SVG RECONSTRUCTION WORKSPACE
  // =========================================================================
  const RECON_STORAGE_KEY = 'seatai_reconstructed_layout_v1';

  let currentPdfDoc = null;
  let currentPdfFileMeta = null;
  let reconLayout = loadSavedReconLayout();
  let bookingMode = reconLayout && reconLayout.confirmed ? 'pdf' : 'legacy';
  let pdfBookingSelectedIds = new Set();
  let pdfBookingInspectId = null;
  let reconSelectedIds = new Set();
  let setupPage = 1;
  let p1AddSeatMode = false;
  let showBestView = false;
  let showSeatNumbers = true;
  let showCategories = true;
  let bookShowView = false;
  let reconViewport = { x: 0, y: 0, w: 1000, h: 660 };
  let bookViewport = { x: 0, y: 0, w: 1000, h: 660 };
  let dragState = null;

  function loadSavedReconLayout() {
    try {
      const raw = localStorage.getItem(RECON_STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed && Array.isArray(parsed.seats) && parsed.stage) {
          return parsed;
        }
      }
    } catch (err) {
      console.warn('Could not load saved reconstructed layout:', err);
    }
    return null;
  }

  function setPdfStatus(msg) {
    const el = document.getElementById('pdfStatusText');
    const errEl = document.getElementById('pdfErrorText');
    errEl.style.display = 'none';
    if (msg) {
      el.textContent = msg;
      el.style.display = 'block';
    } else {
      el.style.display = 'none';
    }
  }

  function setPdfError(msg) {
    const el = document.getElementById('pdfErrorText');
    const stEl = document.getElementById('pdfStatusText');
    stEl.style.display = 'none';
    if (msg) {
      el.textContent = msg;
      el.style.display = 'block';
    } else {
      el.style.display = 'none';
    }
  }

  let currentSourceKind = null; // 'pdf' | 'image'
  let currentImageFile = null;
  let currentLayoutFile = null;
  let backendPhase1JobId = null;


  function backendApiBase() {
    if (window.SEATAI_API_BASE) return String(window.SEATAI_API_BASE).replace(/\/$/, '');
    if (window.location.protocol === 'http:' || window.location.protocol === 'https:') return window.location.origin;
    return 'http://127.0.0.1:8000';
  }

  function setBackendPhase1Panel(html) {
    const panel = document.getElementById('backendPhase1Panel');
    if (!panel) return;
    panel.innerHTML = html;
    panel.style.display = html ? 'block' : 'none';
  }

  async function checkBackendPhase1() {
    try {
      const response = await fetch(`${backendApiBase()}/api/v1/health`);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const health = await response.json();
      setBackendPhase1Panel(
        `<strong>Phase 1 backend connected</strong> (${escapeHtml(health.pipeline_version)}). ` +
        'Upload a layout, then click Analyse Layout to run secure backend classification and preprocessing.'
      );
      return true;
    } catch (err) {
      setBackendPhase1Panel(
        '<strong>Phase 1 backend not reachable.</strong> Start the backend and open this page from it; ' +
        'the existing local preview remains available, but backend diagnostics will not run.'
      );
      return false;
    }
  }

  async function startBackendPhase1Job(file, pageNumber) {
    if (!file) return null;
    const form = new FormData();
    form.append('file', file, file.name || 'layout-upload');
    form.append('page_number', String(pageNumber || 1));
    form.append('dpi', '200');
    setBackendPhase1Panel('<strong>Phase 1 backend:</strong> uploading and queueing analysis…');
    const createResponse = await fetch(`${backendApiBase()}/api/v1/layout-jobs`, {
      method: 'POST',
      body: form
    });
    const created = await createResponse.json().catch(() => ({}));
    if (!createResponse.ok) {
      throw new Error(created.detail || `Backend upload failed (HTTP ${createResponse.status}).`);
    }
    backendPhase1JobId = created.job_id;
    for (let attempt = 0; attempt < 180; attempt++) {
      const statusResponse = await fetch(`${backendApiBase()}/api/v1/layout-jobs/${created.job_id}`);
      const job = await statusResponse.json().catch(() => ({}));
      if (!statusResponse.ok) throw new Error(job.detail || `Backend status failed (HTTP ${statusResponse.status}).`);
      setBackendPhase1Panel(
        `<strong>Phase 1 backend:</strong> ${escapeHtml(job.status)} — ${escapeHtml(job.stage)} (${Number(job.progress) || 0}%). ` +
        `Job <code>${escapeHtml(created.job_id)}</code>`
      );
      if (job.status === 'succeeded') {
        const resultResponse = await fetch(`${backendApiBase()}/api/v1/layout-jobs/${created.job_id}/result`);
        const result = await resultResponse.json();
        if (!resultResponse.ok) throw new Error(result.detail || 'Could not load Phase 1 result.');
        window.lastPhase1Result = result;
        const counts = result.extraction && result.extraction.counts ? result.extraction.counts : {};
        const warnings = Array.isArray(result.warnings) && result.warnings.length
          ? `<div style="margin-top:6px;color:#92400e;"><strong>Warnings:</strong> ${result.warnings.map(escapeHtml).join(' ')}</div>`
          : '';
        const artifactLinks = Array.isArray(result.artifacts)
          ? result.artifacts.map((a) => `<a href="${backendApiBase()}${escapeHtml(a.url)}" target="_blank" rel="noopener">${escapeHtml(a.name)}</a>`).join(' &bull; ')
          : '';
        setBackendPhase1Panel(
          `<strong>Phase 1 backend complete.</strong> Classification: <strong>${escapeHtml(result.classification.kind)}</strong>; ` +
          `representation: <strong>${escapeHtml(result.classification.representation_level)}</strong>; ` +
          `classical candidates: <strong>${result.classical_candidates.length}</strong>; ` +
          `embedded text characters: <strong>${counts.characters || 0}</strong>; ` +
          `vector rectangles: <strong>${counts.rectangles || 0}</strong>.` +
          '<div style="margin-top:6px;">Candidates are unknown symbols for Phase 2 verification, not confirmed seats.</div>' +
          warnings +
          (artifactLinks ? `<div style="margin-top:6px;"><strong>Artifacts:</strong> ${artifactLinks}</div>` : '')
        );
        try {
          localStorage.setItem('seatai_phase1_last_job', JSON.stringify({
            jobId: created.job_id,
            classification: result.classification,
            candidateCount: result.classical_candidates.length,
            completedAt: result.completed_at
          }));
        } catch (err) { /* Local summary is optional. */ }
        return result;
      }
      if (job.status === 'failed') {
        throw new Error((job.error && job.error.message) || 'Phase 1 backend analysis failed.');
      }
      await new Promise((resolve) => setTimeout(resolve, 700));
    }
    throw new Error('Phase 1 backend analysis timed out while polling.');
  }

  async function handlePdfFileSelected(file) {
    setPdfError('');
    setPdfStatus('');
    if (!window.PDFReconstructor) {
      setPdfError('PDFReconstructor module is not loaded.');
      return;
    }

    const validation = window.PDFReconstructor.validateLayoutFile(file);
    if (!validation.valid) {
      setPdfError(validation.error);
      showToast(validation.error, 'error');
      return;
    }

    try {
      if (currentPdfDoc && typeof currentPdfDoc.destroy === 'function') {
        await currentPdfDoc.destroy().catch(() => {});
      }
      currentPdfDoc = null;
      currentImageFile = null;
      currentLayoutFile = file;
      currentSourceKind = validation.kind;

      const previewCanvas = document.getElementById('sourcePreviewCanvas');
      const previewWrap = document.getElementById('sourcePreviewWrap');
      const pageSelect = document.getElementById('pdfPageSelect');
      const pageWrap = document.getElementById('pdfPageSelectWrap');

      if (validation.kind === 'pdf') {
        setPdfStatus('Loading PDF document...');
        const buffer = await file.arrayBuffer();
        const pdfDoc = await window.PDFReconstructor.loadPdfDocument(buffer);
        currentPdfDoc = pdfDoc;
        currentPdfFileMeta = {
          name: file.name || 'uploaded-layout.pdf',
          sizeKb: Math.max(1, Math.round(file.size / 1024)),
          numPages: pdfDoc.numPages
        };

        document.getElementById('pdfFileName').textContent = currentPdfFileMeta.name;
        document.getElementById('pdfDocMeta').textContent = `PDF • ${currentPdfFileMeta.sizeKb} KB • ${currentPdfFileMeta.numPages} page(s)`;

        pageSelect.innerHTML = '';
        for (let p = 1; p <= pdfDoc.numPages; p++) {
          const opt = document.createElement('option');
          opt.value = String(p);
          opt.textContent = `Page ${p} of ${pdfDoc.numPages}`;
          pageSelect.appendChild(opt);
        }
        pageWrap.style.display = pdfDoc.numPages > 1 ? 'block' : 'none';

        if (previewCanvas && previewWrap) {
          await window.PDFReconstructor.renderPdfPageToCanvas(pdfDoc, 1, previewCanvas, 1.0);
          previewWrap.style.display = 'block';
        }
        setPdfStatus('PDF ready. Click "Analyse Layout" to extract seating geometry.');
      } else {
        setPdfStatus('Loading image layout...');
        currentImageFile = file;
        currentPdfFileMeta = {
          name: file.name || 'pasted-layout.png',
          sizeKb: Math.max(1, Math.round(file.size / 1024)),
          numPages: 1
        };
        document.getElementById('pdfFileName').textContent = currentPdfFileMeta.name;
        document.getElementById('pdfDocMeta').textContent = `Image • ${currentPdfFileMeta.sizeKb} KB`;
        pageWrap.style.display = 'none';

        if (previewCanvas && previewWrap) {
          const url = URL.createObjectURL(file);
          await new Promise((resolve, reject) => {
            const img = new Image();
            img.onload = () => {
              const maxDim = Math.max(img.width, img.height, 1);
              const scale = Math.min(1, 1600 / maxDim);
              previewCanvas.width = Math.max(1, Math.round(img.width * scale));
              previewCanvas.height = Math.max(1, Math.round(img.height * scale));
              const ctx = previewCanvas.getContext('2d', { willReadFrequently: true });
              ctx.drawImage(img, 0, 0, previewCanvas.width, previewCanvas.height);
              URL.revokeObjectURL(url);
              resolve();
            };
            img.onerror = () => {
              URL.revokeObjectURL(url);
              reject(new Error('Could not decode the supplied image.'));
            };
            img.src = url;
          });
          previewWrap.style.display = 'block';
        }
        setPdfStatus('Image ready. Click "Analyse Layout" to detect seats and stage.');
      }

      document.getElementById('pdfDropzone').style.display = 'none';
      document.getElementById('pdfFileInfo').style.display = 'flex';
    } catch (err) {
      currentPdfDoc = null;
      currentImageFile = null;
      currentSourceKind = null;
      setPdfError(err.message || 'Failed to read layout file.');
      showToast(err.message || 'Failed to read layout file.', 'error');
    }
  }

  async function runPdfAnalysis() {
    if (!currentPdfDoc && !currentImageFile) {
      showToast('Please upload, drop, or paste a PDF or image layout first.', 'error');
      return;
    }

    const analyzeBtn = document.getElementById('analyzePdfBtn');
    const previewCanvas = document.getElementById('sourcePreviewCanvas');

    try {
      analyzeBtn.disabled = true;
      const backendPageNum = currentSourceKind === 'pdf'
        ? parseInt(document.getElementById('pdfPageSelect').value || '1', 10)
        : 1;
      startBackendPhase1Job(currentLayoutFile, backendPageNum).catch((err) => {
        setBackendPhase1Panel(`<strong>Phase 1 backend unavailable or failed:</strong> ${escapeHtml(err.message || String(err))}`);
      });
      let result;
      if (currentSourceKind === 'image' && previewCanvas) {
        result = await window.PDFReconstructor.analyzeAndReconstructImage(
          previewCanvas,
          currentPdfFileMeta ? currentPdfFileMeta.name : 'Image Layout',
          (stageMsg) => setPdfStatus(stageMsg)
        );
      } else {
        const pageNum = parseInt(document.getElementById('pdfPageSelect').value || '1', 10);
        const offscreenCanvas = document.createElement('canvas');
        result = await window.PDFReconstructor.analyzeAndReconstructPdf(
          currentPdfDoc,
          pageNum,
          offscreenCanvas,
          (stageMsg) => setPdfStatus(stageMsg)
        );
      }

      reconLayout = result;
      rejectedPremiumUids.clear();
      reconSelectedIds.clear();
      fitViewportToLayout(reconViewport, reconLayout);
      showBestView = false;
      p1AddSeatMode = false;
      const addBtn = document.getElementById('p1AddSeatBtn');
      if (addBtn) {
        addBtn.classList.remove('btn-primary');
        addBtn.classList.add('btn-secondary');
      }

      if (result.seats.length === 0) {
        setPdfStatus('No seating geometry detected. Use "+ Add Seat" or try another page/image.');
        renderAll();
        showToast('No seats detected. You can add seats manually or try another layout.', 'info');
      } else {
        setPdfStatus(
          `Analysed (${result.metadata.extractionMethod}): ${result.seats.length} seats reconstructed. Review and click Continue.`
        );
        renderAll();
        showToast(`Reconstructed ${result.seats.length} seats (${result.metadata.layoutType}).`, 'success');
      }
    } catch (err) {
      setPdfError(err.message || 'Layout analysis failed.');
      showToast(err.message || 'Layout analysis failed.', 'error');
    } finally {
      analyzeBtn.disabled = false;
    }
  }

  function removeUploadedPdf() {
    if (currentPdfDoc && typeof currentPdfDoc.destroy === 'function') {
      currentPdfDoc.destroy().catch(() => {});
    }
    currentPdfDoc = null;
    currentImageFile = null;
    currentLayoutFile = null;
    currentSourceKind = null;
    currentPdfFileMeta = null;
    setBackendPhase1Panel('');
    document.getElementById('pdfFileInput').value = '';
    document.getElementById('pdfFileInfo').style.display = 'none';
    document.getElementById('pdfDropzone').style.display = 'block';
    const previewWrap = document.getElementById('sourcePreviewWrap');
    if (previewWrap) previewWrap.style.display = 'none';
    setPdfStatus('');
    setPdfError('');
  }

  function goToSetupPage(pageNum) {
    if (pageNum > 1 && (!reconLayout || reconLayout.seats.length === 0)) {
      showToast('Please upload and recognize a PDF (or reopen a saved layout) first.', 'info');
      return;
    }
    setupPage = pageNum;
    [1, 2, 3].forEach((n) => {
      const panel = document.getElementById(`setup-page-${n}`);
      if (panel) panel.classList.toggle('active', n === pageNum);
    });
    renderReconWorkspace();
  }

  function updateWorkflowStepper() {
    const s1 = document.getElementById('wfStep1');
    const s2 = document.getElementById('wfStep2');
    const s3 = document.getElementById('wfStep3');
    if (!s1 || !s2 || !s3) return;

    [s1, s2, s3].forEach((el, idx) => {
      const n = idx + 1;
      el.className = 'workflow-step';
      if (n === setupPage) el.classList.add('active');
      else if (n < setupPage || (n === 3 && reconLayout && reconLayout.confirmed)) el.classList.add('done');
    });

    const pill = document.getElementById('setupStatusPill');
    if (pill) {
      if (!reconLayout) pill.textContent = 'Step 1 of 3: Upload PDF';
      else if (reconLayout.confirmed) pill.textContent = `Confirmed (${reconLayout.seats.length} seats)`;
      else pill.textContent = `Step ${setupPage} of 3 (${reconLayout.seats.length} seats)`;
    }
  }

  function renderReconWorkspace() {
    const p1Svg = document.getElementById('p1Svg');
    const p2Svg = document.getElementById('p2Svg');
    const p3Svg = document.getElementById('p3Svg');
    if (!p1Svg || !window.PDFReconstructor) return;
    updateWorkflowStepper();

    const toPage2Btn = document.getElementById('toPage2Btn');
    const p1RemoveBtn = document.getElementById('p1RemoveSeatBtn');
    const p1QuickEdit = document.getElementById('p1QuickEditBar');

    if (!reconLayout) {
      if (toPage2Btn) toPage2Btn.disabled = true;
      if (p1RemoveBtn) p1RemoveBtn.disabled = true;
      if (p1QuickEdit) p1QuickEdit.style.display = 'none';
      p1Svg.innerHTML =
        '<rect x="0" y="0" width="1000" height="660" fill="#f8fafc"></rect>' +
        '<text x="500" y="320" text-anchor="middle" fill="#64748b" font-size="16" font-weight="600">Upload a venue seating-plan PDF above to begin</text>' +
        '<text x="500" y="346" text-anchor="middle" fill="#94a3b8" font-size="13">The reconstructed seating arrangement will appear here.</text>';
      return;
    }

    if (!Array.isArray(reconLayout.categories)) {
      reconLayout.categories = window.PDFReconstructor.DEFAULT_CATEGORIES.map((c) => ({ ...c }));
    }
    if (!reconLayout.sectionColors) reconLayout.sectionColors = {};
    if (!Array.isArray(reconLayout.obstructions)) reconLayout.obstructions = [];

    if (toPage2Btn) toPage2Btn.disabled = reconLayout.seats.length === 0;

    const viewResult = window.PDFReconstructor.computeViewClassifications(
      reconLayout.seats,
      reconLayout.stage,
      reconLayout.obstructions
    );

    // Render Page 1 Preview
    if (setupPage === 1) {
      window.PDFReconstructor.renderReconstructedSvg(p1Svg, reconLayout, {
        selectedIds: reconSelectedIds,
        viewScores: viewResult.scores,
        showSeatNumbers: true,
        showCategories: true,
        showBestView: false,
        viewport: reconViewport
      });
      document.getElementById('p1PreviewSubtitle').textContent =
        `${reconLayout.seats.length} seats • ${reconLayout.metadata.extractionMethod} • Click seat to correct or drag to reposition`;
      if (p1RemoveBtn) p1RemoveBtn.disabled = reconSelectedIds.size === 0;
      if (p1QuickEdit) {
        if (reconSelectedIds.size === 1) {
          const selKey = [...reconSelectedIds][0];
          const s = reconLayout.seats.find((item) => (item.uid || item.id) === selKey || item.id === selKey);
          if (s) {
            p1QuickEdit.style.display = 'flex';
            document.getElementById('p1EditLabel').value = s.id || '';
            document.getElementById('p1EditRow').value = s.row || '';
            document.getElementById('p1EditSection').value = s.section || '';
          }
        } else {
          p1QuickEdit.style.display = 'none';
        }
      }
    }

    // Render Page 2 Designer
    if (setupPage === 2 && p2Svg) {
      window.PDFReconstructor.renderReconstructedSvg(p2Svg, reconLayout, {
        selectedIds: reconSelectedIds,
        viewScores: viewResult.scores,
        showSeatNumbers,
        showCategories,
        showBestView,
        viewport: reconViewport
      });
      renderDynamicLegend('p2DynamicLegend', reconLayout.categories, true);
      const p2Label = document.getElementById('p2SeatCountLabel');
      if (p2Label) {
        p2Label.textContent = `${reconLayout.seats.length} seats • ${new Set(reconLayout.seats.map((s) => s.section).filter(Boolean)).size} sections`;
      }
      renderCategoryManager();
      renderReconSeatEditor(viewResult.scores);

      const bvBanner = document.getElementById('bestViewSummaryBanner');
      if (bvBanner) {
        if (showBestView) {
          bvBanner.innerHTML = `<div><strong>Best View Suggestions (2D Estimate):</strong> ${escapeHtml(viewResult.summary)}</div>`;
          bvBanner.style.display = 'flex';
        } else {
          bvBanner.style.display = 'none';
        }
      }
    }

    // Render Page 3 Overall Review & Confirm
    if (setupPage === 3 && p3Svg) {
      window.PDFReconstructor.renderReconstructedSvg(p3Svg, reconLayout, {
        selectedIds: new Set(),
        viewScores: viewResult.scores,
        showSeatNumbers: true,
        showCategories: true,
        showBestView: true,
        viewport: reconViewport
      });
      renderDynamicLegend('p3DynamicLegend', reconLayout.categories, true);

      const seats = reconLayout.seats;
      const sections = new Set(seats.map((s) => s.section).filter(Boolean));
      document.getElementById('p3TotalSeatsSubtitle').textContent = `${seats.length} total seats across ${sections.size} section(s)`;

      const catCounts = {};
      seats.forEach((s) => {
        const k = s.category || 'Unassigned';
        if (!catCounts[k]) catCounts[k] = { count: 0, price: getSeatPrice(s) };
        catCounts[k].count++;
      });
      document.getElementById('p3CategoryBreakdown').innerHTML = Object.entries(catCounts)
        .map(([name, info]) => `<div><strong>${escapeHtml(name)}:</strong> ${info.count} seat(s) ${name !== 'Unassigned' ? `($${info.price})` : ''}</div>`)
        .join('');

      const confirmedCount = seats.filter((s) => !s.uncertain).length;
      const uncertainCount = seats.filter((s) => s.uncertain).length;
      const missingLabels = seats.filter((s) => !s.seatNumber).length;
      document.getElementById('reconValidationSummary').innerHTML =
        `<div><strong>Confirmed:</strong> ${confirmedCount} &bull; <strong>Uncertain:</strong> ${uncertainCount} &bull; <strong>Missing Labels:</strong> ${missingLabels}</div>`;

      const detailed = window.PDFReconstructor.validateLayoutDetailed(seats, reconLayout.stage, reconLayout.categories);
      const valList = document.getElementById('reconValidationList');
      if (detailed.blockingErrors.length === 0 && detailed.warnings.length === 0) {
        valList.innerHTML =
          '<li style="background: var(--success-bg); border-color: var(--success-border); color: #065f46;">All geometry &amp; validation checks passed. Ready to confirm!</li>';
      } else {
        const blockHtml = detailed.blockingErrors
          .map((e) => `<li style="background: var(--danger-bg); border-color: var(--danger-border); color: #991b1b;"><strong>Blocking Conflict:</strong> ${escapeHtml(e)}</li>`)
          .join('');
        const warnHtml = detailed.warnings.map((w) => `<li>${escapeHtml(w)}</li>`).join('');
        valList.innerHTML = blockHtml + warnHtml;
      }

      const confirmBtn = document.getElementById('confirmLayoutBtn');
      const previewBtn = document.getElementById('previewBookingBtn');
      const confirmStatus = document.getElementById('confirmLayoutStatus');
      confirmBtn.disabled = seats.length === 0 || detailed.hasBlockingConflicts;
      previewBtn.disabled = !reconLayout.confirmed;
      if (detailed.hasBlockingConflicts) {
        confirmBtn.textContent = 'Resolve Conflicts to Confirm';
        confirmStatus.textContent = 'Fix blocking polygon/duplicate conflicts before confirming.';
        confirmStatus.style.color = 'var(--danger)';
      } else if (reconLayout.confirmed) {
        confirmBtn.textContent = 'Layout Confirmed';
        confirmStatus.textContent = 'Active in Seat Booking.';
        confirmStatus.style.color = 'var(--success)';
      } else {
        confirmBtn.textContent = 'Confirm Layout';
        confirmStatus.textContent = 'Confirm to make seats bookable in Seat Booking.';
        confirmStatus.style.color = 'var(--text-muted)';
      }
    }
  }

  function renderCategoryManager() {
    const listEl = document.getElementById('categoryManagerList');
    const applySelect = document.getElementById('applyTierSelect');
    if (!listEl || !applySelect) return;

    const cats = reconLayout && Array.isArray(reconLayout.categories)
      ? reconLayout.categories
      : window.PDFReconstructor.DEFAULT_CATEGORIES;

    listEl.innerHTML = cats
      .map(
        (c, idx) => `
        <div style="display: grid; grid-template-columns: 28px 1fr 70px auto; gap: 6px; align-items: center; padding: 4px 6px; background: #f8fafc; border: 1px solid var(--border-color); border-radius: 6px;">
          <input type="color" class="cat-color-edit" data-cat-idx="${idx}" value="${escapeHtml(c.stroke || '#2563eb')}" style="width: 26px; height: 26px; border: none; padding: 0; cursor: pointer; background: transparent;" />
          <input type="text" class="form-control cat-name-edit" data-cat-idx="${idx}" value="${escapeHtml(c.name)}" style="padding: 4px 8px; font-size: 12px;" />
          <input type="number" class="form-control cat-price-edit" data-cat-idx="${idx}" value="${Number(c.price) || 0}" min="0" style="padding: 4px 6px; font-size: 12px;" />
          <button type="button" class="btn btn-secondary btn-sm cat-save-btn" data-cat-idx="${idx}" style="padding: 4px 8px; font-size: 11px;">Save</button>
        </div>
      `
      )
      .join('');

    applySelect.innerHTML = cats
      .map((c) => `<option value="${escapeHtml(c.name)}">${escapeHtml(c.name)} ($${Number(c.price) || 0})</option>`)
      .join('');
  }

  function renderNamingSectionOptions() {
    const sel = document.getElementById('namingTargetSection');
    if (!sel) return;
    if (!reconLayout || reconLayout.seats.length === 0) {
      sel.innerHTML = '<option value="">No sections</option>';
      return;
    }
    const sections = [...new Set(reconLayout.seats.map((s) => s.section).filter(Boolean))];
    const prev = sel.value;
    sel.innerHTML = sections.map((s) => `<option value="${escapeHtml(s)}">${escapeHtml(s)}</option>`).join('');
    if (sections.includes(prev)) sel.value = prev;
  }

  function renderReconSeatEditor(bestViewScores = new Map()) {
    const body = document.getElementById('reconSeatEditorBody');
    const countLabel = document.getElementById('selectedSeatCountLabel');
    const selectRowBtn = document.getElementById('selectRowBtn');
    const selectSectionBtn = document.getElementById('selectSectionBtn');

    if (!reconLayout || reconSelectedIds.size === 0) {
      countLabel.textContent = 'No seats selected';
      selectRowBtn.disabled = true;
      selectSectionBtn.disabled = true;
      body.innerHTML = `
        <div class="empty-state">
          Click any seat on the SVG map above to edit its ID, number, row, section, ticket category (Platinum/Premium/Standard), availability (Available/Booked/Blocked), or position.
        </div>
      `;
      return;
    }

    const selectedSeats = reconLayout.seats.filter((s) => reconSelectedIds.has(s.uid || s.id));
    countLabel.textContent = `${selectedSeats.length} seat(s) selected`;
    selectRowBtn.disabled = selectedSeats.length !== 1;
    selectSectionBtn.disabled = selectedSeats.length !== 1;

    const cats = reconLayout.categories || window.PDFReconstructor.DEFAULT_CATEGORIES;

    if (selectedSeats.length === 1) {
      const s = selectedSeats[0];
      const seatKey = s.uid || s.id;
      const bvInfo = bestViewScores.get(seatKey);
      const isBooked = s.availability === 'Booked';
      body.innerHTML = `
        <div style="display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; margin-bottom: 10px;">
          <div class="form-group" style="margin-bottom: 0;">
            <label for="editSeatId">Display Label / ID</label>
            <input type="text" id="editSeatId" class="form-control" value="${escapeHtml(s.id)}" />
          </div>
          <div class="form-group" style="margin-bottom: 0;">
            <label for="editSeatNumber">Seat Number</label>
            <input type="text" id="editSeatNumber" class="form-control" value="${escapeHtml(s.seatNumber || '')}" />
          </div>
          <div class="form-group" style="margin-bottom: 0;">
            <label for="editSeatRow">Row</label>
            <input type="text" id="editSeatRow" class="form-control" value="${escapeHtml(s.row || '')}" />
          </div>
          <div class="form-group" style="margin-bottom: 0;">
            <label for="editSeatSection">Section</label>
            <input type="text" id="editSeatSection" class="form-control" value="${escapeHtml(s.section || '')}" />
          </div>
          <div class="form-group" style="margin-bottom: 0;">
            <label for="editSeatCategory">Ticket Category</label>
            <select id="editSeatCategory" class="form-control">
              <option value="" ${!s.category ? 'selected' : ''}>-- Unassigned --</option>
              ${cats.map(
                (c) => `<option value="${escapeHtml(c.name)}" ${s.category === c.name ? 'selected' : ''}>${escapeHtml(c.name)} ($${Number(c.price) || 0})</option>`
              ).join('')}
            </select>
          </div>
          <div class="form-group" style="margin-bottom: 0;">
            <label for="editSeatPrice">Custom Price ($)</label>
            <input type="number" id="editSeatPrice" class="form-control" min="0" value="${getSeatPrice(s)}" />
          </div>
          <div class="form-group" style="margin-bottom: 0;">
            <label for="editSeatAvail">Availability</label>
            <select id="editSeatAvail" class="form-control" ${isBooked ? 'disabled title="Release booked seat via cancellation in Seat Booking"' : ''}>
              ${window.PDFReconstructor.AVAILABILITIES.map(
                (a) => `<option value="${a}" ${s.availability === a ? 'selected' : ''}>${a}</option>`
              ).join('')}
            </select>
          </div>
          <div class="form-group" style="margin-bottom: 0;">
            <label for="editSeatViewOverride">View Classification</label>
            <select id="editSeatViewOverride" class="form-control">
              <option value="" ${!s.viewOverride ? 'selected' : ''}>Auto (${bvInfo ? escapeHtml(bvInfo.viewClass) : 'Est.'})</option>
              ${window.PDFReconstructor.VIEW_CLASSES.map(
                (v) => `<option value="${v}" ${s.viewOverride === v ? 'selected' : ''}>${v}</option>`
              ).join('')}
            </select>
          </div>
          <div class="form-group" style="margin-bottom: 0;">
            <label for="editSeatX">X / Y Position</label>
            <div style="display: flex; gap: 4px;">
              <input type="number" id="editSeatX" class="form-control" value="${s.x}" />
              <input type="number" id="editSeatY" class="form-control" value="${s.y}" />
            </div>
          </div>
          <div class="form-group" style="margin-bottom: 0;">
            <label for="editSeatRot">Size (W/H) &amp; Angle</label>
            <div style="display: flex; gap: 4px;">
              <input type="number" id="editSeatW" class="form-control" min="12" max="48" value="${s.width || 22}" title="Width" />
              <input type="number" id="editSeatRot" class="form-control" min="-180" max="180" value="${s.rotation || 0}" title="Rotation deg" />
            </div>
          </div>
        </div>
        <div style="font-size: 11px; color: var(--text-muted); margin-bottom: 10px;">
          UID: <code>${escapeHtml(seatKey)}</code> &bull; Source: <strong>${escapeHtml(s.source)}</strong> ${s.uncertain ? '&bull; <span style="color:#b45309;font-weight:700;">Uncertain</span>' : ''}
          ${bvInfo ? `&bull; ${escapeHtml(bvInfo.reason)}` : ''}
        </div>
        <div style="display: flex; gap: 8px; flex-wrap: wrap;">
          <button type="button" class="btn btn-primary btn-sm" id="applySingleSeatEditBtn">Apply Changes</button>
          <button type="button" class="btn btn-danger btn-sm" id="deleteSelectedSeatsBtn" ${isBooked ? 'disabled title="Cannot delete a Booked seat"' : ''}>Remove Seat</button>
        </div>
      `;

      document.getElementById('applySingleSeatEditBtn').addEventListener('click', () => {
        const newCat = document.getElementById('editSeatCategory').value;
        const catObj = cats.find((c) => c.name === newCat);
        const rawPrice = parseFloat(document.getElementById('editSeatPrice').value);

        s.id = document.getElementById('editSeatId').value.trim() || s.id;
        s.seatNumber = document.getElementById('editSeatNumber').value.trim();
        s.row = document.getElementById('editSeatRow').value.trim();
        s.section = document.getElementById('editSeatSection').value.trim();
        if (newCat !== s.category && catObj && rawPrice === getSeatPrice(s)) {
          s.price = Number(catObj.price) || 0;
        } else {
          s.price = isNaN(rawPrice) ? 0 : rawPrice;
        }
        s.category = newCat;
        if (!isBooked) {
          s.availability = document.getElementById('editSeatAvail').value;
        }
        s.viewOverride = document.getElementById('editSeatViewOverride').value;
        s.x = parseInt(document.getElementById('editSeatX').value, 10) || s.x;
        s.y = parseInt(document.getElementById('editSeatY').value, 10) || s.y;
        s.width = Math.max(12, Math.min(48, parseInt(document.getElementById('editSeatW').value, 10) || 22));
        s.rotation = parseInt(document.getElementById('editSeatRot').value, 10) || 0;
        s.source = 'manual';
        s.uncertain = false;

        renderReconWorkspace();
        showToast(`Seat ${s.id} updated (persistent UID preserved).`, 'success');
      });
    } else {
      // Multi-seat bulk editor
      const hasBooked = selectedSeats.some((s) => s.availability === 'Booked');
      body.innerHTML = `
        <div style="display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; margin-bottom: 10px;">
          <div class="form-group" style="margin-bottom: 0;">
            <label for="bulkSeatSection">Assign Section (Optional)</label>
            <input type="text" id="bulkSeatSection" class="form-control" placeholder="Leave blank to keep" />
          </div>
          <div class="form-group" style="margin-bottom: 0;">
            <label for="bulkSeatRow">Assign Row (Optional)</label>
            <input type="text" id="bulkSeatRow" class="form-control" placeholder="Leave blank to keep" />
          </div>
          <div class="form-group" style="margin-bottom: 0;">
            <label for="bulkSeatCategory">Ticket Category</label>
            <select id="bulkSeatCategory" class="form-control">
              <option value="">-- Keep Existing --</option>
              ${cats.map((c) => `<option value="${escapeHtml(c.name)}">${escapeHtml(c.name)} ($${Number(c.price) || 0})</option>`).join('')}
            </select>
          </div>
          <div class="form-group" style="margin-bottom: 0;">
            <label for="bulkSeatAvail">Availability</label>
            <select id="bulkSeatAvail" class="form-control">
              <option value="">-- Keep Existing --</option>
              ${window.PDFReconstructor.AVAILABILITIES.map((a) => `<option value="${a}">${a}</option>`).join('')}
            </select>
          </div>
        </div>
        <div style="display: flex; gap: 8px; flex-wrap: wrap;">
          <button type="button" class="btn btn-primary btn-sm" id="applyBulkSeatEditBtn">Apply to ${selectedSeats.length} Seats</button>
          <button type="button" class="btn btn-secondary btn-sm" id="spreadSpacingBtn">Spread Horizontal Spacing (+28px)</button>
          <button type="button" class="btn btn-danger btn-sm" id="deleteSelectedSeatsBtn" ${hasBooked ? 'disabled title="Selection contains Booked seats"' : ''}>Remove ${selectedSeats.length} Seats</button>
        </div>
      `;

      document.getElementById('applyBulkSeatEditBtn').addEventListener('click', () => {
        const sec = document.getElementById('bulkSeatSection').value.trim();
        const row = document.getElementById('bulkSeatRow').value.trim();
        const cat = document.getElementById('bulkSeatCategory').value;
        const avail = document.getElementById('bulkSeatAvail').value;
        const catObj = cats.find((c) => c.name === cat);

        selectedSeats.forEach((seat) => {
          if (sec) seat.section = sec;
          if (row) seat.row = row;
          if (cat) {
            seat.category = cat;
            if (catObj) seat.price = Number(catObj.price) || 0;
          }
          if (avail && seat.availability !== 'Booked') {
            seat.availability = avail;
          }
          seat.source = 'manual';
          seat.uncertain = false;
        });
        renderReconWorkspace();
        showToast(`Updated ${selectedSeats.length} selected seats.`, 'success');
      });

      document.getElementById('spreadSpacingBtn').addEventListener('click', () => {
        const ordered = [...selectedSeats].sort((a, b) => a.x - b.x);
        const anchorX = ordered[0].x;
        ordered.forEach((seat, idx) => {
          seat.x = anchorX + idx * 28;
        });
        renderReconWorkspace();
        showToast('Adjusted horizontal spacing for selected seats.', 'info');
      });
    }

    document.getElementById('deleteSelectedSeatsBtn').addEventListener('click', () => {
      const blockedByBooked = reconLayout.seats.some(
        (s) => reconSelectedIds.has(s.uid || s.id) && s.availability === 'Booked'
      );
      if (blockedByBooked) {
        showToast('Cannot remove Booked seats. Cancel their bookings first.', 'error');
        return;
      }
      const before = reconLayout.seats.length;
      reconLayout.seats = reconLayout.seats.filter((s) => !reconSelectedIds.has(s.uid || s.id));
      reconSelectedIds.clear();
      renderReconWorkspace();
      showToast(`Removed ${before - reconLayout.seats.length} seat(s) from layout.`, 'info');
    });
  }

  function getSvgPoint(svgEl, clientX, clientY, viewport = reconViewport) {
    const rect = svgEl.getBoundingClientRect();
    const scaleX = viewport.w / Math.max(1, rect.width);
    const scaleY = viewport.h / Math.max(1, rect.height);
    return {
      x: Math.round(viewport.x + (clientX - rect.left) * scaleX),
      y: Math.round(viewport.y + (clientY - rect.top) * scaleY)
    };
  }

  function zoomViewport(vp, factor) {
    const nw = Math.max(250, Math.min(2000, Math.round(vp.w * factor)));
    const nh = Math.max(165, Math.min(1320, Math.round(vp.h * factor)));
    const cx = vp.x + vp.w / 2;
    const cy = vp.y + vp.h / 2;
    vp.w = nw;
    vp.h = nh;
    vp.x = Math.round(cx - nw / 2);
    vp.y = Math.round(cy - nh / 2);
  }

  function fitViewportToLayout(vp, layout) {
    if (!layout || layout.seats.length === 0) {
      vp.x = 0; vp.y = 0; vp.w = 1000; vp.h = 660;
      return;
    }
    const xs = layout.seats.map((s) => s.x).concat([layout.stage.x - layout.stage.width / 2, layout.stage.x + layout.stage.width / 2]);
    const ys = layout.seats.map((s) => s.y).concat([layout.stage.y - layout.stage.height / 2, layout.stage.y + layout.stage.height / 2]);
    const minX = Math.min(...xs) - 45;
    const maxX = Math.max(...xs) + 45;
    const minY = Math.min(...ys) - 45;
    const maxY = Math.max(...ys) + 45;
    const spanW = Math.max(250, maxX - minX);
    const spanH = Math.max(165, maxY - minY);
    const aspect = 1000 / 660;
    if (spanW / spanH > aspect) {
      vp.w = Math.round(spanW);
      vp.h = Math.round(spanW / aspect);
    } else {
      vp.h = Math.round(spanH);
      vp.w = Math.round(spanH * aspect);
    }
    vp.x = Math.round((minX + maxX) / 2 - vp.w / 2);
    vp.y = Math.round((minY + maxY) / 2 - vp.h / 2);
  }

  function bindReconEvents() {
    const dropzone = document.getElementById('pdfDropzone');
    const fileInput = document.getElementById('pdfFileInput');

    dropzone.addEventListener('click', () => fileInput.click());
    dropzone.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        fileInput.click();
      }
    });

    dropzone.addEventListener('dragover', (e) => {
      e.preventDefault();
      dropzone.classList.add('dragover');
    });
    dropzone.addEventListener('dragleave', () => dropzone.classList.remove('dragover'));
    dropzone.addEventListener('drop', (e) => {
      e.preventDefault();
      dropzone.classList.remove('dragover');
      if (e.dataTransfer.files && e.dataTransfer.files[0]) {
        handlePdfFileSelected(e.dataTransfer.files[0]);
      }
    });

    fileInput.addEventListener('change', () => {
      if (fileInput.files && fileInput.files[0]) {
        handlePdfFileSelected(fileInput.files[0]);
      }
    });

    // Input Method Toggle on Page 1 (Upload PDF vs Paste Seating Layout)
    document.querySelectorAll('.input-method-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const method = btn.dataset.inputMethod;
        document.querySelectorAll('.input-method-btn').forEach((b) => {
          b.classList.toggle('btn-primary', b === btn);
          b.classList.toggle('btn-secondary', b !== btn);
        });
        document.getElementById('input-method-pdf').style.display = method === 'pdf' ? 'block' : 'none';
        document.getElementById('input-method-paste').style.display = method === 'paste' ? 'block' : 'none';
      });
    });

    function showPasteValidationResult(res) {
      const box = document.getElementById('pasteValidationBox');
      if (!box) return;
      box.style.display = 'block';
      if (!res.valid) {
        box.style.background = 'var(--danger-bg)';
        box.style.border = '1px solid var(--danger-border)';
        box.style.color = '#991b1b';
        box.innerHTML =
          `<strong>Validation Errors (${res.errors.length}):</strong>` +
          `<ul style="margin: 6px 0 0 18px;">${res.errors.map((e) => `<li>${escapeHtml(e)}</li>`).join('')}</ul>`;
      } else {
        box.style.background = 'var(--success-bg)';
        box.style.border = '1px solid var(--success-border)';
        box.style.color = '#065f46';
        const m = res.layout.metadata;
        box.innerHTML =
          `<strong>Valid Layout:</strong> ${m.totalDetected} seats across ${m.detectedSections.length} section(s) (${escapeHtml(m.detectedSections.join(', '))}) and ${m.extractedRows.length} row(s).` +
          (res.warnings.length ? `<div style="margin-top:4px;color:#92400e;">${escapeHtml(res.warnings[0])}</div>` : '');
      }
    }

    document.getElementById('validatePasteBtn').addEventListener('click', () => {
      const raw = document.getElementById('pasteLayoutInput').value;
      const res = window.PDFReconstructor.parsePastedSeatingLayout(raw);
      showPasteValidationResult(res);
      if (res.valid) showToast(`Validated ${res.layout.seats.length} seats.`, 'success');
      else showToast(`Found ${res.errors.length} validation error(s).`, 'error');
    });

    document.getElementById('clearPasteBtn').addEventListener('click', () => {
      document.getElementById('pasteLayoutInput').value = '';
      const box = document.getElementById('pasteValidationBox');
      if (box) box.style.display = 'none';
    });

    document.getElementById('generatePastePreviewBtn').addEventListener('click', () => {
      const raw = document.getElementById('pasteLayoutInput').value;
      const res = window.PDFReconstructor.parsePastedSeatingLayout(raw);
      showPasteValidationResult(res);
      if (!res.valid) {
        showToast('Fix validation errors before generating preview.', 'error');
        return;
      }
      reconLayout = res.layout;
      reconSelectedIds.clear();
      fitViewportToLayout(reconViewport, reconLayout);
      showBestView = false;
      p1AddSeatMode = false;
      renderReconWorkspace();
      showToast(`Generated preview for ${reconLayout.seats.length} pasted seats. Arrange visually or continue to Page 2.`, 'success');
    });

    // Page 2 Geometry Arrangement Presets
    document.querySelectorAll('.p2-arrange-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        if (!reconLayout || reconLayout.seats.length === 0) return;
        const mode = btn.dataset.arrange;
        window.PDFReconstructor.arrangeSeatsGeometry(reconLayout.seats, reconSelectedIds, reconLayout.stage, mode);
        fitViewportToLayout(reconViewport, reconLayout);
        renderReconWorkspace();
        showToast(`Applied "${mode}" arrangement.`, 'info');
      });
    });

    // 3-Page Setup Navigation
    ['wfStep1', 'wfStep2', 'wfStep3'].forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.addEventListener('click', () => goToSetupPage(parseInt(el.dataset.setupPage, 10)));
    });
    document.getElementById('toPage2Btn').addEventListener('click', () => goToSetupPage(2));
    document.getElementById('backToPage1Btn').addEventListener('click', () => goToSetupPage(1));
    document.getElementById('toPage3Btn').addEventListener('click', () => goToSetupPage(3));
    document.getElementById('backToPage2Btn').addEventListener('click', () => goToSetupPage(2));
    document.getElementById('previewBookingBtn').addEventListener('click', () => navigateTo('booking'));

    document.getElementById('removePdfBtn').addEventListener('click', removeUploadedPdf);
    document.getElementById('analyzePdfBtn').addEventListener('click', runPdfAnalysis);
    const replaceBtn = document.getElementById('replaceFileBtn');
    if (replaceBtn) {
      replaceBtn.addEventListener('click', () => document.getElementById('pdfFileInput').click());
    }

    const pdfPageSel = document.getElementById('pdfPageSelect');
    if (pdfPageSel) {
      pdfPageSel.addEventListener('change', async (e) => {
        if (!currentPdfDoc) return;
        const p = parseInt(e.target.value, 10);
        const previewCanvas = document.getElementById('sourcePreviewCanvas');
        if (previewCanvas) {
          await window.PDFReconstructor.renderPdfPageToCanvas(currentPdfDoc, p, previewCanvas, 1.0);
        }
      });
    }

    // Clipboard Image Paste (Ctrl+V & Paste Image button)
    window.addEventListener('paste', (e) => {
      if (activeSection !== 'recognition' || setupPage !== 1) return;
      const items = e.clipboardData && e.clipboardData.items;
      if (!items) return;
      for (let i = 0; i < items.length; i++) {
        if (items[i].type && items[i].type.startsWith('image/')) {
          const file = items[i].getAsFile();
          if (file) {
            e.preventDefault();
            handlePdfFileSelected(file);
            return;
          }
        }
      }
    });

    const pasteBtn = document.getElementById('pasteClipboardBtn');
    if (pasteBtn) {
      pasteBtn.addEventListener('click', async () => {
        if (!navigator.clipboard || !navigator.clipboard.read) {
          showToast('Clipboard read API unavailable here — press Ctrl+V directly to paste an image.', 'info');
          return;
        }
        try {
          const items = await navigator.clipboard.read();
          for (const item of items) {
            const imgType = item.types.find((t) => t.startsWith('image/'));
            if (imgType) {
              const blob = await item.getType(imgType);
              const file = new File([blob], 'pasted-layout.png', { type: imgType });
              await handlePdfFileSelected(file);
              return;
            }
          }
          showToast('No image found on clipboard. Copy a screenshot or image and try again.', 'info');
        } catch (err) {
          showToast('Clipboard access denied by browser — press Ctrl+V directly to paste.', 'error');
        }
      });
    }

    const rerunIntelBtn = document.getElementById('rerunIntelligenceBtn');
    if (rerunIntelBtn) {
      rerunIntelBtn.addEventListener('click', () => {
        rejectedPremiumUids.clear();
        renderSeatIntelligence();
        showToast('Re-evaluated Seat Intelligence from current layout.', 'info');
      });
    }

    // Page 1 Preview SVG interactions (select, drag, add seat, remove seat, quick edit)
    const p1Svg = document.getElementById('p1Svg');
    p1Svg.addEventListener('mousedown', (e) => {
      if (!reconLayout) return;
      const pt = getSvgPoint(p1Svg, e.clientX, e.clientY, reconViewport);
      if (p1AddSeatMode) {
        const newIdx = reconLayout.seats.length + 1;
        const newUid = `seat_uid_m_${Date.now().toString(36)}_${newIdx}`;
        const newId = `M${newIdx}`;
        reconLayout.seats.push({
          uid: newUid, id: newId, seatNumber: String(newIdx), row: 'M', section: 'Custom',
          x: pt.x, y: pt.y, width: 22, height: 20, rotation: 0,
          category: '', price: 0, availability: 'Available', viewOverride: '', source: 'manual', uncertain: false
        });
        reconSelectedIds = new Set([newUid]);
        renderReconWorkspace();
        showToast(`Added seat ${newId}.`, 'success');
        return;
      }
      const seatNode = e.target.closest('.svg-seat-node');
      if (seatNode) {
        const uid = seatNode.dataset.seatUid || seatNode.dataset.seatId;
        reconSelectedIds = new Set([uid]);
        const seat = reconLayout.seats.find((s) => (s.uid || s.id) === uid || s.id === uid);
        if (seat) dragState = { type: 'seat', svg: p1Svg, seatUid: seat.uid || seat.id, startPt: pt, origX: seat.x, origY: seat.y };
        renderReconWorkspace();
        return;
      }
      const stageNode = e.target.closest('.svg-stage-group');
      if (stageNode) {
        dragState = { type: 'stage', svg: p1Svg, startPt: pt, origX: reconLayout.stage.x, origY: reconLayout.stage.y };
      }
    });

    document.getElementById('p1AddSeatBtn').addEventListener('click', (e) => {
      if (!reconLayout) {
        showToast('Upload and recognize a PDF first.', 'info');
        return;
      }
      p1AddSeatMode = !p1AddSeatMode;
      e.target.classList.toggle('btn-primary', p1AddSeatMode);
      e.target.classList.toggle('btn-secondary', !p1AddSeatMode);
      showToast(p1AddSeatMode ? 'Click anywhere on the preview to add a seat.' : 'Add Seat mode off.', 'info');
    });

    document.getElementById('p1RemoveSeatBtn').addEventListener('click', () => {
      if (!reconLayout || reconSelectedIds.size === 0) return;
      const hasBooked = reconLayout.seats.some((s) => reconSelectedIds.has(s.uid || s.id) && s.availability === 'Booked');
      if (hasBooked) {
        showToast('Cannot remove Booked seats.', 'error');
        return;
      }
      reconLayout.seats = reconLayout.seats.filter((s) => !reconSelectedIds.has(s.uid || s.id));
      reconSelectedIds.clear();
      renderReconWorkspace();
      showToast('Removed selected seat.', 'info');
    });

    document.getElementById('p1ApplyEditBtn').addEventListener('click', () => {
      if (!reconLayout || reconSelectedIds.size !== 1) return;
      const key = [...reconSelectedIds][0];
      const s = reconLayout.seats.find((item) => (item.uid || item.id) === key || item.id === key);
      if (!s) return;
      s.id = document.getElementById('p1EditLabel').value.trim() || s.id;
      s.seatNumber = s.id;
      s.row = document.getElementById('p1EditRow').value.trim();
      s.section = document.getElementById('p1EditSection').value.trim();
      s.source = 'manual';
      s.uncertain = false;
      renderReconWorkspace();
      showToast(`Updated seat ${s.id}.`, 'success');
    });

    // Confirm Layout for Booking (strictly blocked if geometry conflicts exist)
    document.getElementById('confirmLayoutBtn').addEventListener('click', () => {
      if (!reconLayout || reconLayout.seats.length === 0) {
        showToast('No seats available to confirm.', 'error');
        return;
      }
      const detailed = window.PDFReconstructor.validateLayoutDetailed(
        reconLayout.seats,
        reconLayout.stage,
        reconLayout.categories
      );
      if (detailed.hasBlockingConflicts) {
        showToast(`Cannot confirm layout: ${detailed.blockingErrors[0]}`, 'error');
        return;
      }
      reconLayout.stage.confirmedByUser = true;
      reconLayout.confirmed = true;
      bookingMode = 'pdf';
      pdfBookingSelectedIds.clear();
      pdfBookingInspectId = null;
      fitViewportToLayout(bookViewport, reconLayout);
      try {
        localStorage.setItem(RECON_STORAGE_KEY, JSON.stringify(reconLayout));
      } catch (err) {
        console.warn('Could not persist confirmed layout:', err);
      }
      renderAll();
      showToast(`Confirmed ${reconLayout.seats.length} seats for booking. Open Seat Booking to book.`, 'success');
    });

    // PDF Booking SVG interactions (uses persistent seatUid, supports Held/Booked/Blocked)
    const bookSvgEl = document.getElementById('pdfBookingSvg');
    bookSvgEl.addEventListener('click', (e) => {
      if (!reconLayout || !reconLayout.confirmed) return;
      const node = e.target.closest('.svg-seat-node');
      if (!node) return;
      const uid = node.dataset.seatUid || node.dataset.seatId;
      const seat = reconLayout.seats.find((s) => (s.uid || s.id) === uid || s.id === uid);
      if (!seat) return;
      const seatKey = seat.uid || seat.id;

      if (seat.availability === 'Blocked') {
        showToast(`Seat ${seat.id} is Blocked and cannot be selected.`, 'error');
        return;
      }
      if (seat.availability === 'Booked' || seat.availability === 'Held') {
        pdfBookingSelectedIds.clear();
        pdfBookingInspectId = seatKey;
        renderPdfBookingView();
        return;
      }

      pdfBookingInspectId = null;
      if (pdfBookingSelectedIds.has(seatKey)) {
        pdfBookingSelectedIds.delete(seatKey);
      } else {
        pdfBookingSelectedIds.add(seatKey);
      }
      renderPdfBookingView();
    });

    // Booking SVG Zoom / Pan / View Quality controls
    document.getElementById('bookZoomInBtn').addEventListener('click', () => {
      zoomViewport(bookViewport, 0.8);
      renderPdfBookingView();
    });
    document.getElementById('bookZoomOutBtn').addEventListener('click', () => {
      zoomViewport(bookViewport, 1.25);
      renderPdfBookingView();
    });
    document.getElementById('bookFitBtn').addEventListener('click', () => {
      fitViewportToLayout(bookViewport, reconLayout);
      renderPdfBookingView();
    });
    document.getElementById('bookToggleViewBtn').addEventListener('click', (e) => {
      bookShowView = !bookShowView;
      e.target.classList.toggle('btn-primary', bookShowView);
      e.target.classList.toggle('btn-secondary', !bookShowView);
      renderPdfBookingView();
    });
    bookSvgEl.addEventListener('wheel', (e) => {
      if (!reconLayout) return;
      e.preventDefault();
      zoomViewport(bookViewport, e.deltaY < 0 ? 0.88 : 1.14);
      renderPdfBookingView();
    }, { passive: false });

    document.getElementById('pdfBookingClearSelBtn').addEventListener('click', () => {
      pdfBookingSelectedIds.clear();
      pdfBookingInspectId = null;
      renderPdfBookingView();
    });

    document.getElementById('switchToDemoBookingBtn').addEventListener('click', () => {
      bookingMode = 'legacy';
      renderBookingSection();
    });

    document.getElementById('switchToPdfBookingBtn').addEventListener('click', () => {
      bookingMode = 'pdf';
      renderBookingSection();
    });

    // Page 2 SVG Interactive Selection, Dragging & Panning
    const svgEl = document.getElementById('p2Svg');
    svgEl.addEventListener('mousedown', (e) => {
      if (!reconLayout) return;
      const pt = getSvgPoint(svgEl, e.clientX, e.clientY, reconViewport);

      const seatNode = e.target.closest('.svg-seat-node');
      if (seatNode) {
        const uid = seatNode.dataset.seatUid || seatNode.dataset.seatId;
        if (e.shiftKey) {
          if (reconSelectedIds.has(uid)) reconSelectedIds.delete(uid);
          else reconSelectedIds.add(uid);
        } else if (!reconSelectedIds.has(uid)) {
          reconSelectedIds = new Set([uid]);
        }
        const seat = reconLayout.seats.find((s) => (s.uid || s.id) === uid || s.id === uid);
        if (seat) {
          dragState = { type: 'seat', svg: svgEl, seatUid: seat.uid || seat.id, startPt: pt, origX: seat.x, origY: seat.y };
        }
        renderReconWorkspace();
        return;
      }

      const stageNode = e.target.closest('.svg-stage-group');
      if (stageNode) {
        dragState = {
          type: 'stage',
          svg: svgEl,
          startPt: pt,
          origX: reconLayout.stage.x,
          origY: reconLayout.stage.y
        };
        return;
      }

      dragState = {
        type: 'pan',
        svg: svgEl,
        startClientX: e.clientX,
        startClientY: e.clientY,
        origVpX: reconViewport.x,
        origVpY: reconViewport.y
      };
    });

    svgEl.addEventListener('wheel', (e) => {
      if (!reconLayout) return;
      e.preventDefault();
      zoomViewport(reconViewport, e.deltaY < 0 ? 0.88 : 1.14);
      renderReconWorkspace();
    }, { passive: false });

    window.addEventListener('mousemove', (e) => {
      if (!dragState || !reconLayout) return;
      const activeSvg = dragState.svg || svgEl;
      if (dragState.type === 'pan') {
        const rect = activeSvg.getBoundingClientRect();
        const dx = (e.clientX - dragState.startClientX) * (reconViewport.w / Math.max(1, rect.width));
        const dy = (e.clientY - dragState.startClientY) * (reconViewport.h / Math.max(1, rect.height));
        reconViewport.x = Math.round(dragState.origVpX - dx);
        reconViewport.y = Math.round(dragState.origVpY - dy);
        renderReconWorkspace();
        return;
      }

      const pt = getSvgPoint(activeSvg, e.clientX, e.clientY, reconViewport);
      const dx = pt.x - dragState.startPt.x;
      const dy = pt.y - dragState.startPt.y;

      if (dragState.type === 'stage') {
        reconLayout.stage.x = Math.max(40, Math.min(960, dragState.origX + dx));
        reconLayout.stage.y = Math.max(30, Math.min(630, dragState.origY + dy));
      } else if (dragState.type === 'seat') {
        const seat = reconLayout.seats.find((s) => (s.uid || s.id) === dragState.seatUid);
        if (seat) {
          seat.x = Math.max(15, Math.min(985, dragState.origX + dx));
          seat.y = Math.max(15, Math.min(645, dragState.origY + dy));
          seat.source = 'manual';
        }
      }
      renderReconWorkspace();
    });

    window.addEventListener('mouseup', () => {
      if (dragState) dragState = null;
    });

    // Zoom / Fit / Reset / Best View
    document.getElementById('reconZoomInBtn').addEventListener('click', () => {
      zoomViewport(reconViewport, 0.8);
      renderReconWorkspace();
    });
    document.getElementById('reconZoomOutBtn').addEventListener('click', () => {
      zoomViewport(reconViewport, 1.25);
      renderReconWorkspace();
    });
    document.getElementById('reconFitBtn').addEventListener('click', () => {
      fitViewportToLayout(reconViewport, reconLayout);
      renderReconWorkspace();
    });
    document.getElementById('reconResetViewBtn').addEventListener('click', () => {
      reconViewport = { x: 0, y: 0, w: 1000, h: 660 };
      renderReconWorkspace();
    });

    // Assign Section on Page 2
    document.getElementById('p2AssignSectionBtn').addEventListener('click', () => {
      if (!reconLayout || reconSelectedIds.size === 0) {
        showToast('Select seat(s) on the map first.', 'info');
        return;
      }
      const secName = document.getElementById('p2SectionNameInput').value.trim();
      if (!secName) {
        showToast('Enter a section name.', 'error');
        return;
      }
      reconLayout.seats.forEach((s) => {
        if (reconSelectedIds.has(s.uid || s.id)) s.section = secName;
      });
      document.getElementById('p2SectionNameInput').value = '';
      renderReconWorkspace();
      showToast(`Assigned ${reconSelectedIds.size} seat(s) to section "${secName}".`, 'success');
    });

    // Category Manager Events
    document.getElementById('categoryManagerList').addEventListener('click', (e) => {
      const btn = e.target.closest('.cat-save-btn');
      if (!btn) return;
      const idx = parseInt(btn.dataset.catIdx, 10);
      const cats = reconLayout ? reconLayout.categories : window.PDFReconstructor.DEFAULT_CATEGORIES;
      const cat = cats[idx];
      if (!cat) return;

      const oldName = cat.name;
      const rowEl = btn.parentElement;
      const newName = rowEl.querySelector('.cat-name-edit').value.trim() || oldName;
      const newPrice = Math.max(0, parseFloat(rowEl.querySelector('.cat-price-edit').value) || 0);
      const newStroke = rowEl.querySelector('.cat-color-edit').value;

      cat.name = newName;
      cat.price = newPrice;
      cat.stroke = newStroke;
      cat.color = `${newStroke}22`;
      cat.textColor = '#0f172a';

      if (reconLayout) {
        reconLayout.seats.forEach((s) => {
          if (s.category === oldName) {
            s.category = newName;
            s.price = newPrice;
          }
        });
      }
      renderReconWorkspace();
      showToast(`Saved category "${newName}" ($${newPrice}).`, 'success');
    });

    document.getElementById('addCategoryBtn').addEventListener('click', () => {
      if (!reconLayout) {
        showToast('Analyze or load a layout first.', 'info');
        return;
      }
      const name = document.getElementById('newCatNameInput').value.trim();
      const price = Math.max(0, parseFloat(document.getElementById('newCatPriceInput').value) || 0);
      const stroke = document.getElementById('newCatColorInput').value;
      if (!name) {
        showToast('Enter a category name.', 'error');
        return;
      }
      if (!Array.isArray(reconLayout.categories)) reconLayout.categories = [];
      reconLayout.categories.push({
        id: `cat_${Date.now().toString(36)}`,
        name,
        color: `${stroke}22`,
        stroke,
        textColor: '#0f172a',
        price
      });
      document.getElementById('newCatNameInput').value = '';
      renderReconWorkspace();
      showToast(`Added category "${name}" ($${price}).`, 'success');
    });

    document.getElementById('applyTierToSelectedBtn').addEventListener('click', () => {
      if (!reconLayout || reconSelectedIds.size === 0) {
        showToast('Select one or more seats first.', 'info');
        return;
      }
      const tierName = document.getElementById('applyTierSelect').value;
      const cat = reconLayout.categories.find((c) => c.name === tierName);
      if (!cat) return;
      reconLayout.seats.forEach((s) => {
        if (reconSelectedIds.has(s.uid || s.id)) {
          s.category = cat.name;
          s.price = Number(cat.price) || 0;
        }
      });
      renderReconWorkspace();
      showToast(`Applied "${cat.name}" ($${cat.price}) to ${reconSelectedIds.size} seat(s).`, 'success');
    });

    // Best View Toggle
    document.getElementById('toggleBestViewBtn').addEventListener('click', (e) => {
      if (!reconLayout) {
        showToast('Recognize or load a layout first.', 'info');
        return;
      }
      showBestView = !showBestView;
      e.target.classList.toggle('btn-primary', showBestView);
      e.target.classList.toggle('btn-secondary', !showBestView);
      renderReconWorkspace();
    });

    document.getElementById('clearSelectionBtn').addEventListener('click', () => {
      reconSelectedIds.clear();
      renderReconWorkspace();
    });

    document.getElementById('selectRowBtn').addEventListener('click', () => {
      if (!reconLayout || reconSelectedIds.size !== 1) return;
      const firstKey = [...reconSelectedIds][0];
      const target = reconLayout.seats.find((s) => (s.uid || s.id) === firstKey || s.id === firstKey);
      if (!target || !target.row) return;
      reconLayout.seats.forEach((s) => {
        if (s.row === target.row && s.section === target.section) reconSelectedIds.add(s.uid || s.id);
      });
      renderReconWorkspace();
    });

    document.getElementById('selectSectionBtn').addEventListener('click', () => {
      if (!reconLayout || reconSelectedIds.size !== 1) return;
      const firstKey = [...reconSelectedIds][0];
      const target = reconLayout.seats.find((s) => (s.uid || s.id) === firstKey || s.id === firstKey);
      if (!target || !target.section) return;
      reconLayout.seats.forEach((s) => {
        if (s.section === target.section) reconSelectedIds.add(s.uid || s.id);
      });
      renderReconWorkspace();
    });

    // Save / Reopen / Export JSON
    document.getElementById('saveReconLayoutBtn').addEventListener('click', () => {
      if (!reconLayout) {
        showToast('No reconstructed layout to save.', 'error');
        return;
      }
      try {
        localStorage.setItem(RECON_STORAGE_KEY, JSON.stringify(reconLayout));
        showToast('Reconstructed layout saved to LocalStorage.', 'success');
      } catch (err) {
        showToast('Failed to save layout (storage limit reached).', 'error');
      }
    });

    document.getElementById('loadReconLayoutBtn').addEventListener('click', () => {
      const saved = loadSavedReconLayout();
      if (!saved) {
        showToast('No saved layout found in LocalStorage.', 'info');
        return;
      }
      reconLayout = saved;
      reconSelectedIds.clear();
      fitViewportToLayout(reconViewport, reconLayout);
      fitViewportToLayout(bookViewport, reconLayout);
      renderReconWorkspace();
      showToast(`Reopened saved layout (${saved.seats.length} seats).`, 'success');
    });

    document.getElementById('exportReconJsonBtn').addEventListener('click', () => {
      if (!reconLayout) {
        showToast('No reconstructed layout to export.', 'error');
        return;
      }
      const blob = new Blob([JSON.stringify(reconLayout, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `seatai-reconstructed-layout-${Date.now()}.json`;
      a.click();
      URL.revokeObjectURL(url);
      showToast('Exported seating layout JSON.', 'success');
    });
  }

  function renderAll() {
    renderDashboard();
    renderRecognition();
    renderBookingSection();
    renderAnalytics();
    renderAIInsights();
  }

  function resetDemo() {
    appState = buildDefaultState();
    selectedSeatId = null;
    saveState();
    renderAll();
    showToast('Demo dataset restored to initial sample state.', 'info');
  }

  // Event Listeners
  function bindEvents() {
    // Sidebar navigation
    document.querySelectorAll('.nav-item').forEach((btn) => {
      btn.addEventListener('click', () => navigateTo(btn.dataset.section));
    });

    // Quick navigation buttons inside cards
    document.querySelectorAll('[data-nav]').forEach((btn) => {
      btn.addEventListener('click', () => navigateTo(btn.dataset.nav));
    });

    // Mobile menu toggle
    document.getElementById('mobileMenuBtn').addEventListener('click', () => {
      document.getElementById('sidebar').classList.toggle('open');
    });

    // Reset Demo
    document.getElementById('resetDemoBtn').addEventListener('click', resetDemo);

    // PDF Recognition & Reconstruction Events
    bindReconEvents();

    // Booking seat map click (delegated)
    document.getElementById('bookingSeatMap').addEventListener('click', (e) => {
      const btn = e.target.closest('.seat-btn');
      if (!btn) return;
      selectedSeatId = btn.dataset.seatId;
      renderBookingSection();
    });

    // Booking filters & search
    document.getElementById('bookingSectionFilter').addEventListener('change', renderBookingSection);
    document.getElementById('bookingStatusFilter').addEventListener('change', renderBookingSection);
    document.getElementById('bookingSearchInput').addEventListener('input', renderBookingTable);

    // Booking table cancel button (delegated)
    document.getElementById('bookingRecordsBody').addEventListener('click', (e) => {
      const btn = e.target.closest('.cancel-row-btn');
      if (!btn) return;
      cancelBookingByRef(btn.dataset.ref);
    });

    // Refresh Insights
    document.getElementById('refreshInsightsBtn').addEventListener('click', () => {
      renderAIInsights();
      showToast('Simulated AI rules re-evaluated against current data.', 'info');
    });
  }

  // Initialize App
  document.addEventListener('DOMContentLoaded', () => {
    bindEvents();
    renderAll();
    checkBackendPhase1();
  });
})();
