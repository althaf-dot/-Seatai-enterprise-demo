/**
 * SeatAI Enterprise — PDF Seating Plan Recognition & SVG Reconstruction Engine
 * Pure browser-based module using PDF.js (vector/text + raster fallback) and independent SVG rendering.
 */

(function (global) {
  'use strict';

  const SVG_WIDTH = 1000;
  const SVG_HEIGHT = 660;
  const MARGIN = 55;

  const DEFAULT_CATEGORIES = [
    { id: 'cat_premium', name: 'Premium', color: '#ede9fe', stroke: '#7c3aed', textColor: '#4c1d95', price: 150 },
    { id: 'cat_platinum', name: 'Platinum', color: '#dbeafe', stroke: '#2563eb', textColor: '#1e3a8a', price: 120 },
    { id: 'cat_gold', name: 'Gold', color: '#fef3c7', stroke: '#d97706', textColor: '#78350f', price: 90 },
    { id: 'cat_silver', name: 'Silver', color: '#e2e8f0', stroke: '#475569', textColor: '#1e293b', price: 65 },
    { id: 'cat_general', name: 'General Admission', color: '#d1fae5', stroke: '#059669', textColor: '#065f46', price: 45 }
  ];

  const CATEGORIES = DEFAULT_CATEGORIES.map((c) => c.name);
  const AVAILABILITIES = ['Available', 'Held', 'Booked', 'Blocked'];
  const VIEW_CLASSES = ['Excellent View', 'Very Good View', 'Good View', 'Restricted View'];

  const VIEW_COLORS = {
    'Excellent View': { fill: '#10b981', stroke: '#047857' },
    'Very Good View': { fill: '#3b82f6', stroke: '#1d4ed8' },
    'Good View': { fill: '#f59e0b', stroke: '#b45309' },
    'Restricted View': { fill: '#ef4444', stroke: '#b91c1c' }
  };

  /**
   * Configure PDF.js worker safely (handles file:// protocol where external workers may be blocked).
   */
  function configurePdfJs() {
    if (!global.pdfjsLib) {
      throw new Error('PDF.js library failed to load. Check your internet connection and reload.');
    }
    if (global.location && global.location.protocol === 'file:') {
      // On file:// protocol, external CDN workers can fail CORS; disableWorker runs cleanly in-thread.
      global.pdfjsLib.GlobalWorkerOptions.workerSrc = '';
    } else if (!global.pdfjsLib.GlobalWorkerOptions.workerSrc) {
      global.pdfjsLib.GlobalWorkerOptions.workerSrc =
        'https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js';
    }
  }

  /**
   * Validate an uploaded PDF or image file (PDF, PNG, JPG/JPEG, WEBP).
   */
  function validateLayoutFile(file) {
    if (!file) return { valid: false, kind: null, error: 'No file selected.' };
    const name = (file.name || '').toLowerCase();
    const type = (file.type || '').toLowerCase();
    const isPdf = type === 'application/pdf' || name.endsWith('.pdf');
    const isImage =
      type === 'image/png' ||
      type === 'image/jpeg' ||
      type === 'image/webp' ||
      name.endsWith('.png') ||
      name.endsWith('.jpg') ||
      name.endsWith('.jpeg') ||
      name.endsWith('.webp');

    if (!isPdf && !isImage) {
      return {
        valid: false,
        kind: null,
        error: 'Unsupported format. Please upload or paste a PDF, PNG, JPG, or WEBP file.'
      };
    }
    if (file.size === 0) {
      return { valid: false, kind: null, error: 'The supplied file is empty (0 bytes).' };
    }
    const maxBytes = 25 * 1024 * 1024;
    if (file.size > maxBytes) {
      return { valid: false, kind: null, error: 'File exceeds the 25 MB browser limit.' };
    }
    return { valid: true, kind: isPdf ? 'pdf' : 'image' };
  }

  function validatePdfFile(file) {
    return validateLayoutFile(file);
  }

  /**
   * Load a PDF document from ArrayBuffer with graceful error handling for encrypted/corrupted PDFs.
   */
  async function loadPdfDocument(arrayBuffer) {
    configurePdfJs();
    const useWorker = !(global.location && global.location.protocol === 'file:');
    try {
      const loadingTask = global.pdfjsLib.getDocument({
        data: arrayBuffer,
        disableWorker: !useWorker
      });
      const pdfDoc = await loadingTask.promise;
      if (!pdfDoc || pdfDoc.numPages < 1) {
        throw new Error('PDF contains no readable pages.');
      }
      return pdfDoc;
    } catch (err) {
      if (err && err.name === 'PasswordException') {
        throw new Error('This PDF is password-protected or encrypted. Please upload an unlocked PDF.');
      }
      if (err && err.name === 'InvalidPDFException') {
        throw new Error('The uploaded file appears to be corrupted or is not a valid PDF.');
      }
      throw new Error(err && err.message ? err.message : 'Unable to parse PDF document.');
    }
  }

  /**
   * Render a PDF page onto a target canvas for reference preview and/or raster analysis.
   * Caps maximum pixel dimension to 1800px to handle large architectural PDFs safely.
   */
  async function renderPdfPageToCanvas(pdfDoc, pageNumber, canvas, targetScale = 1.6) {
    const page = await pdfDoc.getPage(pageNumber);
    const baseVp = page.getViewport({ scale: 1.0 });
    const maxDim = Math.max(baseVp.width, baseVp.height, 1);
    const safeScale = Math.min(targetScale, 1800 / maxDim);
    const viewport = page.getViewport({ scale: safeScale });
    canvas.width = Math.max(1, Math.floor(viewport.width));
    canvas.height = Math.max(1, Math.floor(viewport.height));
    const ctx = canvas.getContext('2d', { willReadFrequently: true });
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    await page.render({ canvasContext: ctx, viewport }).promise;
    return { page, viewport };
  }

  /**
   * Extract text items and vector seat/stage candidates from a PDF.js page.
   */
  async function extractVectorAndText(page) {
    const viewport = page.getViewport({ scale: 1.0 });
    const textContent = await page.getTextContent();
    const opList = await page.getOperatorList();
    const OPS = global.pdfjsLib.OPS;

    const textItems = (textContent.items || [])
      .map((item) => {
        const str = (item.str || '').trim();
        if (!str) return null;
        const tx = item.transform || [1, 0, 0, 1, 0, 0];
        const w = item.width || str.length * 5;
        const h = item.height || Math.abs(tx[3]) || 10;
        // Flip Y from PDF bottom-left origin to top-left origin and center on text box
        const x = tx[4] + w / 2;
        const y = viewport.height - tx[5] - h / 2;
        return {
          str,
          x,
          y,
          width: w,
          height: h
        };
      })
      .filter(Boolean);

    // Parse vector rectangles / paths from operator list
    const vectorRects = [];
    const fnArray = opList.fnArray || [];
    const argsArray = opList.argsArray || [];

    // Track simple CTM stack
    let ctm = [1, 0, 0, 1, 0, 0];
    const ctmStack = [];

    function multiplyMatrix(m1, m2) {
      return [
        m1[0] * m2[0] + m1[2] * m2[1],
        m1[1] * m2[0] + m1[3] * m2[1],
        m1[0] * m2[2] + m1[2] * m2[3],
        m1[1] * m2[2] + m1[3] * m2[3],
        m1[0] * m2[4] + m1[2] * m2[5] + m1[4],
        m1[1] * m2[4] + m1[3] * m2[5] + m1[5]
      ];
    }

    function applyCtm(m, x, y) {
      return {
        x: m[0] * x + m[2] * y + m[4],
        y: viewport.height - (m[1] * x + m[3] * y + m[5])
      };
    }

    for (let i = 0; i < fnArray.length; i++) {
      const fn = fnArray[i];
      const args = argsArray[i];
      if (fn === OPS.save) {
        ctmStack.push([...ctm]);
      } else if (fn === OPS.restore) {
        if (ctmStack.length > 0) ctm = ctmStack.pop();
      } else if (fn === OPS.transform && args && args.length >= 6) {
        ctm = multiplyMatrix(ctm, args);
      } else if (fn === OPS.rectangle && args && args.length >= 4) {
        const [rx, ry, rw, rh] = args;
        const p1 = applyCtm(ctm, rx, ry);
        const p2 = applyCtm(ctm, rx + rw, ry + rh);
        const w = Math.abs(p2.x - p1.x);
        const h = Math.abs(p2.y - p1.y);
        const cx = (p1.x + p2.x) / 2;
        const cy = (p1.y + p2.y) / 2;
        vectorRects.push({ cx, cy, w, h });
      } else if (fn === OPS.constructPath && args && args.length >= 2) {
        const ops = args[0] || [];
        const coords = args[1] || [];
        let ci = 0;
        let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
        let hasPts = false;

        for (let oi = 0; oi < ops.length; oi++) {
          const subOp = ops[oi];
          if (subOp === OPS.rectangle && ci + 3 < coords.length) {
            const rx = coords[ci], ry = coords[ci + 1], rw = coords[ci + 2], rh = coords[ci + 3];
            const p1 = applyCtm(ctm, rx, ry);
            const p2 = applyCtm(ctm, rx + rw, ry + rh);
            vectorRects.push({
              cx: (p1.x + p2.x) / 2,
              cy: (p1.y + p2.y) / 2,
              w: Math.abs(p2.x - p1.x),
              h: Math.abs(p2.y - p1.y)
            });
            ci += 4;
          } else if (subOp === OPS.moveTo && ci + 1 < coords.length) {
            // Flush previous subpath before starting a new subpath
            if (hasPts) {
              const w = maxX - minX;
              const h = maxY - minY;
              if (w > 4 && h > 4) {
                vectorRects.push({ cx: (minX + maxX) / 2, cy: (minY + maxY) / 2, w, h });
              }
            }
            const p = applyCtm(ctm, coords[ci], coords[ci + 1]);
            minX = p.x; maxX = p.x; minY = p.y; maxY = p.y;
            hasPts = true;
            ci += 2;
          } else if (subOp === OPS.lineTo && ci + 1 < coords.length) {
            const p = applyCtm(ctm, coords[ci], coords[ci + 1]);
            minX = Math.min(minX, p.x); maxX = Math.max(maxX, p.x);
            minY = Math.min(minY, p.y); maxY = Math.max(maxY, p.y);
            hasPts = true;
            ci += 2;
          } else if (subOp === OPS.curveTo && ci + 5 < coords.length) {
            for (let k = 0; k < 6; k += 2) {
              const p = applyCtm(ctm, coords[ci + k], coords[ci + k + 1]);
              minX = Math.min(minX, p.x); maxX = Math.max(maxX, p.x);
              minY = Math.min(minY, p.y); maxY = Math.max(maxY, p.y);
              hasPts = true;
            }
            ci += 6;
          } else if (subOp === OPS.curveTo2 || subOp === OPS.curveTo3) {
            ci += 4;
          }
        }
        if (hasPts) {
          const w = maxX - minX;
          const h = maxY - minY;
          if (w > 4 && h > 4) {
            vectorRects.push({ cx: (minX + maxX) / 2, cy: (minY + maxY) / 2, w, h });
          }
        }
      }
    }

    return {
      width: viewport.width,
      height: viewport.height,
      textItems,
      vectorRects
    };
  }

  /**
   * Chromatic seat-candidate detection (e.g., magenta/pink seat markings) using 8-connected components.
   * Separates colored seat symbols from grey/black row guide lines and architectural walls.
   */
  function detectChromaticSeatCandidates(canvas, config = {}) {
    const w = canvas.width;
    const h = canvas.height;
    const ctx = canvas.getContext('2d', { willReadFrequently: true });
    const imgData = ctx.getImageData(0, 0, w, h);
    const data = imgData.data;

    const step = Math.max(1, Math.floor(w / 900));
    const gw = Math.floor(w / step);
    const gh = Math.floor(h / step);
    const mask = new Uint8Array(gw * gh);
    let chromaticPixelCount = 0;

    for (let gy = 0; gy < gh; gy++) {
      for (let gx = 0; gx < gw; gx++) {
        const idx = (gy * step * w + gx * step) * 4;
        const r = data[idx];
        const g = data[idx + 1];
        const b = data[idx + 2];
        // Magenta / pink seat outline or fill
        if (r - g > 30 && b - g > 20 && r > 100) {
          mask[gy * gw + gx] = 1;
          chromaticPixelCount++;
        }
      }
    }

    const minArea = config.minArea || 12;
    const maxArea = config.maxArea || Math.max(400, Math.round(gw * gh * 0.008));
    const minDim = config.minDim || 7;
    const maxDim = config.maxDim || Math.min(60, Math.round(Math.max(w, h) * 0.08));
    const minAspect = config.minAspect || 0.42;
    const maxAspect = config.maxAspect || 2.35;
    const minFill = config.minFill || 0.12;

    const visited = new Uint8Array(gw * gh);
    const queue = new Int32Array(gw * gh);
    const candidates = [];
    const rejected = [];
    const rejectionReasons = {
      too_small: 0,
      too_large_or_line: 0,
      aspect_out_of_range: 0,
      low_fill_density: 0
    };
    let totalRawComponents = 0;

    for (let y = 0; y < gh; y++) {
      for (let x = 0; x < gw; x++) {
        const start = y * gw + x;
        if (mask[start] === 0 || visited[start]) continue;

        let head = 0;
        let tail = 0;
        queue[tail++] = start;
        visited[start] = 1;

        let minX = x, maxX = x, minY = y, maxY = y, area = 0;
        while (head < tail) {
          const curr = queue[head++];
          const cx = curr % gw;
          const cy = (curr / gw) | 0;
          area++;
          if (cx < minX) minX = cx;
          if (cx > maxX) maxX = cx;
          if (cy < minY) minY = cy;
          if (cy > maxY) maxY = cy;

          for (let dy = -1; dy <= 1; dy++) {
            const ny = cy + dy;
            if (ny < 0 || ny >= gh) continue;
            for (let dx = -1; dx <= 1; dx++) {
              if (dx === 0 && dy === 0) continue;
              const nx = cx + dx;
              if (nx < 0 || nx >= gw) continue;
              const n = ny * gw + nx;
              if (mask[n] === 1 && !visited[n]) {
                visited[n] = 1;
                queue[tail++] = n;
              }
            }
          }
        }

        totalRawComponents++;
        const bw = (maxX - minX + 1) * step;
        const bh = (maxY - minY + 1) * step;
        const aspect = bw / Math.max(1, bh);
        const fillDensity = area / Math.max(1, (maxX - minX + 1) * (maxY - minY + 1));
        const cxPx = ((minX + maxX) / 2) * step;
        const cyPx = ((minY + maxY) / 2) * step;

        let reason = null;
        if (area < minArea || bw < minDim || bh < minDim) {
          reason = 'too_small';
        } else if (area > maxArea || bw > maxDim || bh > maxDim) {
          reason = 'too_large_or_line';
        } else if (aspect < minAspect || aspect > maxAspect) {
          reason = 'aspect_out_of_range';
        } else if (fillDensity < minFill) {
          reason = 'low_fill_density';
        }

        if (reason) {
          rejectionReasons[reason]++;
          rejected.push({ cx: cxPx, cy: cyPx, w: bw, h: bh, area, aspect: Number(aspect.toFixed(2)), fillDensity: Number(fillDensity.toFixed(2)), reason });
        } else {
          candidates.push({
            cx: cxPx,
            cy: cyPx,
            w: bw,
            h: bh,
            area,
            aspect: Number(aspect.toFixed(2)),
            fillDensity: Number(fillDensity.toFixed(2)),
            channel: 'chromatic'
          });
        }
      }
    }

    return {
      width: w,
      height: h,
      step,
      chromaticPixelCount,
      candidates,
      rejected,
      diagnostics: {
        mode: 'chromatic',
        chromaticPixelCount,
        totalRawComponents,
        acceptedCount: candidates.length,
        rejectedCount: rejected.length,
        rejectionReasons
      }
    };
  }

  /**
   * Independent stage region detector.
   * Scans light enclosed regions bounded by dark architectural strokes above (or below) the seating area.
   */
  function detectStageRegionFromCanvas(canvas, seatCandidates = []) {
    const w = canvas.width;
    const h = canvas.height;
    const ctx = canvas.getContext('2d', { willReadFrequently: true });
    const data = ctx.getImageData(0, 0, w, h).data;

    const step = Math.max(1, Math.floor(w / 450));
    const gw = Math.floor(w / step);
    const gh = Math.floor(h / step);

    // Determine seating bounding box in grid coordinates
    let seatMinGy = gh;
    let seatMaxGy = 0;
    let seatCenterGx = gw / 2;
    if (seatCandidates.length > 0) {
      seatMinGy = Math.min(...seatCandidates.map((s) => s.cy / step));
      seatMaxGy = Math.max(...seatCandidates.map((s) => s.cy / step));
      seatCenterGx = seatCandidates.reduce((sum, s) => sum + s.cx / step, 0) / seatCandidates.length;
    }

    // Light interior pixels (lum >= 225) separated by dark architectural strokes (lum < 200)
    const lightMask = new Uint8Array(gw * gh);
    for (let gy = 0; gy < gh; gy++) {
      for (let gx = 0; gx < gw; gx++) {
        const idx = (gy * step * w + gx * step) * 4;
        const lum = 0.299 * data[idx] + 0.587 * data[idx + 1] + 0.114 * data[idx + 2];
        lightMask[gy * gw + gx] = lum >= 220 ? 1 : 0;
      }
    }

    const visited = new Uint8Array(gw * gh);
    const queue = new Int32Array(gw * gh);
    let bestStage = null;
    let bestScore = -Infinity;

    for (let y = 2; y < gh - 2; y++) {
      for (let x = 2; x < gw - 2; x++) {
        const start = y * gw + x;
        if (lightMask[start] === 0 || visited[start]) continue;

        let head = 0;
        let tail = 0;
        queue[tail++] = start;
        visited[start] = 1;

        let minX = x, maxX = x, minY = y, maxY = y, area = 0;
        let touchesBorder = false;
        while (head < tail) {
          const curr = queue[head++];
          const cx = curr % gw;
          const cy = (curr / gw) | 0;
          area++;
          if (cx <= 1 || cx >= gw - 2 || cy <= 1 || cy >= gh - 2) touchesBorder = true;
          if (cx < minX) minX = cx;
          if (cx > maxX) maxX = cx;
          if (cy < minY) minY = cy;
          if (cy > maxY) maxY = cy;

          const nbrs = [curr - 1, curr + 1, curr - gw, curr + gw];
          for (let ni = 0; ni < 4; ni++) {
            const n = nbrs[ni];
            if (n < 0 || n >= gw * gh) continue;
            const nx = n % gw;
            if (Math.abs(nx - cx) > 1) continue;
            if (lightMask[n] === 1 && !visited[n]) {
              visited[n] = 1;
              queue[tail++] = n;
            }
          }
        }

        if (touchesBorder) continue;
        const bw = (maxX - minX + 1) * step;
        const bh = (maxY - minY + 1) * step;
        const cxPx = ((minX + maxX) / 2) * step;
        const cyPx = ((minY + maxY) / 2) * step;
        const cyGrid = (minY + maxY) / 2;

        // Stage candidate: wide enclosed region above (or below) seats, 18%..82% width, 5%..32% height
        const validSize = bw >= w * 0.18 && bw <= w * 0.82 && bh >= h * 0.05 && bh <= h * 0.32;
        const outsideSeats = seatCandidates.length === 0 || cyGrid < seatMinGy - 2 || cyGrid > seatMaxGy + 2;
        if (!validSize || !outsideSeats) continue;

        const centerAlign = 1 - Math.min(1, Math.abs(cxPx / step - seatCenterGx) / (gw * 0.5));
        const fillRatio = area / Math.max(1, (maxX - minX + 1) * (maxY - minY + 1));
        const aboveBonus = cyGrid < seatMinGy ? 0.25 : 0;
        const score = centerAlign * 0.45 + fillRatio * 0.3 + aboveBonus + Math.min(0.25, bw / w);

        if (score > bestScore) {
          bestScore = score;
          bestStage = {
            cx: cxPx,
            cy: cyPx,
            w: bw,
            h: bh,
            isStageCandidate: true,
            detected: true,
            confidence: Number(Math.min(0.95, Math.max(0.45, score)).toFixed(2)),
            method: 'Enclosed Architectural Stage Region'
          };
        }
      }
    }

    return bestStage || { detected: false, confidence: 0, method: 'Not Detected' };
  }

  /**
   * Dual-path raster blob detection:
   * 1) Chromatic seat channel (for colored seat outlines like magenta/pink) + independent stage detection.
   * 2) Grayscale luminance fallback (for monochrome layouts without chromatic seat markings).
   */
  function detectBlobsFromCanvas(canvas) {
    const chromatic = detectChromaticSeatCandidates(canvas);
    // Important fallback rule: if meaningful chromatic seat marks exist, do not blindly fall back to grayscale.
    if (chromatic.chromaticPixelCount >= 80) {
      const stageRes = detectStageRegionFromCanvas(canvas, chromatic.candidates);
      const blobs = [...chromatic.candidates];
      if (stageRes.detected) blobs.push(stageRes);
      return {
        width: chromatic.width,
        height: chromatic.height,
        blobs,
        mode: 'chromatic',
        diagnostics: {
          ...chromatic.diagnostics,
          stage: stageRes
        }
      };
    }

    const w = canvas.width;
    const h = canvas.height;
    const ctx = canvas.getContext('2d', { willReadFrequently: true });
    const imgData = ctx.getImageData(0, 0, w, h);
    const data = imgData.data;

    // Downsample to max ~450px wide for fast connected-component analysis
    const step = Math.max(1, Math.floor(w / 450));
    const gw = Math.floor(w / step);
    const gh = Math.floor(h / step);
    const binary = new Uint8Array(gw * gh);

    // Sample border pixels to adaptively detect light vs dark background
    const borderSamples = [];
    for (let gx = 0; gx < gw; gx += Math.max(1, Math.floor(gw / 20))) {
      for (const gy of [0, gh - 1]) {
        const idx = (gy * step * w + gx * step) * 4;
        borderSamples.push(0.299 * data[idx] + 0.587 * data[idx + 1] + 0.114 * data[idx + 2]);
      }
    }
    borderSamples.sort((a, b) => a - b);
    const bgLum = borderSamples[Math.floor(borderSamples.length / 2)] || 255;
    const darkBg = bgLum < 128;

    for (let gy = 0; gy < gh; gy++) {
      for (let gx = 0; gx < gw; gx++) {
        const px = gx * step;
        const py = gy * step;
        const idx = (py * w + px) * 4;
        const lum = 0.299 * data[idx] + 0.587 * data[idx + 1] + 0.114 * data[idx + 2];
        binary[gy * gw + gx] = darkBg ? (lum > bgLum + 35 ? 1 : 0) : (lum < bgLum - 35 ? 1 : 0);
      }
    }

    const visited = new Uint8Array(gw * gh);
    const blobs = [];
    const queue = new Int32Array(gw * gh);
    let rejectedCount = 0;

    for (let y = 0; y < gh; y++) {
      for (let x = 0; x < gw; x++) {
        const start = y * gw + x;
        if (binary[start] === 0 || visited[start]) continue;

        let head = 0;
        let tail = 0;
        queue[tail++] = start;
        visited[start] = 1;

        let minX = x, maxX = x, minY = y, maxY = y, area = 0;
        while (head < tail) {
          const curr = queue[head++];
          const cx = curr % gw;
          const cy = (curr / gw) | 0;
          area++;
          if (cx < minX) minX = cx;
          if (cx > maxX) maxX = cx;
          if (cy < minY) minY = cy;
          if (cy > maxY) maxY = cy;

          const neighbors = [curr - 1, curr + 1, curr - gw, curr + gw];
          for (let ni = 0; ni < 4; ni++) {
            const n = neighbors[ni];
            if (n < 0 || n >= gw * gh) continue;
            const nx = n % gw;
            if (Math.abs(nx - cx) > 1) continue;
            if (binary[n] === 1 && !visited[n]) {
              visited[n] = 1;
              queue[tail++] = n;
            }
          }
        }

        const bw = (maxX - minX + 1) * step;
        const bh = (maxY - minY + 1) * step;
        const aspect = bw / Math.max(1, bh);

        if (area >= 6 && bw >= 6 && bw <= w * 0.08 && bh >= 6 && bh <= h * 0.08 && aspect >= 0.4 && aspect <= 2.4) {
          blobs.push({
            cx: ((minX + maxX) / 2) * step,
            cy: ((minY + maxY) / 2) * step,
            w: bw,
            h: bh,
            area
          });
        } else if (bw > w * 0.15 && bw < w * 0.85 && bh > h * 0.04 && bh < h * 0.25) {
          blobs.push({
            cx: ((minX + maxX) / 2) * step,
            cy: ((minY + maxY) / 2) * step,
            w: bw,
            h: bh,
            isStageCandidate: true
          });
        } else {
          rejectedCount++;
        }
      }
    }

    return {
      width: w,
      height: h,
      blobs,
      mode: 'grayscale',
      diagnostics: {
        mode: 'grayscale',
        chromaticPixelCount: chromatic.chromaticPixelCount,
        acceptedCount: blobs.filter((b) => !b.isStageCandidate).length,
        rejectedCount
      }
    };
  }

  /**
   * Classify text items into seat labels, row labels, section headers, and stage keywords.
   */
  function classifyTextItems(textItems) {
    const seatLabels = [];
    const sectionHeaders = [];
    const stageLabels = [];

    const seatPattern = /^([A-Z]{1,2}[-]?\d{1,3}|\d{1,3})$/i;
    const sectionKeywords = /(vip|platinum|premium|standard|balcony|floor|orchestra|section|zone|wing|booth|tier|block|hall)/i;
    const stageKeywords = /^(stage|screen|podium|main stage|performance area)$/i;

    textItems.forEach((item) => {
      const s = item.str.trim();
      if (stageKeywords.test(s) || /stage/i.test(s) && s.length < 20) {
        stageLabels.push(item);
      } else if (sectionKeywords.test(s) && s.length > 2) {
        sectionHeaders.push(item);
      } else if (seatPattern.test(s)) {
        seatLabels.push(item);
      }
    });

    return { seatLabels, sectionHeaders, stageLabels };
  }

  /**
   * Reconstruct normalized seating layout model from extracted PDF data.
   */
  async function analyzeAndReconstructPdf(pdfDoc, pageNumber, previewCanvas, onProgress) {
    const report = (msg) => {
      if (typeof onProgress === 'function') onProgress(msg);
    };

    report('Rendering PDF page for analysis...');
    const { page } = await renderPdfPageToCanvas(pdfDoc, pageNumber, previewCanvas, 1.6);

    report('Extracting vector geometry and text labels...');
    const vectorData = await extractVectorAndText(page);
    const { seatLabels, sectionHeaders, stageLabels } = classifyTextItems(vectorData.textItems);

    // Filter vector shapes into seat-sized shapes vs stage-sized shapes
    const seatShapes = vectorData.vectorRects.filter(
      (r) =>
        r.w >= 6 &&
        r.w <= vectorData.width * 0.08 &&
        r.h >= 6 &&
        r.h <= vectorData.height * 0.08 &&
        r.w / Math.max(1, r.h) >= 0.45 &&
        r.w / Math.max(1, r.h) <= 2.2
    );

    const stageShapes = vectorData.vectorRects.filter(
      (r) =>
        r.w >= vectorData.width * 0.16 &&
        r.w <= vectorData.width * 0.85 &&
        r.h >= vectorData.height * 0.04 &&
        r.h <= vectorData.height * 0.25
    );

    let rawSeats = [];
    let rawStage = null;
    let extractionMethod = 'Vector + Text';
    let sourceWidth = vectorData.width;
    let sourceHeight = vectorData.height;

    if (seatShapes.length >= 6 || seatLabels.length >= 6) {
      // Vector/Text path
      if (seatShapes.length >= 6) {
        // Deduplicate overlapping vector rects at same center
        const deduped = [];
        seatShapes.forEach((shape) => {
          const exists = deduped.some(
            (d) => Math.hypot(d.cx - shape.cx, d.cy - shape.cy) < Math.min(shape.w, shape.h) * 0.6
          );
          if (!exists) deduped.push(shape);
        });

        // Match text labels to nearest shape
        const usedLabels = new Set();
        rawSeats = deduped.map((shape, idx) => {
          let bestLabel = null;
          let bestDist = Math.max(shape.w, shape.h) * 1.4;
          seatLabels.forEach((lbl, li) => {
            if (usedLabels.has(li)) return;
            const d = Math.hypot(lbl.x - shape.cx, lbl.y - shape.cy);
            if (d < bestDist) {
              bestDist = d;
              bestLabel = { lbl, li };
            }
          });

          if (bestLabel) {
            usedLabels.add(bestLabel.li);
            return {
              x: shape.cx,
              y: shape.cy,
              label: bestLabel.lbl.str.trim(),
              source: 'detected',
              uncertain: false,
              note: 'Matched vector geometry & PDF text'
            };
          }
          return {
            x: shape.cx,
            y: shape.cy,
            label: '',
            source: 'uncertain',
            uncertain: true,
            note: 'Vector shape detected without matching seat label'
          };
        });
      } else {
        // Text-only seat labels
        extractionMethod = 'PDF Text Coordinates';
        rawSeats = seatLabels.map((lbl) => ({
          x: lbl.x,
          y: lbl.y,
          label: lbl.str.trim(),
          source: 'detected',
          uncertain: false,
          note: 'Extracted from PDF text coordinates'
        }));
      }

      if (stageLabels.length > 0) {
        const sl = stageLabels[0];
        const matchedRect = stageShapes.find(
          (r) => Math.abs(r.cx - sl.x) < r.w * 0.7 && Math.abs(r.cy - sl.y) < r.h * 0.8
        );
        rawStage = matchedRect
          ? { x: matchedRect.cx, y: matchedRect.cy, w: matchedRect.w, h: matchedRect.h, label: sl.str }
          : { x: sl.x, y: sl.y, w: sourceWidth * 0.36, h: sourceHeight * 0.08, label: sl.str };
      } else if (stageShapes.length > 0) {
        const sr = stageShapes[0];
        rawStage = { x: sr.cx, y: sr.cy, w: sr.w, h: sr.h, label: 'STAGE' };
      }
    } else {
      // Strategy B: Raster image analysis fallback
      report('Low vector count — running raster image blob analysis...');
      extractionMethod = 'Raster Image Analysis';
      const raster = detectBlobsFromCanvas(previewCanvas);
      sourceWidth = raster.width;
      sourceHeight = raster.height;

      const seatBlobs = raster.blobs.filter((b) => !b.isStageCandidate);
      const stageBlob = raster.blobs.find((b) => b.isStageCandidate);

      rawSeats = seatBlobs.map((b) => ({
        x: b.cx,
        y: b.cy,
        label: '',
        source: 'uncertain',
        uncertain: true,
        note: 'Detected from raster image blob (label needs review)'
      }));

      if (stageBlob) {
        rawStage = { x: stageBlob.cx, y: stageBlob.cy, w: stageBlob.w, h: stageBlob.h, label: 'STAGE' };
      }
    }

    report('Normalizing coordinates and grouping rows & sections...');

    // Compute bounding box for normalization
    const allX = rawSeats.map((s) => s.x);
    const allY = rawSeats.map((s) => s.y);
    if (rawStage) {
      allX.push(rawStage.x - rawStage.w / 2, rawStage.x + rawStage.w / 2);
      allY.push(rawStage.y - rawStage.h / 2, rawStage.y + rawStage.h / 2);
    }

    const minX = allX.length ? Math.min(...allX) : 0;
    const maxX = allX.length ? Math.max(...allX) : sourceWidth;
    const minY = allY.length ? Math.min(...allY) : 0;
    const maxY = allY.length ? Math.max(...allY) : sourceHeight;

    const spanX = Math.max(1, maxX - minX);
    const spanY = Math.max(1, maxY - minY);
    const scale = Math.min((SVG_WIDTH - MARGIN * 2) / spanX, (SVG_HEIGHT - MARGIN * 2) / spanY);
    const offsetX = (SVG_WIDTH - spanX * scale) / 2;
    const offsetY = (SVG_HEIGHT - spanY * scale) / 2;

    const normX = (x) => Math.round((x - minX) * scale + offsetX);
    const normY = (y) => Math.round((y - minY) * scale + offsetY);

    const stage = rawStage
      ? {
          x: normX(rawStage.x),
          y: normY(rawStage.y),
          width: Math.max(120, Math.min(480, Math.round(rawStage.w * scale))),
          height: Math.max(38, Math.min(110, Math.round(rawStage.h * scale))),
          rotation: 0,
          direction: 'south',
          label: rawStage.label || 'STAGE',
          detected: true
        }
      : {
          x: SVG_WIDTH / 2,
          y: 62,
          width: 280,
          height: 46,
          rotation: 0,
          direction: 'south',
          label: 'STAGE (Not Detected — Place Manually)',
          detected: false
        };

    // Normalize seats with immutable persistent uid, without inventing missing labels or arbitrary categories
    let seats = rawSeats.map((rs, idx) => {
      const nx = normX(rs.x);
      const ny = normY(rs.y);
      const parsed = parseSeatLabel(rs.label);
      const uid = `seat_uid_${Date.now().toString(36)}_${idx + 1}`;
      return {
        uid,
        id: rs.label || `seat_${idx + 1}`,
        seatNumber: parsed.seatNumber || '',
        row: parsed.row || '',
        section: '',
        x: nx,
        y: ny,
        width: 22,
        height: 20,
        rotation: 0,
        categoryId: '',
        category: '', // Organizer configures category & price explicitly
        price: 0,
        availability: 'Available',
        viewOverride: '',
        source: rs.source,
        uncertain: rs.uncertain,
        note: rs.note
      };
    });

    // Assign sections using nearest section header or spatial clustering
    const normHeaders = sectionHeaders.map((h) => ({
      name: h.str.trim(),
      x: normX(h.x),
      y: normY(h.y)
    }));

    assignSectionsAndRows(seats, normHeaders, stage);

    // Flag duplicate display IDs as uncertain
    const seenIds = new Set();
    seats.forEach((s) => {
      if (seenIds.has(s.id)) {
        s.uncertain = true;
        s.note = 'Duplicate seat label detected — please review';
      }
      seenIds.add(s.id);
    });

    const uncertainCount = seats.filter((s) => s.uncertain).length;
    const missingLabelCount = seats.filter((s) => !s.seatNumber).length;
    const detectedSections = [...new Set(seats.map((s) => s.section).filter(Boolean))];
    const extractedRows = [...new Set(seats.map((s) => s.row).filter(Boolean))];

    const sectionColors = {};
    const secPalette = ['#3b82f6', '#8b5cf6', '#10b981', '#f59e0b', '#ec4899', '#06b6d4'];
    detectedSections.forEach((secName, si) => {
      sectionColors[secName] = secPalette[si % secPalette.length];
    });

    return {
      seats,
      stage,
      categories: DEFAULT_CATEGORIES.map((c) => ({ ...c })),
      sectionColors,
      obstructions: [],
      confirmed: false,
      metadata: {
        extractionMethod,
        totalDetected: seats.length,
        confirmedCount: seats.length - uncertainCount,
        uncertainCount,
        missingLabelCount,
        detectedSections,
        extractedRows,
        stageDetected: Boolean(rawStage),
        layoutType: detectLayoutGeometryType(seats, stage),
        analyzedAt: new Date().toISOString()
      }
    };
  }

  function parseSeatLabel(label) {
    if (!label) return { row: '', seatNumber: '' };
    const m = label.match(/^([A-Z]{1,2})[-]?(\d{1,3})$/i);
    if (m) {
      return { row: m[1].toUpperCase(), seatNumber: m[2] };
    }
    if (/^\d{1,3}$/.test(label)) {
      return { row: '', seatNumber: label };
    }
    return { row: '', seatNumber: label };
  }

  /**
   * Group unrowed seats into curved, angled, or straight rows using geometry-driven local nearest-neighbor chaining.
   * Follows local slope & continuity without assuming a fixed polar origin or hardcoded row count.
   * Preserves original (x, y) coordinates and sets seat rotation from the local row tangent.
   */
  function groupCurvedRows(seats, stage, medianNN) {
    if (!seats || seats.length === 0) return { rowCount: 0, isCurved: false };

    // Compute median nearest-neighbor spacing if not provided
    if (!medianNN || medianNN <= 0) {
      const nn = seats.map((s, i) => {
        let minD = Infinity;
        for (let j = 0; j < seats.length; j++) {
          if (i === j) continue;
          const d = Math.hypot(s.x - seats[j].x, s.y - seats[j].y);
          if (d < minD) minD = d;
        }
        return minD === Infinity ? 25 : minD;
      }).sort((a, b) => a - b);
      medianNN = nn[Math.floor(nn.length / 2)] || 25;
    }

    const maxStep = Math.max(14, medianNN * 2.05);
    const minLateral = Math.max(4, medianNN * 0.35);

    // Order seeds top-to-bottom, left-to-right
    const indexed = seats.map((s, idx) => ({ seat: s, idx }));
    indexed.sort((a, b) => a.seat.y - b.seat.y || a.seat.x - b.seat.x);

    const visited = new Uint8Array(seats.length);
    let chains = [];

    function findNextNeighbor(chainArr, dir) {
      const curr = dir > 0 ? chainArr[chainArr.length - 1] : chainArr[0];
      // Estimate local unit tangent along the chain
      let tx = dir;
      let ty = 0;
      if (chainArr.length >= 2) {
        const ref = dir > 0
          ? chainArr[Math.max(0, chainArr.length - 3)]
          : chainArr[Math.min(chainArr.length - 1, 2)];
        const vx = curr.seat.x - ref.seat.x;
        const vy = curr.seat.y - ref.seat.y;
        const vLen = Math.hypot(vx, vy);
        if (vLen > 1) {
          tx = vx / vLen;
          ty = vy / vLen;
        }
      }

      let best = null;
      let bestCost = Infinity;

      for (let i = 0; i < indexed.length; i++) {
        const cand = indexed[i];
        if (visited[cand.idx]) continue;
        const dx = cand.seat.x - curr.seat.x;
        const dy = cand.seat.y - curr.seat.y;
        if (dx * dir < minLateral) continue;

        const dist = Math.hypot(dx, dy);
        if (dist > maxStep || dist < 1) continue;

        // Forward alignment with local tangent (prevents jumping across adjacent rows)
        const forward = (dx * tx + dy * ty) / dist;
        const minAlign = chainArr.length >= 2 ? 0.84 : 0.72;
        if (forward < minAlign) continue;

        const perpDist = Math.abs(dx * -ty + dy * tx);
        const cost = dist + perpDist * 1.4;
        if (cost < bestCost) {
          bestCost = cost;
          best = cand;
        }
      }
      return best;
    }

    for (let i = 0; i < indexed.length; i++) {
      const seed = indexed[i];
      if (visited[seed.idx]) continue;

      visited[seed.idx] = 1;
      const chain = [seed];

      // Grow rightward (+1) and leftward (-1)
      let nextR = findNextNeighbor(chain, 1);
      while (nextR) {
        visited[nextR.idx] = 1;
        chain.push(nextR);
        nextR = findNextNeighbor(chain, 1);
      }

      let nextL = findNextNeighbor(chain, -1);
      while (nextL) {
        visited[nextL.idx] = 1;
        chain.unshift(nextL);
        nextL = findNextNeighbor(chain, -1);
      }

      chains.push(chain);
    }

    // Merge split left/right wings if they lie on the same continuous curved/angled trajectory
    function getEndTangent(chain, atRightEnd) {
      if (chain.length < 2) return { tx: 1, ty: 0 };
      const p1 = atRightEnd ? chain[Math.max(0, chain.length - 4)].seat : chain[0].seat;
      const p2 = atRightEnd ? chain[chain.length - 1].seat : chain[Math.min(chain.length - 1, 3)].seat;
      const len = Math.hypot(p2.x - p1.x, p2.y - p1.y) || 1;
      return { tx: (p2.x - p1.x) / len, ty: (p2.y - p1.y) / len };
    }

    let merged = true;
    while (merged) {
      merged = false;
      for (let i = 0; i < chains.length && !merged; i++) {
        for (let j = 0; j < chains.length && !merged; j++) {
          if (i === j) continue;
          const leftChain = chains[i];
          const rightChain = chains[j];
          if (leftChain.length < 2 || rightChain.length < 2) continue;

          const endA = leftChain[leftChain.length - 1].seat;
          const startB = rightChain[0].seat;
          const gapDx = startB.x - endA.x;
          if (gapDx <= 0) continue; // Must not overlap in X

          const tA = getEndTangent(leftChain, true);
          const tB = getEndTangent(rightChain, false);
          const tangentsAgree = tA.tx * tB.tx + tA.ty * tB.ty >= 0.82;
          if (!tangentsAgree) continue;

          // Check symmetric extrapolation error across the gap using midpoint tangent
          const gapDy = startB.y - endA.y;
          const gapLength = Math.hypot(gapDx, gapDy);
          // Only bridge a short, locally plausible gap. Without this bound,
          // two unrelated seat blocks on the same tangent can merge across a wide aisle.
          const maxBridgeDistance = medianNN * 4.5;
          if (gapLength > maxBridgeDistance) continue;

          const avgTx = (tA.tx + tB.tx) / 2;
          const avgTy = (tA.ty + tB.ty) / 2;
          const avgLen = Math.hypot(avgTx, avgTy) || 1;
          const ux = avgTx / avgLen;
          const uy = avgTy / avgLen;
          const perpErr = Math.abs(gapDx * -uy + gapDy * ux);

          if (perpErr <= medianNN * 0.95) {
            chains[i] = [...leftChain, ...rightChain];
            chains.splice(j, 1);
            merged = true;
          }
        }
      }
    }

    // Sort rows top-to-bottom by their mean Y
    chains.sort((a, b) => {
      const meanYa = a.reduce((s, p) => s + p.seat.y, 0) / a.length;
      const meanYb = b.reduce((s, p) => s + p.seat.y, 0) / b.length;
      return meanYa - meanYb;
    });

    let curvedRowCount = 0;
    chains.forEach((rowItems, ri) => {
      rowItems.sort((a, b) => a.seat.x - b.seat.x);
      const ys = rowItems.map((p) => p.seat.y);
      const ySpan = ys.length >= 5 ? Math.max(...ys) - Math.min(...ys) : 0;
      const isRowCurved = ySpan > 10;
      if (isRowCurved) curvedRowCount++;

      rowItems.forEach((p, idx) => {
        if (!p.seat.row) {
          p.seat.row = `R${ri + 1}`;
          if (p.seat.source === 'detected') p.seat.source = 'inferred';
        }
        // Local row tangent rotation from immediate neighbors
        if (rowItems.length >= 2) {
          const leftPt = rowItems[Math.max(0, idx - 1)].seat;
          const rightPt = rowItems[Math.min(rowItems.length - 1, idx + 1)].seat;
          const dx = rightPt.x - leftPt.x;
          const dy = rightPt.y - leftPt.y;
          if (Math.hypot(dx, dy) > 1) {
            p.seat.rotation = Math.round(Math.atan2(dy, dx) * (180 / Math.PI));
          }
        }
      });
    });

    return { rowCount: chains.length, isCurved: curvedRowCount >= 2 };
  }

  function assignSectionsAndRows(seats, normHeaders, stage) {
    if (seats.length === 0) return;

    // Adaptive spatial clustering based on median nearest-neighbor distance
    const nnDists = seats.map((s, i) => {
      let minD = Infinity;
      for (let j = 0; j < seats.length; j++) {
        if (i === j) continue;
        const d = Math.hypot(s.x - seats[j].x, s.y - seats[j].y);
        if (d < minD) minD = d;
      }
      return minD === Infinity ? 40 : minD;
    }).sort((a, b) => a - b);
    const medianNN = nnDists[Math.floor(nnDists.length / 2)] || 40;
    const eps = Math.max(32, Math.min(95, medianNN * 2.2));

    const visited = new Set();
    const clusters = [];
    seats.forEach((s, idx) => {
      if (visited.has(idx)) return;
      const queue = [idx];
      visited.add(idx);
      const members = [];
      while (queue.length > 0) {
        const curr = queue.shift();
        members.push(seats[curr]);
        for (let j = 0; j < seats.length; j++) {
          if (!visited.has(j)) {
            const d = Math.hypot(seats[curr].x - seats[j].x, seats[curr].y - seats[j].y);
            if (d <= eps) {
              visited.add(j);
              queue.push(j);
            }
          }
        }
      }
      clusters.push(members);
    });

    if (normHeaders.length > 0) {
      clusters.forEach((members, ci) => {
        const cx = members.reduce((sum, m) => sum + m.x, 0) / members.length;
        const cy = members.reduce((sum, m) => sum + m.y, 0) / members.length;
        let best = normHeaders[0];
        let bestD = Infinity;
        normHeaders.forEach((h) => {
          const d = Math.hypot(h.x - cx, h.y - cy);
          if (d < bestD) {
            bestD = d;
            best = h;
          }
        });
        const secName = bestD < 260 ? best.name : `Section ${ci + 1}`;
        members.forEach((m) => {
          m.section = secName;
        });
      });
    } else {
      clusters.forEach((members, ci) => {
        const secName = `Section ${ci + 1}`;
        members.forEach((m) => {
          m.section = secName;
        });
      });
    }

    // Group unrowed seats into curved or straight rows relative to stage geometry
    const unrowed = seats.filter((s) => !s.row);
    if (unrowed.length > 0) {
      groupCurvedRows(unrowed, stage, medianNN);
    }
  }

  function detectLayoutGeometryType(seats, stage) {
    if (seats.length < 6) return 'Sparse / Custom';
    // Check variance of radial distances vs Y-bands
    const dists = seats.map((s) => Math.hypot(s.x - stage.x, s.y - stage.y));
    const uniqueSecs = new Set(seats.map((s) => s.section)).size;
    // Check if rows curve (X-center vs Y deviation)
    const rowGroups = {};
    seats.forEach((s) => {
      const r = s.row || 'R1';
      if (!rowGroups[r]) rowGroups[r] = [];
      rowGroups[r].push(s);
    });
    let curvedRows = 0;
    Object.values(rowGroups).forEach((grp) => {
      if (grp.length >= 5) {
        const ys = grp.map((g) => g.y);
        const ySpan = Math.max(...ys) - Math.min(...ys);
        if (ySpan > 16) curvedRows++;
      }
    });
    if (curvedRows >= 2) return 'Curved / Radial';
    if (uniqueSecs >= 3 && dists.length > 0) return 'Multi-Section / Arena';
    return 'Rectangular / Straight';
  }

  /**
   * Segment-to-point distance helper for sightline obstruction checks.
   */
  function pointToSegmentDist(px, py, x1, y1, x2, y2) {
    const dx = x2 - x1;
    const dy = y2 - y1;
    const lenSq = dx * dx + dy * dy;
    if (lenSq === 0) return Math.hypot(px - x1, py - y1);
    let t = ((px - x1) * dx + (py - y1) * dy) / lenSq;
    t = Math.max(0, Math.min(1, t));
    return Math.hypot(px - (x1 + t * dx), py - (y1 + t * dy));
  }

  /**
   * Rule-based 4-Tier View Classification (2D estimated sightline model).
   * Evaluates horizontal viewing angle, normalized distance, stage orientation, and configured obstructions.
   */
  function computeViewClassifications(seats, stage, obstructions = []) {
    if (!seats || seats.length === 0) {
      return { bestIds: new Set(), scores: new Map(), counts: {}, summary: '' };
    }

    const rad = ((stage.rotation || 0) + 90) * (Math.PI / 180);
    const faceX = Math.cos(rad);
    const faceY = Math.sin(rad);

    const dists = seats.map((s) => Math.hypot(s.x - stage.x, s.y - stage.y));
    const maxDist = Math.max(1, ...dists);

    const counts = {
      'Excellent View': 0,
      'Very Good View': 0,
      'Good View': 0,
      'Restricted View': 0
    };

    const scores = new Map();
    const bestIds = new Set();

    seats.forEach((s, idx) => {
      const dx = s.x - stage.x;
      const dy = s.y - stage.y;
      const dist = dists[idx] || 1;
      const ux = dx / dist;
      const uy = dy / dist;

      const dot = ux * faceX + uy * faceY;
      const angleDeg = Math.round(Math.acos(Math.max(-1, Math.min(1, dot))) * (180 / Math.PI));
      const normDist = dist / maxDist;

      // Check configured sightline obstructions between seat and stage center
      let blockedByObstruction = false;
      if (Array.isArray(obstructions) && obstructions.length > 0) {
        for (let oi = 0; oi < obstructions.length; oi++) {
          const ob = obstructions[oi];
          const dObs = pointToSegmentDist(ob.x, ob.y, s.x, s.y, stage.x, stage.y);
          if (dObs <= (ob.radius || 18)) {
            blockedByObstruction = true;
            break;
          }
        }
      }

      let viewClass = 'Good View';
      let reason = '';

      if (s.viewOverride && VIEW_CLASSES.includes(s.viewOverride)) {
        viewClass = s.viewOverride;
        reason = 'Manually set by organizer';
      } else if (blockedByObstruction || angleDeg > 70) {
        viewClass = 'Restricted View';
        reason = blockedByObstruction
          ? 'Sightline crosses configured obstruction'
          : `Steep horizontal angle (${angleDeg}° off stage axis)`;
      } else if (angleDeg <= 28 && normDist >= 0.18 && normDist <= 0.56) {
        viewClass = 'Excellent View';
        reason = `Center-front cone (${angleDeg}° angle, optimal mid-front distance)`;
      } else if (angleDeg <= 48 && normDist <= 0.78) {
        viewClass = 'Very Good View';
        reason = `Clear forward angle (${angleDeg}°) and balanced distance`;
      } else {
        viewClass = 'Good View';
        reason = `Side/rear angle (${angleDeg}°, ${Math.round(normDist * 100)}% depth)`;
      }

      counts[viewClass] = (counts[viewClass] || 0) + 1;
      if (viewClass === 'Excellent View' && s.availability === 'Available') {
        bestIds.add(s.uid || s.id);
      }

      scores.set(s.uid || s.id, {
        uid: s.uid || s.id,
        id: s.id,
        viewClass,
        angleDeg,
        normDist,
        reason,
        available: s.availability === 'Available'
      });
    });

    const summary = `Estimated 2D View Breakdown — Excellent: ${counts['Excellent View']}, Very Good: ${counts['Very Good View']}, Good: ${counts['Good View']}, Restricted: ${counts['Restricted View']}. Note: 2D geometric approximation (no 3D elevation data unless obstructions are configured).`;

    return { bestIds, scores, counts, summary };
  }

  function computeBestViewSeats(seats, stage, obstructions = []) {
    return computeViewClassifications(seats, stage, obstructions);
  }

  /**
   * Reconstruct normalized seating layout from an uploaded or pasted image canvas (PNG/JPG/WEBP).
   */
  async function analyzeAndReconstructImage(sourceCanvas, fileName, onProgress) {
    const report = (msg) => {
      if (typeof onProgress === 'function') onProgress(msg);
    };

    report('Analyzing image for seating blocks and stage geometry...');
    const raster = detectBlobsFromCanvas(sourceCanvas);
    const sourceWidth = Math.max(1, raster.width);
    const sourceHeight = Math.max(1, raster.height);

    const seatBlobs = raster.blobs.filter((b) => !b.isStageCandidate);
    const stageBlob = raster.blobs.find((b) => b.isStageCandidate);

    const allX = seatBlobs.map((b) => b.cx);
    const allY = seatBlobs.map((b) => b.cy);
    if (stageBlob) {
      allX.push(stageBlob.cx - stageBlob.w / 2, stageBlob.cx + stageBlob.w / 2);
      allY.push(stageBlob.cy - stageBlob.h / 2, stageBlob.cy + stageBlob.h / 2);
    }

    const minX = allX.length ? Math.min(...allX) : 0;
    const maxX = allX.length ? Math.max(...allX) : sourceWidth;
    const minY = allY.length ? Math.min(...allY) : 0;
    const maxY = allY.length ? Math.max(...allY) : sourceHeight;
    const spanX = Math.max(1, maxX - minX);
    const spanY = Math.max(1, maxY - minY);
    const scale = Math.min((SVG_WIDTH - MARGIN * 2) / spanX, (SVG_HEIGHT - MARGIN * 2) / spanY);
    const offsetX = (SVG_WIDTH - spanX * scale) / 2;
    const offsetY = (SVG_HEIGHT - spanY * scale) / 2;

    const normX = (x) => Math.round((x - minX) * scale + offsetX);
    const normY = (y) => Math.round((y - minY) * scale + offsetY);

    const stage = stageBlob
      ? {
          x: normX(stageBlob.cx),
          y: normY(stageBlob.cy),
          width: Math.max(120, Math.min(480, Math.round(stageBlob.w * scale))),
          height: Math.max(38, Math.min(110, Math.round(stageBlob.h * scale))),
          rotation: 0,
          direction: 'south',
          label: 'STAGE',
          detected: true,
          confidence: stageBlob.confidence || 0.7
        }
      : {
          x: SVG_WIDTH / 2,
          y: 62,
          width: 280,
          height: 46,
          rotation: 0,
          direction: 'south',
          label: 'STAGE (Not Detected — Confirm or Move)',
          detected: false,
          confidence: 0
        };

    // Estimate non-overlapping polygon dimensions from normalized nearest-neighbor spacing
    const normPts = seatBlobs.map((b) => ({ x: normX(b.cx), y: normY(b.cy) }));
    const nnDists = normPts.map((p, i) => {
      let minD = Infinity;
      for (let j = 0; j < normPts.length; j++) {
        if (i === j) continue;
        const d = Math.hypot(p.x - normPts[j].x, p.y - normPts[j].y);
        if (d < minD) minD = d;
      }
      return minD === Infinity ? 30 : minD;
    }).sort((a, b) => a - b);
    const medianNN = nnDists[Math.floor(nnDists.length / 2)] || 30;
    const seatW = Math.max(10, Math.min(22, Math.floor(medianNN * 0.74)));
    const seatH = Math.max(9, Math.min(20, Math.floor(medianNN * 0.68)));

    const seats = seatBlobs.map((b, idx) => ({
      uid: `seat_uid_img_${Date.now().toString(36)}_${idx + 1}`,
      id: `seat_${idx + 1}`,
      seatNumber: '',
      row: '',
      section: '',
      x: normPts[idx].x,
      y: normPts[idx].y,
      width: seatW,
      height: seatH,
      rotation: 0,
      categoryId: '',
      category: '',
      price: 0,
      availability: 'Available',
      viewOverride: '',
      source: 'uncertain',
      uncertain: true,
      note: 'Detected from image shape — verify label & section'
    }));

    report('Grouping seating blocks and curved rows...');
    assignSectionsAndRows(seats, [], stage);

    const detectedSections = [...new Set(seats.map((s) => s.section).filter(Boolean))];
    const extractedRows = [...new Set(seats.map((s) => s.row).filter(Boolean))];
    const secPalette = ['#3b82f6', '#8b5cf6', '#10b981', '#f59e0b', '#ec4899', '#06b6d4'];
    const sectionColors = {};
    detectedSections.forEach((secName, si) => {
      sectionColors[secName] = secPalette[si % secPalette.length];
    });

    return {
      seats,
      stage,
      categories: DEFAULT_CATEGORIES.map((c) => ({ ...c })),
      sectionColors,
      obstructions: [],
      confirmed: false,
      metadata: {
        venueName: fileName || 'Image Layout',
        extractionMethod: raster.mode === 'chromatic' ? 'Chromatic Image Analysis' : 'Image / Screenshot Analysis',
        totalDetected: seats.length,
        confirmedCount: 0,
        uncertainCount: seats.length,
        missingLabelCount: seats.length,
        detectedSections,
        extractedRows,
        stageDetected: Boolean(stageBlob),
        diagnostics: raster.diagnostics || null,
        layoutType: detectLayoutGeometryType(seats, stage),
        analyzedAt: new Date().toISOString()
      }
    };
  }

  /**
   * 2D Separating Axis Theorem (SAT) polygon intersection helpers for geometry validation.
   */
  function transformPoints(localPts, cx, cy, rotDeg) {
    const rad = (rotDeg || 0) * (Math.PI / 180);
    const cos = Math.cos(rad);
    const sin = Math.sin(rad);
    return localPts.map(([lx, ly]) => ({
      x: cx + lx * cos - ly * sin,
      y: cy + lx * sin + ly * cos
    }));
  }

  function getRotatedSeatPolygon(seat) {
    const hw = (seat.width || 22) / 2;
    const hh = (seat.height || 20) / 2;
    const topW = hw * 0.84;
    return transformPoints(
      [[-topW, -hh], [topW, -hh], [hw, hh], [-hw, hh]],
      seat.x,
      seat.y,
      seat.rotation || 0
    );
  }

  function getRotatedStagePolygon(stage) {
    const hw = (stage.width || 280) / 2;
    const hh = (stage.height || 46) / 2;
    return transformPoints(
      [[-hw, -hh], [hw, -hh], [hw, hh], [-hw, hh]],
      stage.x,
      stage.y,
      stage.rotation || 0
    );
  }

  function polygonsIntersect(polyA, polyB) {
    const polys = [polyA, polyB];
    for (let p = 0; p < polys.length; p++) {
      const poly = polys[p];
      for (let i = 0; i < poly.length; i++) {
        const p1 = poly[i];
        const p2 = poly[(i + 1) % poly.length];
        const nx = -(p2.y - p1.y);
        const ny = p2.x - p1.x;

        let minA = Infinity, maxA = -Infinity;
        for (let a = 0; a < polyA.length; a++) {
          const proj = nx * polyA[a].x + ny * polyA[a].y;
          if (proj < minA) minA = proj;
          if (proj > maxA) maxA = proj;
        }

        let minB = Infinity, maxB = -Infinity;
        for (let b = 0; b < polyB.length; b++) {
          const proj = nx * polyB[b].x + ny * polyB[b].y;
          if (proj < minB) minB = proj;
          if (proj > maxB) maxB = proj;
        }

        if (maxA <= minB + 0.5 || maxB <= minA + 0.5) {
          return false;
        }
      }
    }
    return true;
  }

  /**
   * Detailed geometry, identity, and label validation using actual rotated polygons.
   */
  function validateLayoutDetailed(seats, stage, categories = DEFAULT_CATEGORIES) {
    const blockingErrors = [];
    const warnings = [];
    const idCounts = {};
    const validCatNames = new Set((categories || []).map((c) => c.name));
    let missingNumbers = 0;
    let missingSections = 0;
    let missingCategories = 0;
    let outOfBounds = 0;
    let uncertain = 0;

    if (!seats || seats.length === 0) {
      blockingErrors.push('Layout contains 0 seats. Add seats or re-analyze the source layout.');
      return { blockingErrors, warnings, hasBlockingConflicts: true };
    }

    const seatPolys = seats.map((s) => getRotatedSeatPolygon(s));
    const stagePoly = stage ? getRotatedStagePolygon(stage) : null;
    const seatCollisions = [];
    const stageCollisions = [];

    seats.forEach((s, i) => {
      const labelKey = `${s.section || ''}::${s.id}`;
      idCounts[labelKey] = (idCounts[labelKey] || 0) + 1;
      if (!s.seatNumber) missingNumbers++;
      if (!s.section) missingSections++;
      if (!s.category || !validCatNames.has(s.category)) missingCategories++;
      if (s.uncertain) uncertain++;
      if (s.x < 12 || s.x > SVG_WIDTH - 12 || s.y < 12 || s.y > SVG_HEIGHT - 12) outOfBounds++;

      if (stagePoly && polygonsIntersect(seatPolys[i], stagePoly)) {
        stageCollisions.push(s.id);
      }

      for (let j = i + 1; j < seats.length; j++) {
        // Quick AABB pre-check before SAT
        if (Math.abs(s.x - seats[j].x) < 48 && Math.abs(s.y - seats[j].y) < 48) {
          if (polygonsIntersect(seatPolys[i], seatPolys[j])) {
            seatCollisions.push(`${s.id}↔${seats[j].id}`);
          }
        }
      }
    });

    const dupIds = Object.entries(idCounts)
      .filter(([, count]) => count > 1)
      .map(([k]) => k.split('::')[1]);

    if (seatCollisions.length > 0) {
      blockingErrors.push(
        `Seat polygon intersection (${seatCollisions.length}): ${seatCollisions.slice(0, 5).join(', ')}${seatCollisions.length > 5 ? '...' : ''}`
      );
    }
    if (stageCollisions.length > 0) {
      blockingErrors.push(
        `Stage overlaps ${stageCollisions.length} seat(s): ${stageCollisions.slice(0, 5).join(', ')}${stageCollisions.length > 5 ? '...' : ''}`
      );
    }
    if (dupIds.length > 0) {
      blockingErrors.push(`Duplicate seat identifiers: ${dupIds.slice(0, 6).join(', ')}${dupIds.length > 6 ? '...' : ''}`);
    }
    if (stage && stage.detected === false && !stage.confirmedByUser) {
      warnings.push('Stage position was not confidently detected — confirm or drag the stage to its actual position.');
    }
    if (missingNumbers > 0) warnings.push(`${missingNumbers} seat(s) missing or unreadable seat numbers.`);
    if (missingSections > 0) warnings.push(`${missingSections} seat(s) missing section assignment.`);
    if (missingCategories > 0) warnings.push(`${missingCategories} seat(s) have unassigned ticket categories.`);
    if (outOfBounds > 0) warnings.push(`${outOfBounds} seat(s) outside venue boundary.`);
    if (uncertain > 0) warnings.push(`${uncertain} uncertain detection(s) flagged for review.`);

    return {
      blockingErrors,
      warnings,
      hasBlockingConflicts: blockingErrors.length > 0
    };
  }

  /**
   * Compute Seat Intelligence (Best Seat & Premium Seat recommendations + Section-level breakdown).
   * Driven strictly by the actual recognized layout — no dummy data.
   */
  function computeSeatIntelligence(layout) {
    if (!layout || !Array.isArray(layout.seats) || layout.seats.length === 0) {
      return { sections: [], bestTotal: 0, premiumSuggestedTotal: 0, summary: 'No recognized seating layout loaded.' };
    }

    const viewRes = computeViewClassifications(layout.seats, layout.stage, layout.obstructions || []);
    const secMap = new Map();

    layout.seats.forEach((s) => {
      const secName = s.section || 'Unassigned';
      if (!secMap.has(secName)) {
        secMap.set(secName, []);
      }
      secMap.get(secName).push(s);
    });

    let bestTotal = 0;
    let premiumSuggestedTotal = 0;
    const sections = [];

    secMap.forEach((secSeats, secName) => {
      const availableSeats = secSeats.filter((s) => s.availability === 'Available');
      const bestSeats = [];
      const premiumSuggested = [];
      const catCounts = {};
      let uncertainCount = 0;
      let unassignedCount = 0;

      secSeats.forEach((s) => {
        const key = s.uid || s.id;
        const vInfo = viewRes.scores.get(key);
        if (s.uncertain) uncertainCount++;
        if (!s.category) unassignedCount++;
        const catKey = s.category || 'Unassigned';
        if (!catCounts[catKey]) catCounts[catKey] = { count: 0, price: Number(s.price) || 0 };
        catCounts[catKey].count++;

        if (vInfo) {
          if (
            (vInfo.viewClass === 'Excellent View' || vInfo.viewClass === 'Very Good View') &&
            s.availability === 'Available'
          ) {
            bestSeats.push({ id: s.id, row: s.row, viewClass: vInfo.viewClass, reason: vInfo.reason, angleDeg: vInfo.angleDeg });
          }
          // Reasonable Premium suggestion: forward cone (<= 38 deg) and close/mid-front (<= 58% depth)
          if (vInfo.angleDeg <= 38 && vInfo.normDist <= 0.58 && vInfo.viewClass !== 'Restricted View') {
            premiumSuggested.push({ uid: key, id: s.id, row: s.row, angleDeg: vInfo.angleDeg });
          }
        }
      });

      bestTotal += bestSeats.length;
      premiumSuggestedTotal += premiumSuggested.length;

      sections.push({
        sectionName: secName,
        totalSeats: secSeats.length,
        availableSeats: availableSeats.length,
        bestSeats,
        premiumSuggested,
        uncertainCount,
        unassignedCount,
        catCounts
      });
    });

    return {
      sections,
      bestTotal,
      premiumSuggestedTotal,
      summary: viewRes.summary
    };
  }

  /**
   * Backwards-compatible flat validation warnings list.
   */
  function validateLayout(seats, stage, categories = DEFAULT_CATEGORIES) {
    const detailed = validateLayoutDetailed(seats, stage, categories);
    return [...detailed.blockingErrors, ...detailed.warnings];
  }

  /**
   * Build an SVG path string for a rounded-corner trapezoidal theatre seat polygon.
   */
  function buildTheatreSeatPath(w, h) {
    const hw = w / 2;
    const hh = h / 2;
    const topW = hw * 0.84;
    const r = 3;
    // Trapezoidal seat cushion + rounded corners
    return [
      `M ${-topW + r} ${-hh}`,
      `L ${topW - r} ${-hh}`,
      `Q ${topW} ${-hh} ${topW} ${-hh + r}`,
      `L ${hw} ${hh - r}`,
      `Q ${hw} ${hh} ${hw - r} ${hh}`,
      `L ${-hw + r} ${hh}`,
      `Q ${-hw} ${hh} ${-hw} ${hh - r}`,
      `L ${-topW} ${-hh + r}`,
      `Q ${-topW} ${-hh} ${-topW + r} ${-hh} Z`
    ].join(' ');
  }

  /**
   * Render independent interactive theatre SVG seating map (no PDF background!).
   */
  function renderReconstructedSvg(svgElement, layout, options = {}) {
    const {
      selectedIds = new Set(),
      viewScores = new Map(),
      showSeatNumbers = true,
      showCategories = true,
      showBestView = false,
      showSectionBounds = true,
      showGrid = true,
      viewport = { x: 0, y: 0, w: SVG_WIDTH, h: SVG_HEIGHT }
    } = options;

    if (!svgElement || !layout) return;

    const ns = 'http://www.w3.org/2000/svg';
    svgElement.setAttribute('viewBox', `${viewport.x} ${viewport.y} ${viewport.w} ${viewport.h}`);
    svgElement.innerHTML = '';

    // Background & subtle architectural grid
    const bg = document.createElementNS(ns, 'rect');
    bg.setAttribute('x', '-500');
    bg.setAttribute('y', '-500');
    bg.setAttribute('width', SVG_WIDTH + 1000);
    bg.setAttribute('height', SVG_HEIGHT + 1000);
    bg.setAttribute('fill', '#f8fafc');
    svgElement.appendChild(bg);

    if (showGrid) {
      const gridGroup = document.createElementNS(ns, 'g');
      gridGroup.setAttribute('stroke', '#e2e8f0');
      gridGroup.setAttribute('stroke-width', '0.6');
      for (let gx = 0; gx <= SVG_WIDTH; gx += 50) {
        const line = document.createElementNS(ns, 'line');
        line.setAttribute('x1', gx); line.setAttribute('y1', 0);
        line.setAttribute('x2', gx); line.setAttribute('y2', SVG_HEIGHT);
        gridGroup.appendChild(line);
      }
      for (let gy = 0; gy <= SVG_HEIGHT; gy += 50) {
        const line = document.createElementNS(ns, 'line');
        line.setAttribute('x1', 0); line.setAttribute('y1', gy);
        line.setAttribute('x2', SVG_WIDTH); line.setAttribute('y2', gy);
        gridGroup.appendChild(line);
      }
      svgElement.appendChild(gridGroup);
    }

    // Section boundaries & labels
    const secBounds = {};
    layout.seats.forEach((s) => {
      if (!s.section) return;
      if (!secBounds[s.section]) {
        secBounds[s.section] = {
          minX: Infinity, maxX: -Infinity, minY: Infinity, maxY: -Infinity, sumX: 0, count: 0
        };
      }
      const b = secBounds[s.section];
      b.minX = Math.min(b.minX, s.x - 18);
      b.maxX = Math.max(b.maxX, s.x + 18);
      b.minY = Math.min(b.minY, s.y - 18);
      b.maxY = Math.max(b.maxY, s.y + 18);
      b.sumX += s.x;
      b.count++;
    });

    const secColorsMap = layout.sectionColors || {};
    Object.entries(secBounds).forEach(([secName, b]) => {
      const secColor = secColorsMap[secName] || '#64748b';
      if (showSectionBounds) {
        const box = document.createElementNS(ns, 'rect');
        box.setAttribute('x', b.minX - 6);
        box.setAttribute('y', b.minY - 12);
        box.setAttribute('width', Math.max(40, b.maxX - b.minX + 12));
        box.setAttribute('height', Math.max(40, b.maxY - b.minY + 18));
        box.setAttribute('rx', '12');
        box.setAttribute('fill', secColor);
        box.setAttribute('fill-opacity', '0.04');
        box.setAttribute('stroke', secColor);
        box.setAttribute('stroke-opacity', '0.35');
        box.setAttribute('stroke-width', '1.4');
        box.setAttribute('stroke-dasharray', '5 3');
        svgElement.appendChild(box);
      }

      const txt = document.createElementNS(ns, 'text');
      txt.setAttribute('x', Math.round((b.minX + b.maxX) / 2));
      txt.setAttribute('y', Math.max(16, b.minY - 16));
      txt.setAttribute('text-anchor', 'middle');
      txt.setAttribute('fill', secColor);
      txt.setAttribute('font-size', '11');
      txt.setAttribute('font-weight', '700');
      txt.setAttribute('letter-spacing', '0.06em');
      txt.textContent = secName.toUpperCase();
      svgElement.appendChild(txt);
    });

    // Row labels (leftmost seat of each section+row)
    const rowAnchors = {};
    layout.seats.forEach((s) => {
      if (!s.row) return;
      const key = `${s.section}::${s.row}`;
      if (!rowAnchors[key] || s.x < rowAnchors[key].x) {
        rowAnchors[key] = { x: s.x, y: s.y, row: s.row };
      }
    });
    Object.values(rowAnchors).forEach((ra) => {
      const rTxt = document.createElementNS(ns, 'text');
      rTxt.setAttribute('x', ra.x - 19);
      rTxt.setAttribute('y', ra.y + 3);
      rTxt.setAttribute('text-anchor', 'end');
      rTxt.setAttribute('fill', '#64748b');
      rTxt.setAttribute('font-size', '9.5');
      rTxt.setAttribute('font-weight', '700');
      rTxt.textContent = ra.row;
      svgElement.appendChild(rTxt);
    });

    // Theatre Stage (with apron & front-facing direction indicator)
    const st = layout.stage;
    const stageGroup = document.createElementNS(ns, 'g');
    stageGroup.setAttribute('class', 'svg-stage-group');
    stageGroup.setAttribute('transform', `translate(${st.x}, ${st.y}) rotate(${st.rotation || 0})`);
    stageGroup.style.cursor = 'grab';

    const stageRect = document.createElementNS(ns, 'rect');
    stageRect.setAttribute('x', -st.width / 2);
    stageRect.setAttribute('y', -st.height / 2);
    stageRect.setAttribute('width', st.width);
    stageRect.setAttribute('height', st.height);
    stageRect.setAttribute('rx', '10');
    stageRect.setAttribute('fill', '#0f172a');
    stageRect.setAttribute('stroke', '#3b82f6');
    stageRect.setAttribute('stroke-width', '2.2');
    stageGroup.appendChild(stageRect);

    // Subtle stage apron curve
    const apron = document.createElementNS(ns, 'path');
    const aw = st.width * 0.42;
    const ayTop = st.height / 2 - 1;
    apron.setAttribute('d', `M ${-aw} ${ayTop} Q 0 ${ayTop + 14} ${aw} ${ayTop} Z`);
    apron.setAttribute('fill', '#1e293b');
    apron.setAttribute('stroke', '#3b82f6');
    apron.setAttribute('stroke-width', '1.4');
    stageGroup.appendChild(apron);

    // Front-facing direction indicator
    const arrow = document.createElementNS(ns, 'polygon');
    const ay = st.height / 2 + 12;
    arrow.setAttribute('points', `-7,${ay} 7,${ay} 0,${ay + 8}`);
    arrow.setAttribute('fill', '#3b82f6');
    stageGroup.appendChild(arrow);

    const stageText = document.createElementNS(ns, 'text');
    stageText.setAttribute('x', '0');
    stageText.setAttribute('y', '4');
    stageText.setAttribute('text-anchor', 'middle');
    stageText.setAttribute('fill', '#f8fafc');
    stageText.setAttribute('font-size', '12');
    stageText.setAttribute('font-weight', '700');
    stageText.setAttribute('letter-spacing', '0.08em');
    stageText.textContent = st.label || 'STAGE';
    stageGroup.appendChild(stageText);

    svgElement.appendChild(stageGroup);

    // Obstructions (if configured)
    (layout.obstructions || []).forEach((ob) => {
      const og = document.createElementNS(ns, 'g');
      og.setAttribute('transform', `translate(${ob.x}, ${ob.y})`);
      const oc = document.createElementNS(ns, 'circle');
      oc.setAttribute('r', ob.radius || 14);
      oc.setAttribute('fill', 'rgba(239, 68, 68, 0.14)');
      oc.setAttribute('stroke', '#ef4444');
      oc.setAttribute('stroke-width', '1.5');
      oc.setAttribute('stroke-dasharray', '3 2');
      og.appendChild(oc);
      const ot = document.createElementNS(ns, 'text');
      ot.setAttribute('y', '3');
      ot.setAttribute('text-anchor', 'middle');
      ot.setAttribute('font-size', '8');
      ot.setAttribute('font-weight', '700');
      ot.setAttribute('fill', '#991b1b');
      ot.textContent = ob.label || 'PILLAR';
      og.appendChild(ot);
      svgElement.appendChild(og);
    });

    // Build category lookup from dynamic layout.categories
    const catMap = {};
    (layout.categories || DEFAULT_CATEGORIES).forEach((c) => {
      catMap[c.name] = c;
    });
    const defaultUnassigned = { color: '#f1f5f9', stroke: '#64748b', textColor: '#334155' };

    // Render each individual polygon theatre seat
    layout.seats.forEach((seat) => {
      const seatKey = seat.uid || seat.id;
      const g = document.createElementNS(ns, 'g');
      g.setAttribute('class', 'svg-seat-node');
      g.setAttribute('data-seat-uid', seatKey);
      g.setAttribute('data-seat-id', seat.id);
      g.setAttribute('transform', `translate(${seat.x}, ${seat.y}) rotate(${seat.rotation || 0})`);
      g.style.cursor = 'pointer';

      const w = seat.width || 22;
      const h = seat.height || 20;
      const isSelected = selectedIds.has(seatKey) || selectedIds.has(seat.id);
      const catStyle = showCategories && seat.category && catMap[seat.category]
        ? catMap[seat.category]
        : defaultUnassigned;

      const viewInfo = viewScores.get(seatKey) || viewScores.get(seat.id);
      const viewStyle = showBestView && viewInfo ? VIEW_COLORS[viewInfo.viewClass] : null;

      // View classification halo if enabled
      if (viewStyle) {
        const vHalo = document.createElementNS(ns, 'rect');
        vHalo.setAttribute('x', -w / 2 - 3);
        vHalo.setAttribute('y', -h / 2 - 3);
        vHalo.setAttribute('width', w + 6);
        vHalo.setAttribute('height', h + 6);
        vHalo.setAttribute('rx', '6');
        vHalo.setAttribute('fill', 'none');
        vHalo.setAttribute('stroke', viewStyle.stroke);
        vHalo.setAttribute('stroke-width', '2');
        g.appendChild(vHalo);
      }

      // Main theatre seat polygon body
      const bodyPath = document.createElementNS(ns, 'path');
      bodyPath.setAttribute('d', buildTheatreSeatPath(w, h));

      let fill = catStyle.color;
      let stroke = catStyle.stroke;
      let textFill = catStyle.textColor;

      if (seat.availability === 'Booked') {
        fill = '#fee2e2';
        stroke = '#dc2626';
        textFill = '#991b1b';
      } else if (seat.availability === 'Held') {
        fill = '#ffedd5';
        stroke = '#ea580c';
        textFill = '#9a3412';
      } else if (seat.availability === 'Blocked') {
        fill = '#e2e8f0';
        stroke = '#64748b';
        textFill = '#475569';
        bodyPath.setAttribute('stroke-dasharray', '3 2');
      }

      if (isSelected) {
        fill = '#2563eb';
        stroke = '#0f172a';
        textFill = '#ffffff';
      }

      bodyPath.setAttribute('fill', fill);
      bodyPath.setAttribute('stroke', stroke);
      bodyPath.setAttribute('stroke-width', isSelected ? '2.4' : '1.5');
      g.appendChild(bodyPath);

      // Subtle backrest bar at bottom of chair (facing stage by default)
      const backrest = document.createElementNS(ns, 'rect');
      backrest.setAttribute('x', -w * 0.36);
      backrest.setAttribute('y', h / 2 - 3.5);
      backrest.setAttribute('width', w * 0.72);
      backrest.setAttribute('height', '2.5');
      backrest.setAttribute('rx', '1');
      backrest.setAttribute('fill', stroke);
      backrest.setAttribute('fill-opacity', isSelected ? '0.9' : '0.45');
      g.appendChild(backrest);

      // Uncertain indicator outline
      if (seat.uncertain) {
        const uBox = document.createElementNS(ns, 'rect');
        uBox.setAttribute('x', -w / 2 - 2.5);
        uBox.setAttribute('y', -h / 2 - 2.5);
        uBox.setAttribute('width', w + 5);
        uBox.setAttribute('height', h + 5);
        uBox.setAttribute('rx', '5');
        uBox.setAttribute('fill', 'none');
        uBox.setAttribute('stroke', '#f59e0b');
        uBox.setAttribute('stroke-width', '1.4');
        uBox.setAttribute('stroke-dasharray', '3 2');
        g.appendChild(uBox);
      }

      // Seat number / label
      if (showSeatNumbers) {
        const lbl = document.createElementNS(ns, 'text');
        lbl.setAttribute('x', '0');
        lbl.setAttribute('y', '2');
        lbl.setAttribute('text-anchor', 'middle');
        lbl.setAttribute('font-size', '7.5');
        lbl.setAttribute('font-weight', '700');
        lbl.setAttribute('fill', textFill);
        lbl.textContent = (seat.id || '').slice(0, 5);
        g.appendChild(lbl);
      }

      svgElement.appendChild(g);
    });
  }

  /**
   * Parse and strictly validate structured copy-paste seating layout text.
   * Format:
   *   VENUE: <name>
   *   STAGE: <TOP | BOTTOM | LEFT | RIGHT>
   *   SECTION: <section name>
   *   ROW <rowName>: <seat1>, <seat2>, ... (optional |label per seat)
   */
  function parsePastedSeatingLayout(rawText) {
    const errors = [];
    const warnings = [];
    const text = (rawText || '').trim();
    if (!text) {
      return { valid: false, errors: ['Please paste a seating layout before validating.'], warnings, layout: null };
    }

    const lines = text.split(/\r?\n/);
    let venueName = 'Custom Venue';
    let stagePos = 'TOP';
    let currentSection = null;
    const sectionsMap = new Map();
    const seenIds = new Set();
    const seatIdRegex = /^[A-Za-z0-9_-]{1,12}$/;

    lines.forEach((rawLine, idx) => {
      const lineNum = idx + 1;
      const line = rawLine.trim();
      if (!line || line.startsWith('#')) return;

      if (/^VENUE\s*:/i.test(line)) {
        const val = line.replace(/^VENUE\s*:/i, '').trim();
        if (!val) errors.push(`Line ${lineNum}: Venue name cannot be empty after VENUE:.`);
        else venueName = val;
        return;
      }

      if (/^STAGE\s*:/i.test(line)) {
        const val = line.replace(/^STAGE\s*:/i, '').trim().toUpperCase();
        if (!val) errors.push(`Line ${lineNum}: Stage position cannot be empty after STAGE:.`);
        else stagePos = val;
        return;
      }

      if (/^SECTION\s*:/i.test(line)) {
        const secName = line.replace(/^SECTION\s*:/i, '').trim();
        if (!secName) {
          errors.push(`Line ${lineNum}: Missing section name after SECTION:.`);
          currentSection = null;
        } else {
          currentSection = secName;
          if (!sectionsMap.has(secName)) {
            sectionsMap.set(secName, []);
          }
        }
        return;
      }

      const rowMatch = line.match(/^ROW\b([^:]*):(.*)$/i);
      if (rowMatch) {
        const rowName = rowMatch[1].trim();
        const seatsPart = rowMatch[2].trim();

        if (!currentSection) {
          errors.push(`Line ${lineNum}: Row "${rowName || '?'}" defined before any SECTION:.`);
          return;
        }
        if (!rowName) {
          errors.push(`Line ${lineNum}: Missing row name before ":".`);
          return;
        }
        if (!seatsPart) {
          errors.push(`Line ${lineNum}: Row "${rowName}" is empty (no seat identifiers).`);
          return;
        }

        const tokens = seatsPart.split(',');
        const rowSeats = [];
        tokens.forEach((tok) => {
          const trimmed = tok.trim();
          if (!trimmed) {
            errors.push(`Line ${lineNum}: Empty seat identifier in Row "${rowName}".`);
            return;
          }
          const parts = trimmed.split('|');
          const seatId = parts[0].trim();
          const customLabel = parts[1] ? parts[1].trim() : '';
          if (!seatIdRegex.test(seatId)) {
            errors.push(`Line ${lineNum}: Invalid seat identifier "${seatId}" (use 1–12 letters, numbers, - or _).`);
            return;
          }
          const normKey = seatId.toUpperCase();
          if (seenIds.has(normKey)) {
            errors.push(`Line ${lineNum}: Duplicate seat identifier "${seatId}".`);
            return;
          }
          seenIds.add(normKey);
          rowSeats.push({
            id: customLabel || seatId,
            seatNumber: seatId,
            row: rowName,
            section: currentSection
          });
        });

        if (rowSeats.length > 0) {
          sectionsMap.get(currentSection).push({ rowName, seats: rowSeats });
        }
        return;
      }

      errors.push(`Line ${lineNum}: Unrecognized syntax "${line.slice(0, 40)}". Use VENUE:, STAGE:, SECTION:, or ROW <name>: ...`);
    });

    // Check empty sections
    sectionsMap.forEach((rows, secName) => {
      if (rows.length === 0) {
        errors.push(`Section "${secName}" is empty (contains no rows or seats).`);
      }
    });

    const totalSeats = Array.from(sectionsMap.values()).reduce(
      (sum, rows) => sum + rows.reduce((rSum, r) => rSum + r.seats.length, 0),
      0
    );
    if (totalSeats === 0 && errors.length === 0) {
      errors.push('No valid seats found in the pasted layout.');
    }

    if (errors.length > 0) {
      return { valid: false, errors, warnings, layout: null };
    }

    // Build stage based on declared STAGE position
    const stagePresets = {
      TOP: { x: 500, y: 60, width: 280, height: 46, rotation: 0, direction: 'south' },
      BOTTOM: { x: 500, y: 600, width: 280, height: 46, rotation: 180, direction: 'north' },
      LEFT: { x: 95, y: 330, width: 240, height: 46, rotation: 270, direction: 'east' },
      RIGHT: { x: 905, y: 330, width: 240, height: 46, rotation: 90, direction: 'west' }
    };
    const stPreset = stagePresets[stagePos] || stagePresets.TOP;
    const stage = {
      ...stPreset,
      label: stagePresets[stagePos] ? 'STAGE' : `STAGE (${stagePos})`,
      detected: true
    };

    // Place parsed rows in sequential, non-overlapping staging order (organizer arranges geometry visually)
    const seats = [];
    const secPalette = ['#3b82f6', '#8b5cf6', '#10b981', '#f59e0b', '#ec4899', '#06b6d4'];
    const sectionColors = {};
    let curY = stagePos === 'BOTTOM' ? 75 : 135;
    let secIdx = 0;

    sectionsMap.forEach((rows, secName) => {
      sectionColors[secName] = secPalette[secIdx % secPalette.length];
      secIdx++;
      rows.forEach((r) => {
        const count = r.seats.length;
        const spacing = Math.min(34, Math.max(26, Math.floor(820 / Math.max(1, count))));
        const startX = Math.round(500 - ((count - 1) * spacing) / 2);
        r.seats.forEach((rs, si) => {
          const uid = `seat_uid_paste_${Date.now().toString(36)}_${seats.length + 1}`;
          seats.push({
            uid,
            id: rs.id,
            seatNumber: rs.seatNumber,
            row: rs.row,
            section: rs.section,
            x: Math.max(30, Math.min(970, startX + si * spacing)),
            y: Math.max(40, Math.min(620, curY)),
            width: 22,
            height: 20,
            rotation: 0,
            category: '',
            price: 0,
            availability: 'Available',
            viewOverride: '',
            source: 'pasted',
            uncertain: false,
            note: 'Parsed from pasted text (arrange visually if needed)'
          });
        });
        curY += 34;
      });
      curY += 26;
    });

    warnings.push('Text input contains no coordinates — arrange rows visually (Straight, Curved, Angled, or drag) as needed.');

    const detectedSections = Array.from(sectionsMap.keys());
    const extractedRows = [...new Set(seats.map((s) => s.row))];

    return {
      valid: true,
      errors: [],
      warnings,
      layout: {
        seats,
        stage,
        categories: DEFAULT_CATEGORIES.map((c) => ({ ...c })),
        sectionColors,
        obstructions: [],
        confirmed: false,
        metadata: {
          venueName,
          extractionMethod: 'Pasted Text Structure',
          totalDetected: seats.length,
          confirmedCount: seats.length,
          uncertainCount: 0,
          missingLabelCount: 0,
          detectedSections,
          extractedRows,
          stageDetected: true,
          needsArrangement: true,
          layoutType: 'Pasted / Custom Arrangement',
          analyzedAt: new Date().toISOString()
        }
      }
    };
  }

  /**
   * Visually arrange target seats into Straight, Curved, Angled, or Spread geometry.
   */
  function arrangeSeatsGeometry(seats, targetIds, stage, mode) {
    const targets = targetIds && targetIds.size > 0
      ? seats.filter((s) => targetIds.has(s.uid || s.id))
      : seats;
    if (targets.length === 0) return;

    // Group targets by section + row preserving original row order
    const rowMap = new Map();
    targets.forEach((s) => {
      const k = `${s.section}::${s.row || 'R1'}`;
      if (!rowMap.has(k)) rowMap.set(k, []);
      rowMap.get(k).push(s);
    });

    const rows = Array.from(rowMap.values());
    if (mode === 'straight') {
      let y = Math.min(...targets.map((s) => s.y));
      const cx = Math.round(targets.reduce((sum, s) => sum + s.x, 0) / targets.length);
      rows.forEach((rSeats) => {
        rSeats.sort((a, b) => a.x - b.x);
        const startX = Math.round(cx - ((rSeats.length - 1) * 30) / 2);
        rSeats.forEach((s, i) => {
          s.x = Math.max(25, Math.min(975, startX + i * 30));
          s.y = Math.max(30, Math.min(630, y));
          s.rotation = 0;
        });
        y += 34;
      });
    } else if (mode === 'curved') {
      const cx = stage ? stage.x : 500;
      const cy = stage ? stage.y : 60;
      rows.forEach((rSeats, ri) => {
        rSeats.sort((a, b) => a.x - b.x);
        const radius = 140 + ri * 42;
        const count = rSeats.length;
        rSeats.forEach((s, i) => {
          const t = count === 1 ? 0.5 : i / (count - 1);
          const angle = Math.PI * (0.18 + 0.64 * t);
          s.x = Math.max(25, Math.min(975, Math.round(cx - Math.cos(angle) * radius)));
          s.y = Math.max(30, Math.min(630, Math.round(cy + Math.sin(angle) * radius)));
          s.rotation = Math.round((angle - Math.PI / 2) * (180 / Math.PI));
        });
      });
    } else if (mode === 'angled') {
      const cx = targets.reduce((sum, s) => sum + s.x, 0) / targets.length;
      const cy = targets.reduce((sum, s) => sum + s.y, 0) / targets.length;
      const rad = 15 * (Math.PI / 180);
      const cos = Math.cos(rad);
      const sin = Math.sin(rad);
      targets.forEach((s) => {
        const dx = s.x - cx;
        const dy = s.y - cy;
        s.x = Math.max(25, Math.min(975, Math.round(cx + dx * cos - dy * sin)));
        s.y = Math.max(30, Math.min(630, Math.round(cy + dx * sin + dy * cos)));
        s.rotation = ((s.rotation || 0) + 15) % 360;
      });
    } else if (mode === 'spread') {
      rows.forEach((rSeats) => {
        rSeats.sort((a, b) => a.x - b.x);
        const anchorX = rSeats[0].x;
        rSeats.forEach((s, i) => {
          s.x = Math.max(25, Math.min(975, anchorX + i * 36));
        });
      });
    }
  }

  global.PDFReconstructor = {
    SVG_WIDTH,
    SVG_HEIGHT,
    DEFAULT_CATEGORIES,
    CATEGORIES,
    AVAILABILITIES,
    VIEW_CLASSES,
    VIEW_COLORS,
    validateLayoutFile,
    validatePdfFile,
    loadPdfDocument,
    renderPdfPageToCanvas,
    analyzeAndReconstructPdf,
    analyzeAndReconstructImage,
    detectChromaticSeatCandidates,
    detectStageRegionFromCanvas,
    detectBlobsFromCanvas,
    groupCurvedRows,
    parsePastedSeatingLayout,
    arrangeSeatsGeometry,
    computeViewClassifications,
    computeBestViewSeats,
    computeSeatIntelligence,
    validateLayoutDetailed,
    validateLayout,
    renderReconstructedSvg
  };
})(window);
