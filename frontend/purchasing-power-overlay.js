/* ============================================================================
 * Global Scouting Radar -- Regional After-Tax Purchasing Power & Arbitrage
 * ============================================================================ */
(function () {
  "use strict";

  const FX_TO_GBP = {
    GBP: 1.0, EUR: 0.845, CHF: 0.895, DKK: 0.1133, SEK: 0.075,
    USD: 0.785, CAD: 0.565, AUD: 0.51, NZD: 0.465, JPY: 0.0052, BRL: 0.138,
  };

  const CURRENCY_SYM = {
    GBP: "\u00a3", EUR: "\u20ac", USD: "$", CHF: "CHF ", DKK: "kr ",
    SEK: "kr ", CAD: "C$", AUD: "A$", NZD: "NZ$", JPY: "\u00a5", BRL: "R$",
  };

  const STORAGE_KEY = "gsr_ppp_prefs_v1";

  const state = {
    map: null,
    geojson: null,
    featuresIndex: [],
    byId: new Map(),
    layer: null,
    active: false,
    loading: false,
    loadError: "",
    mode: "ppp",          // "ppp" | "arb_local" | "arb_home"
    offerAmount: 42000,
    offerCurrency: "GBP", // "GBP" | "EUR" | "USD" | "LOCAL"
    homeRegionId: "UKC",  // North East England default
    fxToGbp: Object.assign({}, FX_TO_GBP),
    ukBaseNetGbp: 33200,
  };

  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
    if (saved && typeof saved === "object") {
      if (["ppp", "arb_local", "arb_home"].includes(saved.mode)) state.mode = saved.mode;
      if (typeof saved.offerAmount === "number" && saved.offerAmount > 0) state.offerAmount = saved.offerAmount;
      if (["GBP", "EUR", "USD", "LOCAL"].includes(saved.offerCurrency)) state.offerCurrency = saved.offerCurrency;
      if (typeof saved.homeRegionId === "string" && saved.homeRegionId) state.homeRegionId = saved.homeRegionId;
    }
  } catch (_) {}

  function savePrefs() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({
        mode: state.mode,
        offerAmount: state.offerAmount,
        offerCurrency: state.offerCurrency,
        homeRegionId: state.homeRegionId,
      }));
    } catch (_) {}
  }

  function progTax(income, brackets) {
    let tax = 0, prev = 0;
    for (let i = 0; i < brackets.length; i++) {
      const limit = brackets[i][0], rate = brackets[i][1];
      if (income <= prev) break;
      const taxable = Math.min(income, limit) - prev;
      if (taxable > 0) tax += taxable * rate;
      prev = limit;
    }
    return tax;
  }

  function computeAfterTaxLocal(country, gross, subTax) {
    const g = Math.max(0, Number(gross) || 0);
    const st = Number(subTax) || 0;
    if (g <= 0) return { net: 0, effPct: 0 };

    let totalTax = 0;
    const INF = Number.POSITIVE_INFINITY;

    switch (country) {
      case "GB": {
        let pa = 12570;
        if (g > 100000) pa = Math.max(0, pa - (g - 100000) * 0.5);
        const taxable = Math.max(0, g - pa);
        const it = st >= 0.5
          ? progTax(taxable, [[2306, 0.19], [13991, 0.2], [31092, 0.21], [62430, 0.42], [112570, 0.45], [INF, 0.48]])
          : progTax(taxable, [[37700, 0.2], [112570, 0.4], [INF, 0.45]]);
        let ni = 0;
        if (g > 12570) ni += (Math.min(g, 50270) - 12570) * 0.08;
        if (g > 50270) ni += (g - 50270) * 0.02;
        totalTax = it + ni;
        break;
      }
      case "DE": {
        const sv = Math.min(g, 66150) * 0.102 + Math.min(g, 96600) * 0.106;
        const taxable = Math.max(0, g - sv * 0.72 - 1230);
        totalTax = sv + progTax(taxable, [[12096, 0.0], [17443, 0.19], [68480, 0.31], [277825, 0.42], [INF, 0.45]]);
        break;
      }
      case "ES": {
        const ss = Math.min(g, 58900) * 0.0648;
        const taxable = Math.max(0, g - ss - 2000);
        const it = progTax(taxable, [[12450, 0.19], [20200, 0.24], [35200, 0.3], [60000, 0.37], [300000, 0.45], [INF, 0.47]]);
        totalTax = ss + Math.max(0, it - 1050);
        break;
      }
      case "IT": {
        const inps = g * 0.0919;
        const taxable = Math.max(0, g - inps);
        const it = progTax(taxable, [[28000, 0.23], [50000, 0.35], [INF, 0.43]]);
        const credit = taxable <= 15000 ? 1955 : taxable < 50000 ? Math.max(0, (1910 * (50000 - taxable)) / 35000) : 0;
        totalTax = inps + Math.max(0, it - credit) + taxable * 0.02;
        break;
      }
      case "FR": {
        const cotis = g * 0.22;
        const netImp = Math.max(0, (g - cotis * 0.87) * 0.9);
        totalTax = cotis + progTax(netImp, [[11497, 0.0], [29315, 0.11], [83823, 0.3], [180294, 0.41], [INF, 0.45]]);
        break;
      }
      case "NL": {
        const box1 = progTax(g, [[38441, 0.3582], [76817, 0.3748], [INF, 0.495]]);
        const ahk = Math.max(0, 3068 - Math.max(0, g - 28406) * 0.06337);
        const ak = g <= 43071 ? Math.min(5599, g * 0.12) : Math.max(0, 5599 - (g - 43071) * 0.0651);
        totalTax = Math.max(0, box1 - ahk - ak);
        break;
      }
      case "BE": {
        const onss = g * 0.1307;
        const profDed = Math.min(5930, (g - onss) * 0.3);
        const taxable = Math.max(0, g - onss - profDed);
        let ipp = progTax(taxable, [[16320, 0.25], [28800, 0.4], [49840, 0.45], [INF, 0.5]]);
        ipp = Math.max(0, ipp - 10910 * 0.25);
        totalTax = onss + ipp + ipp * 0.07;
        break;
      }
      case "PT": {
        const ss = g * 0.11;
        const taxable = Math.max(0, g - Math.max(4350, ss));
        totalTax = ss + progTax(taxable, [[8059, 0.13], [12160, 0.165], [17233, 0.22], [22306, 0.25], [28400, 0.32], [41629, 0.355], [83696, 0.45], [INF, 0.48]]);
        break;
      }
      case "DK": {
        const am = g * 0.08, rem = g - am;
        totalTax = am + Math.max(0, rem - 51600) * 0.371 + Math.max(0, rem - 611800) * 0.15;
        break;
      }
      case "SE": {
        const muni = Math.max(0, g - 24200) * 0.324;
        const stateT = Math.max(0, g - 643100) * 0.2;
        totalTax = Math.max(0, muni + stateT - Math.min(38000, g * 0.082));
        break;
      }
      case "CH": {
        const soc = g * 0.064 + g * 0.05;
        const taxable = Math.max(0, g - soc - 4000);
        const fed = progTax(taxable, [[17800, 0.0], [31600, 0.0077], [55200, 0.0264], [103600, 0.066], [176000, 0.11], [INF, 0.115]]);
        const canton = progTax(taxable, [[15000, 0.02], [40000, 0.075], [85000, 0.125], [150000, 0.165], [INF, 0.195]]) * (st > 0.2 ? st : 1.0);
        totalTax = soc + fed + canton;
        break;
      }
      case "US": {
        const fica = Math.min(g, 176100) * 0.062 + g * 0.0145 + Math.max(0, g - 200000) * 0.009;
        const fed = progTax(Math.max(0, g - 15000), [[11925, 0.1], [48475, 0.12], [103350, 0.22], [197300, 0.24], [250525, 0.32], [626350, 0.35], [INF, 0.37]]);
        totalTax = fica + fed + Math.max(0, g - 5000) * Math.max(0, st);
        break;
      }
      case "CA": {
        const cppEi = Math.min(Math.max(0, g - 3500), 67800) * 0.0595 + Math.min(g, 65700) * 0.0164;
        const fed = progTax(Math.max(0, g - 16129), [[57375, 0.15], [114750, 0.205], [177882, 0.26], [253414, 0.29], [INF, 0.33]]);
        totalTax = cppEi + fed + Math.max(0, g - 12000) * (st > 0 ? st : 0.08);
        break;
      }
      case "AU": {
        const it = progTax(g, [[18200, 0.0], [45000, 0.16], [135000, 0.3], [190000, 0.37], [INF, 0.45]]);
        totalTax = it + (g > 26000 ? g * 0.02 : 0);
        break;
      }
      case "NZ": {
        const it = progTax(g, [[15600, 0.105], [53500, 0.175], [78100, 0.3], [180000, 0.33], [INF, 0.39]]);
        totalTax = it + Math.min(g, 142283) * 0.016;
        break;
      }
      case "JP": {
        const shakai = g * 0.15;
        const empDed = Math.min(1950000, Math.max(550000, g * 0.2 + 440000));
        const taxable = Math.max(0, g - shakai - empDed - 480000);
        const nat = progTax(taxable, [[1950000, 0.05], [3300000, 0.1], [6950000, 0.2], [9000000, 0.23], [18000000, 0.33], [INF, 0.4]]) * 1.021;
        totalTax = shakai + nat + taxable * 0.1;
        break;
      }
      case "BR": {
        const inss = Math.min(g, 97800) * 0.11;
        const taxable = Math.max(0, g - inss);
        totalTax = inss + progTax(taxable, [[27110, 0.0], [33920, 0.075], [45012, 0.15], [55976, 0.225], [INF, 0.275]]);
        break;
      }
      default:
        totalTax = g * 0.25;
    }
    return { net: Math.max(0, g - totalTax), effPct: (totalTax / g) * 100 };
  }

  function fmtMoney(amount, currency) {
    const sym = CURRENCY_SYM[currency] || `${currency} `;
    const n = Math.round(amount || 0);
    if (currency === "JPY" && Math.abs(n) >= 1000000) return `${sym}${(n / 1000000).toFixed(2)}M`;
    return `${sym}${n.toLocaleString("en-GB")}`;
  }

  function evaluateOfferInRegion(props, offerAmt, offerCur) {
    const fxRegion = props.fx_to_gbp || state.fxToGbp[props.currency] || 1.0;
    const grossLocal = offerCur === "LOCAL"
      ? offerAmt
      : (offerAmt * (state.fxToGbp[offerCur] || 1.0)) / fxRegion;
    const { net: netLocal, effPct } = computeAfterTaxLocal(props.country_code, grossLocal, props.sub_tax);
    const netGbp = netLocal * fxRegion;
    const realNetGbp = netGbp / ((props.col_index || 100) / 100);
    const vsLocalMultiple = props.median_net_local > 0 ? netLocal / props.median_net_local : 1.0;

    const homeProps = state.byId.get(state.homeRegionId);
    let vsHomePct = null;
    if (homeProps) {
      const homeFx = homeProps.fx_to_gbp || 1.0;
      const homeMedRealGbp = (homeProps.median_net_local * homeFx) / ((homeProps.col_index || 100) / 100);
      if (homeMedRealGbp > 0) vsHomePct = ((realNetGbp - homeMedRealGbp) / homeMedRealGbp) * 100;
    }

    return {
      grossLocal, netLocal, netMonthlyLocal: netLocal / 12,
      netGbp, netMonthlyGbp: netGbp / 12, realNetGbp, effPct,
      vsLocalMultiple, vsHomePct,
    };
  }

  function parseSalaryFromJob(o) {
    const text = `${o.title || ""} ${o.summary || ""}`;
    const m = text.match(/([\u00a3\u20ac$])\s*([1-9]\d{1,2}(?:,\d{3})+|[1-9]\d{1,2}(?:\.\d)?\s*[kK])\b/);
    if (!m) return null;
    const cur = m[1] === "\u00a3" ? "GBP" : m[1] === "\u20ac" ? "EUR" : "USD";
    const raw = m[2].replace(/,/g, "").trim();
    const val = /[kK]$/.test(raw) ? parseFloat(raw.slice(0, -1)) * 1000 : parseFloat(raw);
    if (!val || val < 12000 || val > 500000) return null;
    return { amount: val, currency: cur };
  }

  function buildSpatialIndex(geojson) {
    const idx = [];
    const byId = new Map();
    const feats = (geojson && geojson.features) || [];
    for (let i = 0; i < feats.length; i++) {
      const f = feats[i], props = f.properties || {}, geom = f.geometry;
      if (!geom || !geom.coordinates) continue;
      const polys = geom.type === "Polygon" ? [geom.coordinates] : geom.type === "MultiPolygon" ? geom.coordinates : [];
      let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
      for (let p = 0; p < polys.length; p++) {
        const ring = polys[p][0] || [];
        for (let k = 0; k < ring.length; k++) {
          const x = ring[k][0], y = ring[k][1];
          if (x < minX) minX = x; if (y < minY) minY = y;
          if (x > maxX) maxX = x; if (y > maxY) maxY = y;
        }
      }
      if (isFinite(minX)) idx.push({ props, bbox: [minX, minY, maxX, maxY], polys });
      if (props.region_id) byId.set(props.region_id, props);
    }
    state.featuresIndex = idx;
    state.byId = byId;
  }

  function pointInRing(x, y, ring) {
    let inside = false;
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      const xi = ring[i][0], yi = ring[i][1], xj = ring[j][0], yj = ring[j][1];
      if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi + 1e-12) + xi) inside = !inside;
    }
    return inside;
  }

  function distToSegmentSq(px, py, x1, y1, x2, y2) {
    const dx = x2 - x1, dy = y2 - y1;
    if (dx === 0 && dy === 0) return (px - x1) * (px - x1) + (py - y1) * (py - y1);
    const t = Math.max(0, Math.min(1, ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy)));
    const cx = x1 + t * dx, cy = y1 + t * dy;
    return (px - cx) * (px - cx) + (py - cy) * (py - cy);
  }

  function findRegionAt(lat, lon) {
    if (typeof lat !== "number" || typeof lon !== "number") return null;
    for (let i = 0; i < state.featuresIndex.length; i++) {
      const item = state.featuresIndex[i], b = item.bbox;
      if (lon < b[0] || lon > b[2] || lat < b[1] || lat > b[3]) continue;
      for (let p = 0; p < item.polys.length; p++) {
        const rings = item.polys[p];
        if (!rings.length || !pointInRing(lon, lat, rings[0])) continue;
        let inHole = false;
        for (let h = 1; h < rings.length; h++) {
          if (pointInRing(lon, lat, rings[h])) { inHole = true; break; }
        }
        if (!inHole) return item.props;
      }
    }
    // Coastal / simplified-shoreline fallback: match nearest polygon edge within ~0.45 deg
    const pad = 0.45;
    let bestProps = null;
    let bestDistSq = pad * pad;
    for (let i = 0; i < state.featuresIndex.length; i++) {
      const item = state.featuresIndex[i], b = item.bbox;
      if (lon < b[0] - pad || lon > b[2] + pad || lat < b[1] - pad || lat > b[3] + pad) continue;
      for (let p = 0; p < item.polys.length; p++) {
        const ring = item.polys[p][0] || [];
        for (let k = 0; k < ring.length - 1; k++) {
          const d2 = distToSegmentSq(lon, lat, ring[k][0], ring[k][1], ring[k + 1][0], ring[k + 1][1]);
          if (d2 < bestDistSq) {
            bestDistSq = d2;
            bestProps = item.props;
          }
        }
      }
    }
    return bestProps;
  }

  function colorForPPP(val) {
    if (val >= 115) return "#10b981";
    if (val >= 102) return "#34d399";
    if (val >= 90)  return "#22d3ee";
    if (val >= 76)  return "#6366f1";
    if (val >= 60)  return "#f59e0b";
    return "#ef4444";
  }

  function colorForArbMultiple(mult) {
    if (mult >= 1.45) return "#10b981";
    if (mult >= 1.22) return "#34d399";
    if (mult >= 1.05) return "#22d3ee";
    if (mult >= 0.90) return "#818cf8";
    if (mult >= 0.75) return "#f59e0b";
    return "#ef4444";
  }

  function colorForHomeDelta(pct) {
    if (pct === null) return "#64748b";
    if (pct >= 25)  return "#10b981";
    if (pct >= 10)  return "#34d399";
    if (pct >= -5)  return "#22d3ee";
    if (pct >= -18) return "#f59e0b";
    return "#ef4444";
  }

  function styleFeature(feature) {
    const p = feature.properties || {};
    let fillColor = "#64748b";
    if (state.mode === "ppp") {
      fillColor = colorForPPP(p.net_ppp_index || 80);
    } else {
      const ev = evaluateOfferInRegion(p, state.offerAmount, state.offerCurrency);
      fillColor = state.mode === "arb_local" ? colorForArbMultiple(ev.vsLocalMultiple) : colorForHomeDelta(ev.vsHomePct);
    }
    const isHome = state.mode === "arb_home" && p.region_id === state.homeRegionId;
    return {
      pane: "pppPane",
      fillColor,
      fillOpacity: isHome ? 0.44 : 0.28,
      color: isHome ? "#fbbf24" : "rgba(255,255,255,0.22)",
      weight: isHome ? 2.0 : 0.75,
    };
  }

  function buildRegionTooltip(p) {
    const medNetMo = fmtMoney(p.median_net_monthly_local, p.currency);
    const medNetYr = fmtMoney(p.median_net_local, p.currency);
    const medGrossYr = fmtMoney(p.median_gross_local, p.currency);
    const gbpNote = p.currency !== "GBP" ? ` (~${fmtMoney(p.median_net_monthly_gbp, "GBP")}/mo)` : "";

    let extra = "";
    if (state.mode !== "ppp") {
      const ev = evaluateOfferInRegion(p, state.offerAmount, state.offerCurrency);
      const multColor = ev.vsLocalMultiple >= 1.15 ? "#34d399" : ev.vsLocalMultiple >= 0.95 ? "#22d3ee" : "#fbbf24";
      const homeRow = ev.vsHomePct !== null
        ? `<div class="gsr-ppp-tt-row"><span>vs Home Baseline Real Net</span><strong style="color:${ev.vsHomePct >= 0 ? "#34d399" : "#f87171"}">${ev.vsHomePct >= 0 ? "+" : ""}${ev.vsHomePct.toFixed(1)}%</strong></div>`
        : "";
      extra = `
        <div class="gsr-ppp-tt-div"></div>
        <div class="gsr-ppp-tt-sub">Your Offer (${fmtMoney(state.offerAmount, state.offerCurrency === "LOCAL" ? p.currency : state.offerCurrency)} gross)</div>
        <div class="gsr-ppp-tt-row"><span>Est. Take-Home</span><strong>${fmtMoney(ev.netMonthlyLocal, p.currency)}/mo</strong></div>
        <div class="gsr-ppp-tt-row"><span>Eff. Tax + Social</span><strong>${ev.effPct.toFixed(1)}%</strong></div>
        <div class="gsr-ppp-tt-row"><span>Local Arbitrage</span><strong style="color:${multColor}">${ev.vsLocalMultiple.toFixed(2)}\u00d7 local median</strong></div>
        ${homeRow}
      `;
    }

    return `
      <div class="gsr-ppp-tt">
        <div class="gsr-ppp-tt-head">${p.region_name} <span class="gsr-ppp-tt-cc">${p.country_code}</span></div>
        <div class="gsr-ppp-tt-row"><span>Local Median Net</span><strong>${medNetMo}/mo${gbpNote}</strong></div>
        <div class="gsr-ppp-tt-row"><span>Annual Gross \u2192 Net</span><span>${medGrossYr} \u2192 ${medNetYr} (${p.eff_tax_rate_pct}% tax)</span></div>
        <div class="gsr-ppp-tt-row"><span>Cost of Living (UK=100)</span><strong>${p.col_index}</strong></div>
        <div class="gsr-ppp-tt-row"><span>Net PPP Index (UK=100)</span><strong style="color:${colorForPPP(p.net_ppp_index)}">${p.net_ppp_index}</strong></div>
        ${extra}
      </div>
    `;
  }

  function renderPopupBadge(o) {
    if (!state.featuresIndex.length || !o) return "";
    let lat = typeof o.lat === "number" ? o.lat : null;
    let lon = typeof o.lon === "number" ? o.lon : null;
    if (lat === null || lon === null) {
      const c = Array.isArray(o.coords) && o.coords.length ? o.coords[0] : null;
      if (c && typeof c.lat === "number" && typeof c.lon === "number") { lat = c.lat; lon = c.lon; }
    }
    if (lat === null || lon === null) return "";
    const p = findRegionAt(lat, lon);
    if (!p) return "";

    const parsed = parseSalaryFromJob(o);
    let offerHTML = "";
    if (parsed) {
      const ev = evaluateOfferInRegion(p, parsed.amount, parsed.currency);
      const col = ev.vsLocalMultiple >= 1.15 ? "#34d399" : ev.vsLocalMultiple >= 0.95 ? "#22d3ee" : "#fbbf24";
      offerHTML = `
        <div style="margin-top:4px;padding-top:4px;border-top:1px solid rgba(255,255,255,0.08);font-size:10.5px;display:flex;justify-content:space-between;gap:6px;">
          <span style="color:#cbd5e1">Posted ${fmtMoney(parsed.amount, parsed.currency)} \u2192 <b>${fmtMoney(ev.netMonthlyLocal, p.currency)}/mo net</b></span>
          <span style="font-weight:800;color:${col}">${ev.vsLocalMultiple.toFixed(2)}\u00d7 local</span>
        </div>`;
    } else if (state.mode !== "ppp" && state.offerAmount > 0) {
      const ev = evaluateOfferInRegion(p, state.offerAmount, state.offerCurrency);
      const col = ev.vsLocalMultiple >= 1.15 ? "#34d399" : ev.vsLocalMultiple >= 0.95 ? "#22d3ee" : "#fbbf24";
      offerHTML = `
        <div style="margin-top:4px;padding-top:4px;border-top:1px solid rgba(255,255,255,0.08);font-size:10.5px;display:flex;justify-content:space-between;gap:6px;">
          <span style="color:#cbd5e1">Target Offer \u2192 <b>${fmtMoney(ev.netMonthlyLocal, p.currency)}/mo net</b> (${ev.effPct.toFixed(0)}% tax)</span>
          <span style="font-weight:800;color:${col}">${ev.vsLocalMultiple.toFixed(2)}\u00d7 local</span>
        </div>`;
    }

    return `
      <div style="background:rgba(15,23,42,0.72);border:1px solid rgba(124,58,237,0.38);border-radius:8px;padding:6px 8px;margin:7px 0;">
        <div style="display:flex;justify-content:space-between;align-items:center;font-size:10.5px;color:#c4b5fd;font-weight:700;margin-bottom:3px;">
          <span>${p.region_name} (${p.country_code}) · After-Tax</span>
          <span style="color:${colorForPPP(p.net_ppp_index)}">Net PPP ${p.net_ppp_index}</span>
        </div>
        <div style="font-size:10.5px;color:#94a3b8;display:flex;flex-wrap:wrap;gap:8px;">
          <span>Med. Net: <b style="color:#f8fafc">${fmtMoney(p.median_net_monthly_local, p.currency)}/mo</b></span>
          <span>Tax: <b style="color:#e2e8f0">${p.eff_tax_rate_pct}%</b></span>
          <span>COL: <b style="color:#e2e8f0">${p.col_index}</b></span>
        </div>
        ${offerHTML}
      </div>`;
  }

  function candidateUrls() {
    const out = [];
    const push = (u) => { if (u && !out.includes(u)) out.push(u); };
    if (window.GSR_PPP_URL) push(window.GSR_PPP_URL);
    if (window.GSR_FEED_URL && /opportunities\.json/i.test(window.GSR_FEED_URL)) {
      push(window.GSR_FEED_URL.replace(/opportunities\.json.*$/i, "regional_purchasing_power.geojson"));
    }
    push("/data/regional_purchasing_power.geojson");
    push("./data/regional_purchasing_power.geojson");
    push("../data/regional_purchasing_power.geojson");
    push("https://savalionofficial-code.github.io/global-scouting-radar/data/regional_purchasing_power.geojson");
    return out;
  }

  function applyLoadedGeoJSON(data) {
    if (!data || data.type !== "FeatureCollection" || !Array.isArray(data.features)) return false;
    state.geojson = data;
    if (data.metadata && data.metadata.fx_to_gbp) state.fxToGbp = Object.assign({}, FX_TO_GBP, data.metadata.fx_to_gbp);
    if (data.metadata && data.metadata.uk_baseline_net_gbp) state.ukBaseNetGbp = data.metadata.uk_baseline_net_gbp;
    buildSpatialIndex(data);
    populateHomeRegionSelect();
    return true;
  }

  function loadViaScriptTag(src) {
    return new Promise((resolve) => {
      if (window.GSR_PPP_DATA) { resolve(window.GSR_PPP_DATA); return; }
      const s = document.createElement("script");
      s.src = src;
      s.async = true;
      s.onload = () => resolve(window.GSR_PPP_DATA || null);
      s.onerror = () => resolve(null);
      document.head.appendChild(s);
    });
  }

  async function ensureDataLoaded() {
    if (state.geojson) return true;
    if (window.GSR_PPP_DATA && applyLoadedGeoJSON(window.GSR_PPP_DATA)) return true;
    if (state.loading) return false;
    state.loading = true;
    state.loadError = "";

    const scriptCandidates = [
      "../data/regional_purchasing_power.js",
      "./data/regional_purchasing_power.js",
      "/data/regional_purchasing_power.js",
    ];

    // On file:// protocol, browsers block local fetch() via CORS -- load companion .js directly first
    if (window.location && window.location.protocol === "file:") {
      for (let i = 0; i < scriptCandidates.length; i++) {
        const data = await loadViaScriptTag(scriptCandidates[i]);
        if (applyLoadedGeoJSON(data)) { state.loading = false; return true; }
      }
    }

    const urls = candidateUrls();
    for (let i = 0; i < urls.length; i++) {
      try {
        const r = await fetch(urls[i], { cache: "no-cache" });
        if (!r.ok) continue;
        const data = await r.json();
        if (applyLoadedGeoJSON(data)) { state.loading = false; return true; }
      } catch (_) {}
    }

    for (let i = 0; i < scriptCandidates.length; i++) {
      const data = await loadViaScriptTag(scriptCandidates[i]);
      if (applyLoadedGeoJSON(data)) { state.loading = false; return true; }
    }

    state.loading = false;
    state.loadError = "Could not load regional_purchasing_power data. Run build_purchasing_power_layer.py.";
    return false;
  }

  function ensurePane() {
    if (!state.map) return;
    if (!state.map.getPane("pppPane")) {
      const pane = state.map.createPane("pppPane");
      pane.style.zIndex = 350;
    }
  }

  function renderLayer() {
    if (!state.map) return;
    if (state.layer) { state.map.removeLayer(state.layer); state.layer = null; }
    if (!state.active || !state.geojson || typeof L === "undefined") return;
    ensurePane();
    state.layer = L.geoJSON(state.geojson, {
      pane: "pppPane",
      style: styleFeature,
      onEachFeature: function (feature, layer) {
        const p = feature.properties || {};
        layer.bindTooltip(() => buildRegionTooltip(p), {
          sticky: true, direction: "auto", className: "gsr-ppp-leaflet-tt", opacity: 0.98,
        });
        layer.on("mouseover", () => layer.setStyle({ fillOpacity: 0.48, weight: 1.8, color: "#ffffff" }));
        layer.on("mouseout", () => { if (state.layer) state.layer.resetStyle(layer); });
      },
    }).addTo(state.map);
  }

  function restyleLayer() {
    if (state.layer) state.layer.setStyle(styleFeature);
    updateLegendBar();
  }

  function injectStyles() {
    if (document.getElementById("gsrPppStyles")) return;
    const style = document.createElement("style");
    style.id = "gsrPppStyles";
    style.textContent = `
      #gsrPppBtn.active { background: rgba(16,185,129,0.22); border-color: #34d399; color: #ecfdf5; box-shadow: 0 0 12px rgba(16,185,129,0.35); }
      body.widget-mode #gsrPppPanel { display: none !important; }
      #gsrPppPanel {
        position: absolute; top: 12px; right: 12px; z-index: 820; width: 278px;
        background: rgba(13,13,18,0.93); backdrop-filter: blur(10px);
        border: 1px solid rgba(124,58,237,0.45); border-radius: 10px; padding: 10px 12px;
        color: #e2e8f0; font-size: 11.5px; box-shadow: 0 10px 28px rgba(0,0,0,0.55); display: none;
      }
      #gsrPppPanel.open { display: block; }
      .gsr-ppp-head { display: flex; align-items: center; justify-content: space-between; font-weight: 800; font-size: 12px; margin-bottom: 8px; color: #f8fafc; }
      .gsr-ppp-tabs { display: grid; grid-template-columns: repeat(3, 1fr); gap: 4px; margin-bottom: 9px; }
      .gsr-ppp-tab { background: rgba(255,255,255,0.05); border: 1px solid rgba(255,255,255,0.12); color: #94a3b8; border-radius: 6px; padding: 4px 5px; font-size: 10.5px; font-weight: 700; cursor: pointer; text-align: center; }
      .gsr-ppp-tab.active { background: rgba(124,58,237,0.28); border-color: #7c3aed; color: #ffffff; }
      .gsr-ppp-field { margin-bottom: 7px; }
      .gsr-ppp-field label { display: block; font-size: 10px; color: #94a3b8; margin-bottom: 3px; text-transform: uppercase; letter-spacing: 0.04em; }
      .gsr-ppp-input-row { display: flex; gap: 5px; }
      .gsr-ppp-field input, .gsr-ppp-field select { width: 100%; background: #14141d; border: 1px solid rgba(255,255,255,0.16); color: #f8fafc; border-radius: 6px; padding: 5px 7px; font-size: 11.5px; outline: none; }
      .gsr-ppp-field input:focus, .gsr-ppp-field select:focus { border-color: #7c3aed; }
      .gsr-ppp-scale { margin-top: 8px; padding-top: 7px; border-top: 1px solid rgba(255,255,255,0.1); }
      .gsr-ppp-bar { height: 8px; border-radius: 4px; background: linear-gradient(90deg, #ef4444, #f59e0b, #6366f1, #22d3ee, #34d399, #10b981); margin: 4px 0; }
      .gsr-ppp-ticks { display: flex; justify-content: space-between; font-size: 9.5px; color: #94a3b8; }
      .gsr-ppp-note { margin-top: 6px; font-size: 10px; color: #94a3b8; line-height: 1.35; }
      .gsr-ppp-leaflet-tt { background: rgba(13,13,18,0.96) !important; border: 1px solid rgba(124,58,237,0.55) !important; border-radius: 8px !important; color: #f8fafc !important; box-shadow: 0 8px 24px rgba(0,0,0,0.6) !important; padding: 7px 9px !important; }
      .gsr-ppp-tt { min-width: 210px; font-size: 11px; }
      .gsr-ppp-tt-head { font-weight: 800; font-size: 12px; margin-bottom: 4px; color: #fff; display: flex; justify-content: space-between; gap: 8px; }
      .gsr-ppp-tt-cc { color: #c4b5fd; font-weight: 700; font-size: 10px; }
      .gsr-ppp-tt-sub { font-size: 10px; font-weight: 700; color: #34d399; margin-bottom: 3px; }
      .gsr-ppp-tt-row { display: flex; justify-content: space-between; gap: 10px; margin: 2px 0; color: #cbd5e1; }
      .gsr-ppp-tt-div { height: 1px; background: rgba(255,255,255,0.12); margin: 5px 0; }
    `;
    document.head.appendChild(style);
  }

  function populateHomeRegionSelect() {
    const sel = document.getElementById("gsrPppHomeSel");
    if (!sel || !state.featuresIndex.length) return;
    const sorted = state.featuresIndex.map((x) => x.props).slice()
      .sort((a, b) => (a.country_name + a.region_name).localeCompare(b.country_name + b.region_name));
    sel.innerHTML = sorted
      .map((p) => `<option value="${p.region_id}"${p.region_id === state.homeRegionId ? " selected" : ""}>${p.country_code} · ${p.region_name} (PPP ${p.net_ppp_index})</option>`)
      .join("");
  }

  function updateLegendBar() {
    const titleEl = document.getElementById("gsrPppScaleTitle");
    const ticksEl = document.getElementById("gsrPppTicks");
    const offerBox = document.getElementById("gsrPppOfferBox");
    const homeBox = document.getElementById("gsrPppHomeBox");
    if (!titleEl || !ticksEl) return;

    offerBox.style.display = state.mode === "ppp" ? "none" : "block";
    homeBox.style.display = state.mode === "arb_home" ? "block" : "none";

    if (state.mode === "ppp") {
      titleEl.textContent = "Local Median Real After-Tax Pay (UK Avg = 100)";
      ticksEl.innerHTML = "<span>&lt;60</span><span>80</span><span>100 (UK)</span><span>115+</span>";
    } else if (state.mode === "arb_local") {
      titleEl.textContent = "Your After-Tax Offer vs. Local Median Net";
      ticksEl.innerHTML = "<span>0.75\u00d7</span><span>1.0\u00d7</span><span>1.22\u00d7</span><span>1.45\u00d7+</span>";
    } else {
      titleEl.textContent = "Real After-Tax Spending Power vs. Home Baseline";
      ticksEl.innerHTML = "<span>-20%</span><span>0%</span><span>+10%</span><span>+25%+</span>";
    }

    document.querySelectorAll(".gsr-ppp-tab").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-mode") === state.mode);
    });
  }

  function mountUI() {
    injectStyles();
    if (!document.getElementById("gsrPppBtn")) {
      const btn = document.createElement("button");
      btn.id = "gsrPppBtn";
      btn.className = "btn hide-widget";
      btn.type = "button";
      btn.title = "Toggle Regional After-Tax Purchasing Power & Offer Arbitrage Overlay";
      btn.textContent = "After-Tax PPP";
      btn.addEventListener("click", () => toggle());

      const healthBtn = document.getElementById("gsrHealthBtn") || document.getElementById("coverageHealthBtn");
      if (healthBtn && healthBtn.parentElement) healthBtn.parentElement.insertBefore(btn, healthBtn);
      else {
        const topbar = document.querySelector(".topbar");
        if (topbar) topbar.appendChild(btn);
      }
    }

    if (!document.getElementById("gsrPppPanel")) {
      const mapWrap = document.querySelector(".map-wrap") || document.body;
      const panel = document.createElement("div");
      panel.id = "gsrPppPanel";
      panel.innerHTML = `
        <div class="gsr-ppp-head">
          <span>After-Tax Purchasing Power</span>
          <button class="btn" id="gsrPppCloseBtn" style="padding:1px 6px;font-size:11px">\u00d7</button>
        </div>
        <div class="gsr-ppp-tabs">
          <button class="gsr-ppp-tab" data-mode="ppp">Net PPP</button>
          <button class="gsr-ppp-tab" data-mode="arb_local">Offer vs Local</button>
          <button class="gsr-ppp-tab" data-mode="arb_home">vs Home</button>
        </div>
        <div id="gsrPppOfferBox">
          <div class="gsr-ppp-field">
            <label>Target / Offered Annual Gross</label>
            <div class="gsr-ppp-input-row">
              <input id="gsrPppOfferInput" type="number" min="5000" step="1000" value="${state.offerAmount}" style="flex:1" />
              <select id="gsrPppCurSel" style="width:78px">
                <option value="GBP"${state.offerCurrency === "GBP" ? " selected" : ""}>GBP \u00a3</option>
                <option value="EUR"${state.offerCurrency === "EUR" ? " selected" : ""}>EUR \u20ac</option>
                <option value="USD"${state.offerCurrency === "USD" ? " selected" : ""}>USD $</option>
                <option value="LOCAL"${state.offerCurrency === "LOCAL" ? " selected" : ""}>Local</option>
              </select>
            </div>
          </div>
        </div>
        <div id="gsrPppHomeBox" class="gsr-ppp-field">
          <label>Home Baseline Region</label>
          <select id="gsrPppHomeSel"></select>
        </div>
        <div class="gsr-ppp-scale">
          <div id="gsrPppScaleTitle" style="font-size:10.5px;color:#e2e8f0;font-weight:700"></div>
          <div class="gsr-ppp-bar"></div>
          <div id="gsrPppTicks" class="gsr-ppp-ticks"></div>
        </div>
        <div class="gsr-ppp-note" id="gsrPppStatusNote">
          Single-earner 2026 progressive income tax + employee social contributions adjusted by regional price level. Hover any region for breakdown.
        </div>
      `;
      mapWrap.appendChild(panel);

      document.getElementById("gsrPppCloseBtn").addEventListener("click", () => setActive(false));
      panel.querySelectorAll(".gsr-ppp-tab").forEach((b) => {
        b.addEventListener("click", () => { state.mode = b.getAttribute("data-mode"); savePrefs(); restyleLayer(); });
      });
      document.getElementById("gsrPppOfferInput").addEventListener("input", (e) => {
        const v = parseFloat(e.target.value);
        if (v > 0) { state.offerAmount = v; savePrefs(); restyleLayer(); }
      });
      document.getElementById("gsrPppCurSel").addEventListener("change", (e) => {
        state.offerCurrency = e.target.value; savePrefs(); restyleLayer();
      });
      document.getElementById("gsrPppHomeSel").addEventListener("change", (e) => {
        state.homeRegionId = e.target.value; savePrefs(); restyleLayer();
      });

      populateHomeRegionSelect();
      updateLegendBar();
    }
  }

  async function setActive(on) {
    state.active = !!on;
    const btn = document.getElementById("gsrPppBtn");
    const panel = document.getElementById("gsrPppPanel");
    if (btn) btn.classList.toggle("active", state.active);
    if (panel) panel.classList.toggle("open", state.active);

    if (state.active) {
      const ok = await ensureDataLoaded();
      const note = document.getElementById("gsrPppStatusNote");
      if (!ok && note) { note.innerHTML = `<span style="color:#fca5a5">${state.loadError}</span>`; return; }
      renderLayer();
      updateLegendBar();
    } else {
      renderLayer();
    }
  }

  function toggle() { setActive(!state.active); }

  function onMapReady(leafletMap) {
    state.map = leafletMap;
    mountUI();
    ensureDataLoaded();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => {
      mountUI();
      if (window.GSR_MAP && !state.map) onMapReady(window.GSR_MAP);
    });
  } else {
    mountUI();
    if (window.GSR_MAP && !state.map) onMapReady(window.GSR_MAP);
  }

  window.GSRPPP = { onMapReady, toggle, setActive, renderPopupBadge, computeAfterTaxLocal, findRegionAt };
})();