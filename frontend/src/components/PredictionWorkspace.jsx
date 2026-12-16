import React, { useEffect, useMemo, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  AlertTriangle,
  CalendarDays,
  CheckCircle2,
  ClipboardCheck,
  Database,
  Download,
  Layers,
  Play,
  PlusCircle,
  Sliders,
  Trash2,
  UploadCloud,
} from 'lucide-react';
import { api } from '../api';

function parseCsvPreview(text) {
  const lines = text.split(/\r?\n/).filter((l) => l.trim().length > 0);
  if (!lines.length) return { headers: [], rows: [] };
  const splitLine = (line) => {
    const out = [];
    let cur = '';
    let inQ = false;
    for (let i = 0; i < line.length; i++) {
      const ch = line[i];
      if (ch === '"') inQ = !inQ;
      else if (ch === ',' && !inQ) {
        out.push(cur.trim());
        cur = '';
      } else cur += ch;
    }
    out.push(cur.trim());
    return out;
  };
  const headers = splitLine(lines[0]);
  const rows = lines.slice(1, 6).map((l) => splitLine(l));
  return { headers, rows };
}

function guessCol(headers, candidates) {
  const lower = new Map(headers.map((h) => [h.toLowerCase(), h]));
  for (const c of candidates) {
    if (lower.has(c.toLowerCase())) return lower.get(c.toLowerCase());
  }
  return headers[0] || '';
}

const LINE_COLORS = [
  '#09090B',
  '#EAB308',
  '#2563EB',
  '#16A34A',
  '#DC2626',
  '#9333EA',
  '#EA580C',
  '#0D9488',
  '#DB2777',
  '#4F46E5',
  '#65A30D',
  '#71717A',
];

const FRIENDLY_MODELS = {
  RandomForest_Bagging: { label: 'Pattern Matcher A', family: 'Day-Pattern Check' },
  DecisionTree_Bagging: { label: 'Pattern Matcher B', family: 'Split-Rule Check' },
  HistGradient_Boosting: { label: 'Trend Adjuster', family: 'Step-by-Step Trend' },
  Gradient_Boosting: { label: 'Busy-Day Adjuster', family: 'Surge Adjustment' },
  Ridge_Linear: { label: 'Steady Average', family: 'Smooth Average' },
  Poisson_GLM: { label: 'Daily Count Estimator', family: 'Count Balance' },
  Model_Orchestra_Combined: { label: 'Combined Smart Plan', family: 'Best Combined Mix' },
  RollingMean_Fallback: { label: 'Recent Days Average', family: 'Simple Average' },
};

const POLICY_LABELS = {
  '1_Current_Simple': 'Usual Kitchen Prep',
  '2_Forecast_Only': 'Forecast Only',
  '3_Cost_Aware': 'Smart Cost Plan',
};

const VENUE_DEFAULTS = {
  'College / University Campus Canteen': { penalty: 35, shelfLife: 4.0, batch: 5 },
  'Hotel / Restaurant Buffet': { penalty: 65, shelfLife: 2.5, batch: 5 },
  'Corporate / IT Park Cafeteria': { penalty: 45, shelfLife: 3.5, batch: 5 },
  'Hospital / Patient Visitor Canteen': { penalty: 50, shelfLife: 2.5, batch: 5 },
  'School Academy Canteen': { penalty: 30, shelfLife: 3.0, batch: 5 },
  'Hostel Mess / Residential Dining': { penalty: 28, shelfLife: 4.0, batch: 10 },
};

function friendlyModelName(raw) {
  return FRIENDLY_MODELS[raw]?.label || raw.replace(/_/g, ' ');
}

function friendlyFamilyName(rawModel, rawFamily) {
  return FRIENDLY_MODELS[rawModel]?.family || rawFamily || 'Forecast Check';
}

export default function PredictionWorkspace({ user, token, onRequestAuth }) {
  // Kitchen Venue Type
  const [venueType, setVenueType] = useState('College / University Campus Canteen');

  // 3 clean choices: 'existing', 'upload', 'builder'
  const [sourceMode, setSourceMode] = useState('existing');
  const [savedList, setSavedList] = useState([]);
  const [existingChoice, setExistingChoice] = useState('builtin_campus_canteen');

  // Upload state
  const [uploadName, setUploadName] = useState('');
  const [uploadCsvText, setUploadCsvText] = useState('');
  const [uploadHeaders, setUploadHeaders] = useState([]);
  const [uploadPreviewRows, setUploadPreviewRows] = useState([]);
  const [needsMapping, setNeedsMapping] = useState(false);
  const [mapping, setMapping] = useState({});
  const [saveUploadName, setSaveUploadName] = useState('');

  // Add New Dataset to Store state
  const [profiles, setProfiles] = useState({});
  const [canteenType, setCanteenType] = useState('College / University Campus Canteen');
  const [footfall, setFootfall] = useState(450);
  const [builderSlots] = useState(['Breakfast', 'Lunch', 'Snacks', 'Dinner']);
  const [builderRows, setBuilderRows] = useState([]);
  const [builderCsvText, setBuilderCsvText] = useState('');
  const [saveBuilderName, setSaveBuilderName] = useState('My Canteen Records');
  const [saveSuccessMsg, setSaveSuccessMsg] = useState('');

  // Event Calendar state
  const [calendarEvents, setCalendarEvents] = useState([]);
  const [calDate, setCalDate] = useState('2026-08-03');
  const [calName, setCalName] = useState('Campus Cultural Fest');
  const [calFlag, setCalFlag] = useState(1);
  const [calDayType, setCalDayType] = useState('normal_day');
  const [calNotes, setCalNotes] = useState('');
  const [calStatus, setCalStatus] = useState('');

  // Prediction state
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);
  const [activeTab, setActiveTab] = useState('prep');
  const [lastPayload, setLastPayload] = useState(null);

  // Interactive Scenario Simulator controls
  const [selDate, setSelDate] = useState('');
  const [selSlot, setSelSlot] = useState('');
  const [eventOverride, setEventOverride] = useState('auto');
  const [penaltyValue, setPenaltyValue] = useState(35);
  const [shelfLifeValue, setShelfLifeValue] = useState(4.0);

  // Manager Adjustment / Override form
  const [ovItem, setOvItem] = useState('');
  const [ovQty, setOvQty] = useState(0);
  const [ovReason, setOvReason] = useState('');
  const [ovStatus, setOvStatus] = useState('');
  const [selectedTrendItems, setSelectedTrendItems] = useState([]);

  useEffect(() => {
    api.getCanteenProfiles().then((d) => setProfiles(d.profiles || {})).catch(() => {});
  }, []);

  const refreshSavedList = (preferNewest = false) => {
    if (!token) {
      setSavedList([]);
      return;
    }
    api
      .listSaved(token)
      .then((d) => {
        const ds = d.datasets || [];
        setSavedList(ds);
        if (preferNewest && ds.length) {
          setExistingChoice(`saved:${ds[0].id}`);
        }
      })
      .catch(() => {});
  };

  const refreshEvents = () => {
    if (!token) {
      setCalendarEvents([]);
      return;
    }
    api
      .listEvents(token)
      .then((d) => setCalendarEvents(d.events || []))
      .catch(() => {});
  };

  useEffect(() => {
    refreshSavedList(false);
    refreshEvents();
  }, [token]);

  const handleVenueChange = (nextVenue) => {
    setVenueType(nextVenue);
    const defs = VENUE_DEFAULTS[nextVenue];
    if (defs) {
      setPenaltyValue(defs.penalty);
      setShelfLifeValue(defs.shelfLife);
      if (lastPayload) {
        refreshWithControls(selDate, selSlot, eventOverride, defs.penalty, defs.shelfLife, nextVenue);
      }
    }
  };

  const handleFilePick = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadName(file.name);
    setSaveUploadName(file.name.replace(/\.csv$/i, ''));
    const reader = new FileReader();
    reader.onload = () => {
      const txt = String(reader.result || '');
      setUploadCsvText(txt);
      const { headers, rows } = parseCsvPreview(txt);
      setUploadHeaders(headers);
      setUploadPreviewRows(rows);
      const exactCols = new Set([
        'service_date',
        'meal_slot',
        'item_id',
        'units_prepared',
        'units_sold',
        'leftover_units',
        'price_band',
        'event_flag',
        'day_type',
      ]);
      const isExact = [...exactCols].every((c) => headers.includes(c));
      setNeedsMapping(!isExact);
      setMapping({
        date_col: guessCol(headers, ['service_date', 'date', 'dt']),
        item_col: guessCol(headers, ['item_id', 'item', 'product_id', 'menu_item']),
        sold_col: guessCol(headers, ['units_sold', 'quantity', 'qty', 'sale_amount', 'sold']),
        slot_col: headers.find((h) => /slot|meal/i.test(h)) || '(Auto: Lunch)',
        prepared_col: headers.find((h) => /prepared/i.test(h)) || '(Not recorded)',
        leftover_col: headers.find((h) => /leftover/i.test(h)) || '(Not recorded)',
        event_col: headers.find((h) => /event|activity/i.test(h)) || '(None / 0)',
        day_type_col: headers.find((h) => /day_type|dayofweek/i.test(h)) || '(Auto from date)',
        price_col: headers.find((h) => /price/i.test(h)) || '(Default: medium)',
        stockout_col: headers.find((h) => /stockout/i.test(h)) || '(Not recorded)',
      });
    };
    reader.readAsText(file);
  };

  const handleGenerateTemplate = async () => {
    setError('');
    setSaveSuccessMsg('');
    try {
      const res = await api.generateTemplate({
        canteen_type: canteenType,
        daily_footfall: Number(footfall),
        selected_slots: builderSlots,
        days: 14,
      });
      setBuilderCsvText(res.csv_text);
      setBuilderRows(res.preview || []);
    } catch (err) {
      setError(err.message);
    }
  };

  const handleBuilderCellEdit = (rowIdx, field, val) => {
    const next = [...builderRows];
    next[rowIdx] = { ...next[rowIdx], [field]: val };
    if (field === 'units_prepared' || field === 'units_sold') {
      const p = Number(next[rowIdx].units_prepared || 0);
      const s = Number(next[rowIdx].units_sold || 0);
      next[rowIdx].leftover_units = Math.max(0, p - s);
      next[rowIdx].stockout_flag = s >= p && p > 0 ? 1 : 0;
    }
    setBuilderRows(next);
    const hdrs = Object.keys(next[0]);
    const csvEscape = (v) => {
      const s = String(v ?? '');
      return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
    };
    const allLines = builderCsvText.split(/\r?\n/).filter(Boolean);
    const updatedHead = next.map((r) => hdrs.map((h) => csvEscape(r[h])).join(','));
    const tail = allLines.slice(1 + next.length);
    setBuilderCsvText([hdrs.map(csvEscape).join(','), ...updatedHead, ...tail].join('\n'));
  };

  const handleSaveToStoreOnly = async () => {
    if (!builderCsvText) {
      setError('Click "Create 14-Day Starter Table" first.');
      return;
    }
    setError('');
    setSaveSuccessMsg('');
    try {
      const name = (saveBuilderName || 'My Canteen Records').trim();
      const res = await api.saveDataset(token, {
        dataset_name: name,
        csv_text: builderCsvText,
      });
      setSaveSuccessMsg(`Saved "${name}" (${res.row_count} records) to your store.`);
      refreshSavedList(true);
    } catch (err) {
      setError(err.message);
    }
  };

  const runPrediction = async (customPayload = null) => {
    if (!token) {
      onRequestAuth?.();
      return;
    }
    setLoading(true);
    setError('');
    setOvStatus('');
    setSaveSuccessMsg('');
    try {
      let payload = customPayload;
      if (!payload) {
        const baseOverrides = {
          cooking_venue_type: venueType,
          shortage_penalty_override: Number(penaltyValue),
          shelf_life_hours_override: Number(shelfLifeValue),
          event_flag_override: eventOverride === 'auto' ? null : Number(eventOverride),
        };
        if (sourceMode === 'existing') {
          if (existingChoice.startsWith('saved:')) {
            payload = {
              source_type: 'saved',
              saved_dataset_id: existingChoice.replace('saved:', ''),
              ...baseOverrides,
            };
          } else {
            payload = { source_type: existingChoice, ...baseOverrides };
          }
        } else if (sourceMode === 'upload') {
          if (!uploadCsvText) throw new Error('Please choose a spreadsheet file first.');
          payload = {
            source_type: 'csv_text',
            csv_text: uploadCsvText,
            column_mapping: needsMapping ? mapping : null,
            save_to_account_name: user && saveUploadName ? saveUploadName.trim() : null,
            ...baseOverrides,
          };
        } else if (sourceMode === 'builder') {
          if (!builderCsvText) throw new Error('Click "Create 14-Day Starter Table" first.');
          payload = {
            source_type: 'csv_text',
            csv_text: builderCsvText,
            save_to_account_name: user && saveBuilderName ? saveBuilderName.trim() : null,
            ...baseOverrides,
          };
        }
      }

      setLastPayload(payload);
      const res = await api.predictOrchestra(token, payload);
      setResult(res);
      setSelDate(res.selected_date);
      setSelSlot(res.selected_slot);
      setCalDate(res.selected_date);
      const availTrendItems = res.charts?.all_items || res.charts?.top_items || [];
      setSelectedTrendItems((prev) => {
        const kept = prev.filter((item) => availTrendItems.includes(item));
        return kept.length ? kept : (res.charts?.top_items || availTrendItems).slice(0, 3);
      });
      if (res.plan?.length) {
        setOvItem(res.plan[0].item_id);
        setOvQty(res.plan[0].recommended_qty);
      }
      refreshSavedList(false);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const refreshWithControls = async (
    nextDate,
    nextSlot,
    nextEv,
    nextPen,
    nextShelf,
    nextVenue = venueType
  ) => {
    if (!lastPayload) return;
    await runPrediction({
      ...lastPayload,
      save_to_account_name: null,
      cooking_venue_type: nextVenue,
      service_date: nextDate || selDate,
      meal_slot: nextSlot || selSlot,
      event_flag_override: nextEv === 'auto' ? null : Number(nextEv),
      shortage_penalty_override: Number(nextPen),
      shelf_life_hours_override: Number(nextShelf),
    });
  };

  const handleSaveCalendarEvent = async (e) => {
    e.preventDefault();
    setCalStatus('');
    try {
      const res = await api.saveEvent(token, {
        service_date: calDate,
        event_name: calName,
        event_flag: Number(calFlag),
        day_type: calDayType,
        notes: calNotes,
      });
      setCalStatus(
        `${res.event.event_flag === 1 ? 'Planned' : 'Cancelled'} "${res.event.event_name}" on ${res.event.service_date} (observed history kept untouched).`
      );
      refreshEvents();
      if (lastPayload) {
        setSelDate(res.event.service_date);
        setEventOverride('auto');
        await refreshWithControls(
          res.event.service_date,
          selSlot,
          'auto',
          penaltyValue,
          shelfLifeValue
        );
      }
    } catch (err) {
      setCalStatus(`Could not save event: ${err.message}`);
    }
  };

  const handleToggleEventFlag = async (ev) => {
    try {
      const nextFlag = Number(ev.event_flag) === 1 ? 0 : 1;
      await api.saveEvent(token, {
        event_id: ev.id,
        service_date: ev.service_date,
        event_name: ev.event_name,
        event_flag: nextFlag,
        day_type: ev.day_type,
        notes: ev.notes || '',
      });
      refreshEvents();
      setCalStatus(`Updated "${ev.event_name}" on ${ev.service_date} to ${nextFlag === 1 ? 'Planned' : 'Cancelled'}.`);
      if (lastPayload) {
        setSelDate(ev.service_date);
        setEventOverride('auto');
        await refreshWithControls(ev.service_date, selSlot, 'auto', penaltyValue, shelfLifeValue);
      }
    } catch (err) {
      setCalStatus(`Could not update event: ${err.message}`);
    }
  };

  const handleDeleteCalendarEvent = async (eventId) => {
    try {
      await api.deleteEvent(token, eventId);
      refreshEvents();
    } catch (err) {
      setCalStatus(`Could not remove event: ${err.message}`);
    }
  };

  const handleSaveOverride = async (e) => {
    e.preventDefault();
    if (!result) return;
    const itemObj = result.plan.find((p) => p.item_id === ovItem) || result.plan[0];
    try {
      const res = await api.saveOverride(token, {
        source_cache_key: result.cache_key,
        service_date: result.selected_date,
        meal_slot: result.selected_slot,
        item_id: itemObj.item_id,
        recommended_qty: itemObj.recommended_qty,
        overridden_qty: Number(ovQty),
        point_forecast: itemObj.orchestra_prediction,
        reason: ovReason,
        shortage_penalty: Number(penaltyValue),
      });
      setOvStatus(
        `Saved kitchen count (${res.tradeoff.overridden_qty} servings vs suggested ${res.tradeoff.recommended_qty}). Cost difference: ${result.currency} ${res.tradeoff.expected_cost_delta >= 0 ? '+' : ''}${res.tradeoff.expected_cost_delta}.`
      );
    } catch (err) {
      setOvStatus(`Could not save: ${err.message}`);
    }
  };

  const lineChartData = useMemo(() => {
    if (!result?.charts?.daily_trend) return [];
    const byDate = new Map();
    for (const row of result.charts.daily_trend) {
      if (!byDate.has(row.service_date)) {
        byDate.set(row.service_date, { service_date: row.service_date });
      }
      const obj = byDate.get(row.service_date);
      obj[row.item_id] = row.units_sold;
      if (row.is_censored) obj._censored = true;
    }
    return Array.from(byDate.values());
  }, [result]);

  const friendlyMetricRows = useMemo(() => {
    if (!result?.orchestra?.model_metrics) return [];
    return result.orchestra.model_metrics.map((m) => ({
      ...m,
      displayName: friendlyModelName(m.model),
      displayFamily: friendlyFamilyName(m.model, m.family),
      isCombined: m.model === 'Model_Orchestra_Combined',
    }));
  }, [result]);

  const friendlyPolicyRows = useMemo(() => {
    if (!result?.orchestra?.three_policy_summary) return [];
    return result.orchestra.three_policy_summary.map((row) => ({
      ...row,
      policyLabel: POLICY_LABELS[row.policy] || row.policy,
    }));
  }, [result]);

  const activeProfile = profiles[canteenType];
  const allWarnings = useMemo(() => {
    if (!result?.plan) return [];
    const set = new Set();
    for (const p of result.plan) {
      for (const w of p.safety_warnings || []) {
        if (!w.includes('Using example')) set.add(w);
      }
    }
    return Array.from(set);
  }, [result]);

  const totalWasteCost = useMemo(
    () => (result?.plan || []).reduce((acc, p) => acc + (p.expected_waste_cost || 0), 0),
    [result]
  );
  const totalShortageCost = useMemo(
    () => (result?.plan || []).reduce((acc, p) => acc + (p.expected_shortage_cost || 0), 0),
    [result]
  );

  return (
    <div className="container section-compact">
      {/* Stage 1: Venue Type & Three Clean Data Choices */}
      <div className="card" style={{ marginBottom: '1.5rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem', marginBottom: '1rem' }}>
          <div>
            <h2 style={{ margin: 0, fontSize: '1.3rem' }}>1. Choose Your Kitchen Type &amp; Data</h2>
            <p style={{ margin: '0.2rem 0 0', fontSize: '0.88rem', color: 'var(--ink-secondary)' }}>
              Pick your kitchen style and choose built-in/saved data, upload your file, or add a new dataset to store.
            </p>
          </div>
          {user && <span className="pill pill-yellow">Signed in as {user.full_name}</span>}
        </div>

        <div className="field" style={{ maxWidth: 420, marginBottom: '1rem' }}>
          <label>Your Cooking / Kitchen Type</label>
          <select className="select" value={venueType} onChange={(e) => handleVenueChange(e.target.value)}>
            {Object.keys(VENUE_DEFAULTS).map((v) => (
              <option key={v} value={v}>{v}</option>
            ))}
          </select>
        </div>

        <div className="source-grid">
          <button
            type="button"
            className={`source-tile ${sourceMode === 'existing' ? 'active' : ''}`}
            onClick={() => setSourceMode('existing')}
          >
            <div className="source-tile-title">
              <Database size={17} color="#09090B" /> Use Built-In or Saved Data
            </div>
            <div className="source-tile-desc">
              Pick from 5 full 2,280+ record kitchen datasets or your own saved store records.
            </div>
          </button>

          <button
            type="button"
            className={`source-tile ${sourceMode === 'upload' ? 'active' : ''}`}
            onClick={() => setSourceMode('upload')}
          >
            <div className="source-tile-title">
              <UploadCloud size={17} color="#09090B" /> Upload Dataset
            </div>
            <div className="source-tile-desc">
              Upload your sales sheet and match columns automatically.
            </div>
          </button>

          <button
            type="button"
            className={`source-tile ${sourceMode === 'builder' ? 'active' : ''}`}
            onClick={() => setSourceMode('builder')}
          >
            <div className="source-tile-title">
              <PlusCircle size={17} color="#09090B" /> Add New Dataset to Store
            </div>
            <div className="source-tile-desc">
              Create a custom menu schedule tailored to your kitchen, edit counts &amp; save to store.
            </div>
          </button>
        </div>

        {/* Choice 1: Built-in or Saved Data */}
        {sourceMode === 'existing' && (
          <div style={{ display: 'flex', gap: '1rem', alignItems: 'flex-end', flexWrap: 'wrap' }}>
            <div className="field" style={{ flex: 1, minWidth: 280, marginBottom: 0 }}>
              <label>Select Built-In or Saved Dataset</label>
              <select
                className="select"
                value={existingChoice}
                onChange={(e) => setExistingChoice(e.target.value)}
              >
                {savedList.length > 0 && (
                  <optgroup label="Your Saved Store Datasets">
                    {savedList.map((ds) => (
                      <option key={ds.id} value={`saved:${ds.id}`}>
                        {ds.dataset_name} ({ds.row_count} records)
                      </option>
                    ))}
                  </optgroup>
                )}
                <optgroup label="Built-In Starter Datasets (2,280–2,640 records each)">
                  <option value="builtin_campus_canteen">College Campus Canteen (2,520 records · 210 days)</option>
                  <option value="builtin_office_cafeteria">Corporate Tech Park Cafeteria (2,400 records · 200 days)</option>
                  <option value="builtin_hospital_canteen">Hospital &amp; Visitor Canteen (2,640 records · 220 days)</option>
                  <option value="builtin_school_canteen">School Academy Canteen (2,400 records · 240 days)</option>
                  <option value="builtin_hostel_mess">Residential Hostel Mess (2,280 records · 190 days)</option>
                </optgroup>
              </select>
            </div>
            <button className="btn btn-primary btn-lg" onClick={() => runPrediction()} disabled={loading}>
              <Play size={16} /> {loading ? 'Preparing Plan...' : 'Get Cooking Plan'}
            </button>
          </div>
        )}

        {/* Choice 2: Upload Dataset */}
        {sourceMode === 'upload' && (
          <div>
            <div className="field">
              <label>Choose a Spreadsheet File (CSV) from Your Device</label>
              <input className="input" type="file" accept=".csv" onChange={handleFilePick} />
              {uploadName && (
                <div style={{ marginTop: '0.35rem', fontSize: '0.82rem', color: 'var(--ink-secondary)' }}>
                  Selected: <strong>{uploadName}</strong>
                </div>
              )}
            </div>

            {uploadHeaders.length > 0 && (
              <>
                <div className="table-wrap" style={{ marginBottom: '1rem' }}>
                  <table>
                    <thead>
                      <tr>{uploadHeaders.map((h) => <th key={h}>{h}</th>)}</tr>
                    </thead>
                    <tbody>
                      {uploadPreviewRows.map((r, i) => (
                        <tr key={i}>{r.map((val, j) => <td key={j}>{val}</td>)}</tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                {needsMapping && (
                  <div className="card" style={{ background: 'var(--bg-subtle)', marginBottom: '1rem' }}>
                    <h4 style={{ margin: '0 0 0.7rem' }}>Match Your Columns</h4>
                    <div className="grid-4">
                      <div className="field">
                        <label>Date Column *</label>
                        <select className="select" value={mapping.date_col} onChange={(e) => setMapping({ ...mapping, date_col: e.target.value })}>
                          {uploadHeaders.map((h) => <option key={h}>{h}</option>)}
                        </select>
                      </div>
                      <div className="field">
                        <label>Dish Name Column *</label>
                        <select className="select" value={mapping.item_col} onChange={(e) => setMapping({ ...mapping, item_col: e.target.value })}>
                          {uploadHeaders.map((h) => <option key={h}>{h}</option>)}
                        </select>
                      </div>
                      <div className="field">
                        <label>Plates Sold Column *</label>
                        <select className="select" value={mapping.sold_col} onChange={(e) => setMapping({ ...mapping, sold_col: e.target.value })}>
                          {uploadHeaders.map((h) => <option key={h}>{h}</option>)}
                        </select>
                      </div>
                      <div className="field">
                        <label>Meal Time Column</label>
                        <select className="select" value={mapping.slot_col} onChange={(e) => setMapping({ ...mapping, slot_col: e.target.value })}>
                          <option>(Auto: Lunch)</option>
                          {uploadHeaders.map((h) => <option key={h}>{h}</option>)}
                        </select>
                      </div>
                    </div>
                  </div>
                )}

                <div style={{ display: 'flex', gap: '1rem', alignItems: 'flex-end', flexWrap: 'wrap' }}>
                  <div className="field" style={{ flex: 1, minWidth: 240, marginBottom: 0 }}>
                    <label>Save to Your Store As (optional)</label>
                    <input
                      className="input"
                      value={saveUploadName}
                      onChange={(e) => setSaveUploadName(e.target.value)}
                      placeholder="My Canteen Sales Sheet"
                    />
                  </div>
                  <button className="btn btn-primary btn-lg" onClick={() => runPrediction()} disabled={loading}>
                    <Play size={16} /> {loading ? 'Preparing Plan...' : 'Upload & Get Cooking Plan'}
                  </button>
                </div>
              </>
            )}
          </div>
        )}

        {/* Choice 3: Add New Dataset to Store */}
        {sourceMode === 'builder' && (
          <div>
            <div className="grid-2" style={{ marginBottom: '1rem' }}>
              <div className="field">
                <label>Menu Style Template</label>
                <select className="select" value={canteenType} onChange={(e) => setCanteenType(e.target.value)}>
                  {Object.keys(profiles).map((p) => <option key={p}>{p}</option>)}
                </select>
              </div>
              <div className="field">
                <label>About how many meals do you serve per day?</label>
                <input
                  className="input"
                  type="number"
                  min={50}
                  max={5000}
                  step={50}
                  value={footfall}
                  onChange={(e) => setFootfall(e.target.value)}
                />
              </div>
            </div>

            {activeProfile && (
              <div className="grid-2" style={{ marginBottom: '1rem' }}>
                <div className="card" style={{ background: 'var(--bg-subtle)' }}>
                  <strong style={{ fontSize: '0.9rem' }}>How to Keep Simple Daily Records</strong>
                  <ul style={{ margin: '0.5rem 0 0', paddingLeft: '1.1rem', fontSize: '0.84rem', color: 'var(--ink-secondary)' }}>
                    {activeProfile.logging_checklist.map((tip, i) => <li key={i} style={{ marginBottom: '0.3rem' }}>{tip}</li>)}
                  </ul>
                </div>
                <div className="card" style={{ background: 'var(--yellow-soft)', borderColor: '#FDE047' }}>
                  <strong style={{ fontSize: '0.9rem', color: '#09090B' }}>Helpful Tips for {canteenType}</strong>
                  <p style={{ margin: '0.4rem 0', fontSize: '0.84rem', color: '#27272A' }}>
                    <strong>Cooking Tip:</strong> {activeProfile.batch_strategy}
                  </p>
                  <ul style={{ margin: '0.3rem 0 0', paddingLeft: '1.1rem', fontSize: '0.84rem', color: '#27272A' }}>
                    {activeProfile.waste_tips.map((t, i) => <li key={i}>{t}</li>)}
                  </ul>
                </div>
              </div>
            )}

            <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap', marginBottom: '1rem' }}>
              <button type="button" className="btn btn-secondary" onClick={handleGenerateTemplate}>
                <PlusCircle size={16} /> Create 14-Day Starter Table
              </button>
              {builderCsvText && (
                <a
                  className="btn btn-secondary"
                  href={`data:text/csv;charset=utf-8,${encodeURIComponent(builderCsvText)}`}
                  download="my_canteen_records.csv"
                >
                  <Download size={16} /> Download Copy
                </a>
              )}
            </div>

            {builderRows.length > 0 && (
              <>
                <p style={{ fontSize: '0.84rem', color: 'var(--ink-secondary)', margin: '0 0 0.5rem' }}>
                  Adjust your daily cooked &amp; sold numbers below (leftovers update automatically), then save it to your store:
                </p>
                <div className="table-wrap" style={{ marginBottom: '1rem' }}>
                  <table>
                    <thead>
                      <tr>
                        <th>Date</th>
                        <th>Meal Time</th>
                        <th>Dish</th>
                        <th>Cooked</th>
                        <th>Sold</th>
                        <th>Leftover</th>
                        <th>Special Day (0/1)</th>
                      </tr>
                    </thead>
                    <tbody>
                      {builderRows.map((row, idx) => (
                        <tr key={idx}>
                          <td className="mono">{row.service_date}</td>
                          <td>{row.meal_slot}</td>
                          <td>{row.item_id}</td>
                          <td>
                            <input
                              className="input mono"
                              style={{ width: 80, padding: '0.25rem 0.45rem' }}
                              type="number"
                              min={0}
                              value={row.units_prepared}
                              onChange={(e) => handleBuilderCellEdit(idx, 'units_prepared', Number(e.target.value))}
                            />
                          </td>
                          <td>
                            <input
                              className="input mono"
                              style={{ width: 80, padding: '0.25rem 0.45rem' }}
                              type="number"
                              min={0}
                              value={row.units_sold}
                              onChange={(e) => handleBuilderCellEdit(idx, 'units_sold', Number(e.target.value))}
                            />
                          </td>
                          <td className="mono">{row.leftover_units}</td>
                          <td>
                            <input
                              className="input mono"
                              style={{ width: 60, padding: '0.25rem 0.45rem' }}
                              type="number"
                              min={0}
                              max={1}
                              value={row.event_flag}
                              onChange={(e) => handleBuilderCellEdit(idx, 'event_flag', Number(e.target.value))}
                            />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <div style={{ display: 'flex', gap: '0.8rem', alignItems: 'flex-end', flexWrap: 'wrap' }}>
                  <div className="field" style={{ flex: 1, minWidth: 240, marginBottom: 0 }}>
                    <label>Name for Your Store Dataset</label>
                    <input className="input" value={saveBuilderName} onChange={(e) => setSaveBuilderName(e.target.value)} />
                  </div>
                  <button type="button" className="btn btn-secondary btn-lg" onClick={handleSaveToStoreOnly} disabled={loading}>
                    <Database size={16} /> Save to Store Only
                  </button>
                  <button className="btn btn-primary btn-lg" onClick={() => runPrediction()} disabled={loading}>
                    <Play size={16} /> {loading ? 'Saving & Planning...' : 'Save to Store & Get Plan'}
                  </button>
                </div>

                {saveSuccessMsg && (
                  <div className="alert alert-info" style={{ marginTop: '0.9rem', marginBottom: 0 }}>
                    <CheckCircle2 size={16} /> <span>{saveSuccessMsg}</span>
                  </div>
                )}
              </>
            )}
          </div>
        )}

        {error && <div className="alert alert-error" style={{ marginTop: '1rem', marginBottom: 0 }}>{error}</div>}
      </div>

      {/* Stage 2: Clean Results Dashboard */}
      {result && (
        <div>
          {result.orchestra.used_lightweight_fallback && (
            <div className="alert alert-warn">
              <AlertTriangle size={18} />
              <span>{result.orchestra.fallback_note}</span>
            </div>
          )}

          {result.venue_guidance && (
            <div className="alert alert-info" style={{ justifyContent: 'space-between', alignItems: 'center' }}>
              <span>
                <strong>{result.cooking_venue_type}:</strong> {result.venue_guidance}
              </span>
              {result.active_calendar_event && (
                <span className="pill pill-yellow">
                  Calendar Event: {result.active_calendar_event.event_name} ({result.active_calendar_event.event_flag === 1 ? 'Planned' : 'Cancelled'})
                </span>
              )}
            </div>
          )}

          {allWarnings.length > 0 && (
            <div className="alert alert-warn">
              <AlertTriangle size={18} />
              <div>
                <strong>Freshness &amp; Batch Alert:</strong> {allWarnings[0]}
              </div>
            </div>
          )}

          {/* Top 4 KPIs */}
          <div className="grid-4" style={{ marginBottom: '1.25rem' }}>
            <div className="card">
              <div className="mini-kpi-label">Records &amp; Balance</div>
              <div className="mini-kpi-val mono">{result.summary.total_rows.toLocaleString()} meals</div>
              <div style={{ fontSize: '0.78rem', color: 'var(--ink-secondary)', marginTop: 4 }}>
                {result.summary.reconciliation_pass} balanced · {result.summary.censored_count} early sell-outs ({result.summary.censored_pct}%)
              </div>
            </div>
            <div className="card">
              <div className="mini-kpi-label">Total to Cook ({result.selected_slot})</div>
              <div className="mini-kpi-val mono" style={{ color: '#09090B', background: 'var(--yellow-soft)', display: 'inline-block', padding: '0.1rem 0.45rem', borderRadius: 6 }}>
                {result.plan.reduce((acc, p) => acc + p.recommended_qty, 0).toLocaleString()} plates
              </div>
              <div style={{ fontSize: '0.78rem', color: 'var(--ink-secondary)', marginTop: 4 }}>
                Across {result.plan.length} dishes on {result.selected_date}
              </div>
            </div>
            <div className="card">
              <div className="mini-kpi-label">Waste vs Shortage Cost</div>
              <div className="mini-kpi-val mono">
                {result.currency} {Math.round(totalWasteCost + totalShortageCost).toLocaleString()}
              </div>
              <div style={{ fontSize: '0.78rem', color: 'var(--ink-secondary)', marginTop: 4 }}>
                Waste {result.currency} {Math.round(totalWasteCost)} · Shortage {result.currency} {Math.round(totalShortageCost)}
              </div>
            </div>
            <div className="card">
              <div className="mini-kpi-label">Typical Accuracy</div>
              <div className="mini-kpi-val mono">
                ±
                {(
                  result.orchestra.model_metrics.find((m) => m.model === 'Model_Orchestra_Combined')?.test_mae ??
                  result.orchestra.model_metrics[0]?.test_mae ??
                  '—'
                )}{' '}
                plates
              </div>
              <div style={{ fontSize: '0.78rem', color: 'var(--ink-secondary)', marginTop: 4 }}>
                Combined from {Object.keys(result.orchestra.weights).length} smart checks
              </div>
            </div>
          </div>

          {/* Interactive Scenario Simulator Bar (AT-02, AT-03, CP-5 live controls) */}
          <div className="card" style={{ marginBottom: '1.25rem' }}>
            <div style={{ fontSize: '0.82rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: '0.75rem', color: 'var(--ink-muted)' }}>
              Live Scenario Simulator — Adjust Event, Shortage Cost, or Freshness Limit
            </div>
            <div className="grid-4" style={{ alignItems: 'end', marginBottom: '0.85rem' }}>
              <div className="field" style={{ marginBottom: 0 }}>
                <label>Date to Plan</label>
                <select
                  className="select"
                  value={selDate}
                  onChange={(e) => {
                    setSelDate(e.target.value);
                    refreshWithControls(e.target.value, selSlot, eventOverride, penaltyValue, shelfLifeValue);
                  }}
                >
                  {result.dates.map((d) => <option key={d}>{d}</option>)}
                </select>
              </div>
              <div className="field" style={{ marginBottom: 0 }}>
                <label>Meal Time</label>
                <select
                  className="select"
                  value={selSlot}
                  onChange={(e) => {
                    setSelSlot(e.target.value);
                    refreshWithControls(selDate, e.target.value, eventOverride, penaltyValue, shelfLifeValue);
                  }}
                >
                  {result.slots.map((s) => <option key={s}>{s}</option>)}
                </select>
              </div>
              <div className="field" style={{ marginBottom: 0 }}>
                <label>Event Scenario</label>
                <select
                  className="select"
                  value={eventOverride}
                  onChange={(e) => {
                    setEventOverride(e.target.value);
                    refreshWithControls(selDate, selSlot, e.target.value, penaltyValue, shelfLifeValue);
                  }}
                >
                  <option value="auto">Use Calendar / Saved Schedule</option>
                  <option value="1">Event Planned (Busy Crowd)</option>
                  <option value="0">Event Cancelled (Regular Day)</option>
                </select>
              </div>
              <div className="field" style={{ marginBottom: 0 }}>
                <label>Shortage Penalty: <strong className="mono">{result.currency} {penaltyValue}</strong> / plate</label>
                <input
                  type="range"
                  min={10}
                  max={150}
                  step={5}
                  value={penaltyValue}
                  onChange={(e) => setPenaltyValue(Number(e.target.value))}
                  onMouseUp={() => refreshWithControls(selDate, selSlot, eventOverride, penaltyValue, shelfLifeValue)}
                  onTouchEnd={() => refreshWithControls(selDate, selSlot, eventOverride, penaltyValue, shelfLifeValue)}
                  onKeyUp={() => refreshWithControls(selDate, selSlot, eventOverride, penaltyValue, shelfLifeValue)}
                  style={{ width: '100%', accentColor: '#EAB308' }}
                />
              </div>
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: '1.25rem', flexWrap: 'wrap', paddingTop: '0.65rem', borderTop: '1px solid var(--border)' }}>
              <div style={{ flex: 1, minWidth: 260 }}>
                <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.25rem' }}>
                  Food Freshness / Perishability Limit: <span className="mono">{shelfLifeValue} hours</span>
                </label>
                <input
                  type="range"
                  min={1.5}
                  max={6.0}
                  step={0.5}
                  value={shelfLifeValue}
                  onChange={(e) => setShelfLifeValue(Number(e.target.value))}
                  onMouseUp={() => refreshWithControls(selDate, selSlot, eventOverride, penaltyValue, shelfLifeValue)}
                  onTouchEnd={() => refreshWithControls(selDate, selSlot, eventOverride, penaltyValue, shelfLifeValue)}
                  onKeyUp={() => refreshWithControls(selDate, selSlot, eventOverride, penaltyValue, shelfLifeValue)}
                  style={{ width: '100%', accentColor: '#09090B' }}
                />
              </div>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => refreshWithControls(selDate, selSlot, eventOverride, penaltyValue, shelfLifeValue)}
              >
                Apply Simulator Changes
              </button>
            </div>
          </div>

          {/* Dashboard Tabs */}
          <div className="tab-bar">
            <button className={`tab-btn ${activeTab === 'prep' ? 'active' : ''}`} onClick={() => setActiveTab('prep')}>
              Today&apos;s Cooking Plan &amp; Override
            </button>
            <button className={`tab-btn ${activeTab === 'calendar' ? 'active' : ''}`} onClick={() => setActiveTab('calendar')}>
              Event Calendar &amp; Simulator
            </button>
            <button className={`tab-btn ${activeTab === 'checkpoints' ? 'active' : ''}`} onClick={() => setActiveTab('checkpoints')}>
              Acceptance Tests &amp; Checkpoints
            </button>
            <button className={`tab-btn ${activeTab === 'orchestra' ? 'active' : ''}`} onClick={() => setActiveTab('orchestra')}>
              How Checks Compare
            </button>
            <button className={`tab-btn ${activeTab === 'charts' ? 'active' : ''}`} onClick={() => setActiveTab('charts')}>
              Sales Trends &amp; Reports
            </button>
          </div>

          {/* TAB 1: TODAY'S COOKING PLAN & MANAGER OVERRIDE */}
          {activeTab === 'prep' && (
            <div className="grid-2" style={{ gridTemplateColumns: '1.35fr 0.65fr' }}>
              <div>
                <div className="table-wrap" style={{ marginBottom: '1.25rem' }}>
                  <table>
                    <thead>
                      <tr>
                        <th>Dish</th>
                        <th>Expected Sales</th>
                        <th>Likely Range</th>
                        <th>Sell-Out Risk</th>
                        <th>Cook Qty</th>
                        <th>Waste ({result.currency})</th>
                        <th>Shortage ({result.currency})</th>
                        <th>Total ({result.currency})</th>
                      </tr>
                    </thead>
                    <tbody>
                      {result.plan.map((p) => (
                        <tr key={p.item_id}>
                          <td><strong>{p.item_id}</strong></td>
                          <td className="mono">{p.orchestra_prediction}</td>
                          <td className="mono">{p.pi_lower} – {p.pi_upper}</td>
                          <td>
                            <span className={`pill ${p.stockout_risk_label === 'High' ? 'pill-danger' : p.stockout_risk_label === 'Moderate' ? 'pill-warn' : 'pill-success'}`}>
                              {(p.stockout_risk_prob * 100).toFixed(0)}% ({p.stockout_risk_label})
                            </span>
                          </td>
                          <td className="mono" style={{ fontWeight: 800, color: '#09090B', background: 'var(--yellow-soft)', fontSize: '1rem' }}>
                            {p.recommended_qty}
                          </td>
                          <td className="mono">{p.expected_waste_cost}</td>
                          <td className="mono">{p.expected_shortage_cost}</td>
                          <td className="mono"><strong>{p.expected_total_cost}</strong></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <div className="grid-2">
                  <div className="card">
                    <h3 style={{ margin: '0 0 0.25rem', fontSize: '1.02rem' }}>Expected Sales vs Suggested Cook Qty</h3>
                    <p style={{ margin: '0 0 1rem', fontSize: '0.82rem', color: 'var(--ink-secondary)' }}>
                      Yellow bars include cost-balanced safety buffer &amp; kitchen batch steps.
                    </p>
                    <div style={{ width: '100%', height: 270 }}>
                      <ResponsiveContainer>
                        <BarChart data={result.plan} margin={{ top: 10, right: 10, left: 0, bottom: 10 }}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#E4E4E7" vertical={false} />
                          <XAxis dataKey="item_id" tick={{ fontSize: 11, fill: '#3F3F46' }} />
                          <YAxis tick={{ fontSize: 11, fill: '#3F3F46' }} />
                          <Tooltip />
                          <Legend />
                          <Bar dataKey="orchestra_prediction" name="Expected Sales" fill="#18181B" radius={[6, 6, 0, 0]} />
                          <Bar dataKey="recommended_qty" name="Cook Qty" fill="#FACC15" radius={[6, 6, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>

                  <div className="card">
                    <h3 style={{ margin: '0 0 0.25rem', fontSize: '1.02rem' }}>Waste Cost vs Missed-Order Cost</h3>
                    <p style={{ margin: '0 0 1rem', fontSize: '0.82rem', color: 'var(--ink-secondary)' }}>
                      Shows expected leftover cost versus lost-sales cost for each dish.
                    </p>
                    <div style={{ width: '100%', height: 270 }}>
                      <ResponsiveContainer>
                        <BarChart data={result.plan} margin={{ top: 10, right: 10, left: 0, bottom: 10 }}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#E4E4E7" vertical={false} />
                          <XAxis dataKey="item_id" tick={{ fontSize: 11, fill: '#3F3F46' }} />
                          <YAxis tick={{ fontSize: 11, fill: '#3F3F46' }} />
                          <Tooltip />
                          <Legend />
                          <Bar dataKey="expected_waste_cost" name="Waste Cost" fill="#71717A" radius={[6, 6, 0, 0]} />
                          <Bar dataKey="expected_shortage_cost" name="Missed-Order Cost" fill="#DC2626" radius={[6, 6, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                </div>
              </div>

              <div className="card" style={{ alignSelf: 'start' }}>
                <h3 style={{ margin: '0 0 0.4rem', fontSize: '1.08rem', display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
                  <Sliders size={18} color="#09090B" /> Manager Override
                </h3>
                <p style={{ margin: '0 0 1rem', fontSize: '0.85rem', color: 'var(--ink-secondary)' }}>
                  Adjust the final cooking quantity for any dish without changing historical records, and preview the cost impact.
                </p>

                <form onSubmit={handleSaveOverride}>
                  <div className="field">
                    <label>Dish</label>
                    <select
                      className="select"
                      value={ovItem}
                      onChange={(e) => {
                        setOvItem(e.target.value);
                        const match = result.plan.find((x) => x.item_id === e.target.value);
                        if (match) setOvQty(match.recommended_qty);
                      }}
                    >
                      {result.plan.map((p) => <option key={p.item_id}>{p.item_id}</option>)}
                    </select>
                  </div>
                  <div className="field">
                    <label>Final Kitchen Quantity</label>
                    <input className="input mono" type="number" min={0} max={500} value={ovQty} onChange={(e) => setOvQty(e.target.value)} />
                  </div>
                  <div className="field">
                    <label>Reason (optional)</label>
                    <input className="input" value={ovReason} onChange={(e) => setOvReason(e.target.value)} placeholder="e.g., Sports day visitors" />
                  </div>
                  <button className="btn btn-primary" type="submit" style={{ width: '100%' }}>
                    <CheckCircle2 size={16} /> Save Kitchen Override
                  </button>
                </form>

                {ovStatus && <div className="alert alert-info" style={{ marginTop: '0.9rem', marginBottom: 0 }}>{ovStatus}</div>}
              </div>
            </div>
          )}

          {/* TAB 2: EVENT CALENDAR & SCENARIO SIMULATOR */}
          {activeTab === 'calendar' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
              <div className="grid-2">
                <div className="card">
                  <h3 style={{ margin: '0 0 0.35rem', fontSize: '1.08rem', display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
                    <CalendarDays size={18} color="#09090B" /> Add Event to Calendar
                  </h3>
                  <p style={{ margin: '0 0 1rem', fontSize: '0.84rem', color: 'var(--ink-secondary)' }}>
                    Schedule or cancel an event on any date. Historical observed sales remain untouched.
                  </p>
                  <form onSubmit={handleSaveCalendarEvent}>
                    <div className="grid-2">
                      <div className="field">
                        <label>Event Date</label>
                        <input className="input mono" type="date" value={calDate} onChange={(e) => setCalDate(e.target.value)} required />
                      </div>
                      <div className="field">
                        <label>Status</label>
                        <select className="select" value={calFlag} onChange={(e) => setCalFlag(Number(e.target.value))}>
                          <option value={1}>Planned Event (Busy)</option>
                          <option value={0}>Cancelled Event (Normal)</option>
                        </select>
                      </div>
                    </div>
                    <div className="grid-2">
                      <div className="field">
                        <label>Event Title</label>
                        <input className="input" value={calName} onChange={(e) => setCalName(e.target.value)} placeholder="e.g., Tech Symposium / Banquet" required />
                      </div>
                      <div className="field">
                        <label>Day Type</label>
                        <select className="select" value={calDayType} onChange={(e) => setCalDayType(e.target.value)}>
                          <option value="normal_day">Normal Day</option>
                          <option value="weekend">Weekend</option>
                          <option value="exam_day">Exam Day</option>
                          <option value="holiday">Holiday</option>
                        </select>
                      </div>
                    </div>
                    <div className="field">
                      <label>Notes (optional)</label>
                      <input className="input" value={calNotes} onChange={(e) => setCalNotes(e.target.value)} placeholder="Expected extra guests or change details" />
                    </div>
                    <button className="btn btn-primary" type="submit">
                      <PlusCircle size={16} /> Save Event &amp; Update Plan
                    </button>
                  </form>
                  {calStatus && <div className="alert alert-info" style={{ marginTop: '0.9rem', marginBottom: 0 }}>{calStatus}</div>}
                </div>

                <div className="card">
                  <h3 style={{ margin: '0 0 0.35rem', fontSize: '1.08rem' }}>Saved Event Calendar</h3>
                  <p style={{ margin: '0 0 1rem', fontSize: '0.84rem', color: 'var(--ink-secondary)' }}>
                    Toggle any planned event to cancelled to test how kitchen quantities adapt automatically.
                  </p>
                  {calendarEvents.length === 0 ? (
                    <div className="alert alert-info">No events added yet. Use the form on the left to schedule or test a date.</div>
                  ) : (
                    <div className="table-wrap">
                      <table>
                        <thead>
                          <tr>
                            <th>Date</th>
                            <th>Event</th>
                            <th>Status</th>
                            <th>Actions</th>
                          </tr>
                        </thead>
                        <tbody>
                          {calendarEvents.map((ev) => (
                            <tr key={ev.id}>
                              <td className="mono">{ev.service_date}</td>
                              <td>
                                <strong>{ev.event_name}</strong>
                                <div style={{ fontSize: '0.76rem', color: 'var(--ink-secondary)' }}>{ev.day_type}</div>
                              </td>
                              <td>
                                <span className={`pill ${ev.event_flag === 1 ? 'pill-yellow' : 'pill-dark'}`}>
                                  {ev.event_flag === 1 ? 'Planned' : 'Cancelled'}
                                </span>
                              </td>
                              <td>
                                <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
                                  <button type="button" className="btn btn-secondary" style={{ padding: '0.3rem 0.6rem', fontSize: '0.78rem' }} onClick={() => handleToggleEventFlag(ev)}>
                                    {ev.event_flag === 1 ? 'Cancel' : 'Re-Plan'}
                                  </button>
                                  <button type="button" className="btn btn-secondary" style={{ padding: '0.3rem 0.55rem' }} onClick={() => handleDeleteCalendarEvent(ev.id)} aria-label="Delete event">
                                    <Trash2 size={14} />
                                  </button>
                                </div>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              </div>

              {/* Quick Scenario Simulator Proof Cards */}
              {result.acceptance_checks && (
                <div className="grid-2">
                  <div className="card">
                    <h4 style={{ margin: '0 0 0.35rem' }}>Scenario Simulation: Planned vs Cancelled Event ({result.acceptance_checks.at02_event_cancellation.item_id})</h4>
                    <p style={{ margin: '0 0 0.85rem', fontSize: '0.84rem', color: 'var(--ink-secondary)' }}>
                      Live comparison showing how cancelling a scheduled event updates expected sales and recommended cooking volume.
                    </p>
                    <div className="grid-2">
                      <div className="card" style={{ background: 'var(--yellow-soft)', borderColor: '#FACC15' }}>
                        <div className="mini-kpi-label">When Event Is Planned</div>
                        <div className="mini-kpi-val mono">{result.acceptance_checks.at02_event_cancellation.planned_qty} plates</div>
                        <div style={{ fontSize: '0.8rem', color: 'var(--ink-secondary)' }}>
                          Expected sales: {result.acceptance_checks.at02_event_cancellation.planned_forecast}
                        </div>
                      </div>
                      <div className="card" style={{ background: 'var(--bg-subtle)' }}>
                        <div className="mini-kpi-label">When Event Is Cancelled</div>
                        <div className="mini-kpi-val mono">{result.acceptance_checks.at02_event_cancellation.cancelled_qty} plates</div>
                        <div style={{ fontSize: '0.8rem', color: 'var(--ink-secondary)' }}>
                          Expected sales: {result.acceptance_checks.at02_event_cancellation.cancelled_forecast}
                        </div>
                      </div>
                    </div>
                  </div>

                  <div className="card">
                    <h4 style={{ margin: '0 0 0.35rem' }}>Scenario Simulation: Shortage Penalty Impact ({result.acceptance_checks.at03_shortage_penalty_shift.item_id})</h4>
                    <p style={{ margin: '0 0 0.85rem', fontSize: '0.84rem', color: 'var(--ink-secondary)' }}>
                      Raising the missed-order penalty increases cooking buffer and shifts waste vs shortage cost trade-off.
                    </p>
                    <div className="table-wrap">
                      <table>
                        <thead>
                          <tr>
                            <th>Penalty ({result.currency})</th>
                            <th>Cook Qty</th>
                            <th>Waste Cost</th>
                            <th>Shortage Cost</th>
                            <th>Total Cost</th>
                          </tr>
                        </thead>
                        <tbody>
                          {result.acceptance_checks.at03_shortage_penalty_shift.scenarios.map((sc) => (
                            <tr key={sc.shortage_penalty}>
                              <td className="mono"><strong>{result.currency} {sc.shortage_penalty}</strong></td>
                              <td className="mono" style={{ background: 'var(--yellow-soft)', fontWeight: 700 }}>{sc.recommended_qty}</td>
                              <td className="mono">{sc.expected_waste_cost}</td>
                              <td className="mono">{sc.expected_shortage_cost}</td>
                              <td className="mono">{sc.expected_total_cost}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* TAB 3: ACCEPTANCE TESTS & MENTOR CHECKPOINTS (CP-1 .. CP-5 & AT-01 .. AT-03) */}
          {activeTab === 'checkpoints' && result.acceptance_checks && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
              <div className="card">
                <h3 style={{ margin: '0 0 0.3rem', fontSize: '1.1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                  <ClipboardCheck size={20} color="#09090B" /> Compulsory Acceptance Tests (Live Verification)
                </h3>
                <p style={{ margin: '0 0 1rem', fontSize: '0.85rem', color: 'var(--ink-secondary)' }}>
                  Automatically verified against your currently selected dataset and venue configuration.
                </p>

                <div className="grid-3">
                  <div className="card" style={{ background: 'var(--bg-subtle)' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
                      <strong>AT-01: Early Sell-Out Detection</strong>
                      <span className={`pill ${result.acceptance_checks.at01_sellout_detection.passed ? 'pill-success' : 'pill-warn'}`}>
                        {result.acceptance_checks.at01_sellout_detection.passed ? 'Verified' : 'Check Data'}
                      </span>
                    </div>
                    <p style={{ margin: 0, fontSize: '0.84rem', color: 'var(--ink-secondary)' }}>
                      Detected <strong>{result.acceptance_checks.at01_sellout_detection.detected_sellout_rows}</strong> sell-out meals ({result.acceptance_checks.at01_sellout_detection.detected_sellout_pct}%), led by <strong>{result.acceptance_checks.at01_sellout_detection.top_sellout_item}</strong>. Sold-out rows are excluded from lower average training so demand is never underestimated.
                    </p>
                  </div>

                  <div className="card" style={{ background: 'var(--bg-subtle)' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
                      <strong>AT-02: Planned Event Cancelled</strong>
                      <span className={`pill ${result.acceptance_checks.at02_event_cancellation.passed ? 'pill-success' : 'pill-warn'}`}>
                        {result.acceptance_checks.at02_event_cancellation.passed ? 'Verified' : 'Check'}
                      </span>
                    </div>
                    <p style={{ margin: 0, fontSize: '0.84rem', color: 'var(--ink-secondary)' }}>
                      For <strong>{result.acceptance_checks.at02_event_cancellation.item_id}</strong>: Planned = <strong>{result.acceptance_checks.at02_event_cancellation.planned_qty}</strong> plates (forecast {result.acceptance_checks.at02_event_cancellation.planned_forecast}) vs Cancelled = <strong>{result.acceptance_checks.at02_event_cancellation.cancelled_qty}</strong> plates (forecast {result.acceptance_checks.at02_event_cancellation.cancelled_forecast}).
                    </p>
                  </div>

                  <div className="card" style={{ background: 'var(--bg-subtle)' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
                      <strong>AT-03: Shortage Penalty Change</strong>
                      <span className={`pill ${result.acceptance_checks.at03_shortage_penalty_shift.passed ? 'pill-success' : 'pill-warn'}`}>
                        {result.acceptance_checks.at03_shortage_penalty_shift.passed ? 'Verified' : 'Check'}
                      </span>
                    </div>
                    <p style={{ margin: 0, fontSize: '0.84rem', color: 'var(--ink-secondary)' }}>
                      For <strong>{result.acceptance_checks.at03_shortage_penalty_shift.item_id}</strong>: Raising penalty from {result.currency} 15 to {result.currency} 95 shifts cooking quantity from <strong>{result.acceptance_checks.at03_shortage_penalty_shift.scenarios[0]?.recommended_qty}</strong> to <strong>{result.acceptance_checks.at03_shortage_penalty_shift.scenarios[2]?.recommended_qty}</strong> plates.
                    </p>
                  </div>
                </div>
              </div>

              <div className="grid-2">
                <div className="card">
                  <h4 style={{ margin: '0 0 0.75rem' }}>Checkpoints Overview (CP-1 to CP-5)</h4>
                  <div style={{ display: 'grid', gap: '0.7rem', fontSize: '0.86rem' }}>
                    <div style={{ padding: '0.65rem 0.85rem', border: '1px solid var(--border)', borderRadius: 10 }}>
                      <strong>CP-1 · Inventory Balance &amp; Sell-Out Days:</strong> {result.summary.reconciliation_pass} balanced records ({result.summary.reconciliation_fail} issues), {result.summary.censored_count} sell-out rows flagged.
                    </div>
                    <div style={{ padding: '0.65rem 0.85rem', border: '1px solid var(--border)', borderRadius: 10 }}>
                      <strong>CP-2 · Event Calendar &amp; Original Records:</strong> {calendarEvents.length} saved calendar event(s); historical cooked/sold records remain strictly untouched.
                    </div>
                    <div style={{ padding: '0.65rem 0.85rem', border: '1px solid var(--border)', borderRadius: 10 }}>
                      <strong>CP-3 · Accuracy, Intervals &amp; Per-Item Errors:</strong> {result.orchestra.per_item_errors?.length || 0} dishes evaluated with 80% safe low–high demand ranges.
                    </div>
                    <div style={{ padding: '0.65rem 0.85rem', border: '1px solid var(--border)', borderRadius: 10 }}>
                      <strong>CP-4 · Waste vs Missed-Order Decisions:</strong> Expected Waste {result.currency} {Math.round(totalWasteCost)} vs Shortage {result.currency} {Math.round(totalShortageCost)} across current slot.
                    </div>
                    <div style={{ padding: '0.65rem 0.85rem', border: '1px solid var(--border)', borderRadius: 10, background: 'var(--yellow-soft)' }}>
                      <strong>CP-5 · Live Freshness &amp; Penalty Tuning:</strong> Currently using <strong>{shelfLifeValue}h</strong> freshness cap &amp; <strong>{result.currency} {penaltyValue}</strong> shortage penalty (adjust anytime in the Simulator bar above).
                    </div>
                  </div>
                </div>

                <div className="card">
                  <h4 style={{ margin: '0 0 0.35rem' }}>CP-3 · Per-Dish Forecast Accuracy (Test Window)</h4>
                  <p style={{ margin: '0 0 0.8rem', fontSize: '0.83rem', color: 'var(--ink-secondary)' }}>
                    Average error per dish across recent unseen days.
                  </p>
                  <div className="table-wrap" style={{ maxHeight: 290, overflowY: 'auto' }}>
                    <table>
                      <thead>
                        <tr>
                          <th>Dish</th>
                          <th>Days Checked</th>
                          <th>Avg Sold</th>
                          <th>Typical Error</th>
                        </tr>
                      </thead>
                      <tbody>
                        {(result.orchestra.per_item_errors || []).map((row) => (
                          <tr key={row.item_id}>
                            <td><strong>{row.item_id}</strong></td>
                            <td className="mono">{row.services_tested}</td>
                            <td className="mono">{row.avg_units_sold}</td>
                            <td className="mono">±{row.mean_abs_error} plates</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* TAB 4: HOW CHECKS COMPARE */}
          {activeTab === 'orchestra' && (
            <div>
              <div className="grid-2" style={{ marginBottom: '1.25rem' }}>
                <div className="card">
                  <h3 style={{ margin: '0 0 0.25rem', fontSize: '1.05rem', display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
                    <Layers size={18} color="#09090B" /> How Checks Were Combined
                  </h3>
                  <p style={{ margin: '0 0 0.9rem', fontSize: '0.84rem', color: 'var(--ink-secondary)' }}>
                    Checks that matched recent daily sales most closely automatically receive more weight.
                    Early sell-out warning accuracy: <strong className="mono">{(result.orchestra.classifier_accuracy * 100).toFixed(1)}%</strong>.
                  </p>
                  <div className="table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>Planning Check</th>
                          <th>Method</th>
                          <th>Recent Error</th>
                          <th>Test Error</th>
                          <th>Share in Plan</th>
                        </tr>
                      </thead>
                      <tbody>
                        {friendlyMetricRows.map((m) => (
                          <tr key={m.model} style={m.isCombined ? { background: 'var(--yellow-soft)', fontWeight: 700 } : {}}>
                            <td>{m.displayName}</td>
                            <td>{m.displayFamily}</td>
                            <td className="mono">{m.val_mae}</td>
                            <td className="mono">{m.test_mae}</td>
                            <td className="mono">{(m.weight * 100).toFixed(1)}%</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>

                <div className="card">
                  <h3 style={{ margin: '0 0 0.25rem', fontSize: '1.05rem' }}>Accuracy Comparison (Smaller Bar Is Better)</h3>
                  <p style={{ margin: '0 0 1rem', fontSize: '0.84rem', color: 'var(--ink-secondary)' }}>
                    Average difference in plates across unseen test days.
                  </p>
                  <div style={{ width: '100%', height: 300 }}>
                    <ResponsiveContainer>
                      <BarChart data={friendlyMetricRows} layout="vertical" margin={{ top: 5, right: 25, left: 30, bottom: 5 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" horizontal={false} />
                        <XAxis type="number" tick={{ fontSize: 12, fill: '#475569' }} />
                        <YAxis dataKey="displayName" type="category" width={150} tick={{ fontSize: 11, fill: '#0F172A' }} />
                        <Tooltip />
                        <Bar dataKey="test_mae" name="Avg Difference (Plates)" radius={[0, 6, 6, 0]}>
                          {friendlyMetricRows.map((entry) => (
                            <Cell
                              key={entry.model}
                              fill={entry.isCombined ? '#FACC15' : '#18181B'}
                            />
                          ))}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              </div>

              <div className="card">
                <h3 style={{ margin: '0 0 0.3rem', fontSize: '1.05rem' }}>Dish-by-Dish Estimates Before Combining</h3>
                <p style={{ margin: '0 0 0.9rem', fontSize: '0.84rem', color: 'var(--ink-secondary)' }}>
                  Compare every check before they are blended into the final Suggested Sales target.
                </p>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Dish</th>
                        {Object.keys(result.plan[0]?.individual_predictions || {}).map((mName) => (
                          <th key={mName}>{friendlyModelName(mName)}</th>
                        ))}
                        <th>Combined Smart Plan</th>
                        <th>Variation</th>
                      </tr>
                    </thead>
                    <tbody>
                      {result.plan.map((p) => (
                        <tr key={p.item_id}>
                          <td><strong>{p.item_id}</strong></td>
                          {Object.entries(p.individual_predictions).map(([k, val]) => (
                            <td key={k} className="mono">{val}</td>
                          ))}
                          <td className="mono" style={{ fontWeight: 800, background: 'var(--yellow-soft)' }}>{p.orchestra_prediction}</td>
                          <td className="mono">±{p.model_spread_std}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {/* TAB 5: SALES TRENDS & REPORTS */}
          {activeTab === 'charts' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
              <div className="card">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '0.85rem', marginBottom: '0.75rem' }}>
                  <div>
                    <h3 style={{ margin: '0 0 0.2rem', fontSize: '1.08rem' }}>1. Daily Plates Sold Over Time</h3>
                    <p style={{ margin: 0, fontSize: '0.85rem', color: 'var(--ink-secondary)' }}>
                      Select all dishes or pick any 1, 2, 3, or more dishes below to compare their daily sales lines.
                    </p>
                  </div>
                  <div style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap' }}>
                    <button
                      type="button"
                      className="btn btn-primary"
                      style={{ padding: '0.35rem 0.75rem', fontSize: '0.78rem' }}
                      onClick={() => setSelectedTrendItems(result.charts.all_items || result.charts.top_items || [])}
                    >
                      Select All ({(result.charts.all_items || result.charts.top_items || []).length})
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary"
                      style={{ padding: '0.35rem 0.75rem', fontSize: '0.78rem' }}
                      onClick={() => setSelectedTrendItems((result.charts.all_items || result.charts.top_items || []).slice(0, 3))}
                    >
                      Top 3
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary"
                      style={{ padding: '0.35rem 0.75rem', fontSize: '0.78rem' }}
                      onClick={() => setSelectedTrendItems((result.charts.all_items || result.charts.top_items || []).slice(0, 2))}
                    >
                      Compare 2
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary"
                      style={{ padding: '0.35rem 0.75rem', fontSize: '0.78rem' }}
                      onClick={() => setSelectedTrendItems((result.charts.all_items || result.charts.top_items || []).slice(0, 1))}
                    >
                      Single Dish
                    </button>
                  </div>
                </div>

                {/* Per-dish toggle filter pills */}
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.45rem', marginBottom: '1rem', padding: '0.65rem 0.75rem', background: 'var(--bg-subtle)', borderRadius: 12, border: '1px solid var(--border)' }}>
                  {(result.charts.all_items || result.charts.top_items || []).map((item, idx) => {
                    const active = selectedTrendItems.includes(item);
                    const color = LINE_COLORS[idx % LINE_COLORS.length];
                    return (
                      <button
                        key={item}
                        type="button"
                        onClick={() => {
                          setSelectedTrendItems((prev) =>
                            prev.includes(item)
                              ? prev.length > 1
                                ? prev.filter((x) => x !== item)
                                : prev
                              : [...prev, item]
                          );
                        }}
                        style={{
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: '0.42rem',
                          padding: '0.32rem 0.7rem',
                          borderRadius: '999px',
                          fontSize: '0.78rem',
                          fontWeight: active ? 700 : 500,
                          cursor: 'pointer',
                          border: active ? `1.5px solid ${color}` : '1px solid var(--border-strong)',
                          background: active ? '#FFFFFF' : 'transparent',
                          color: active ? '#09090B' : 'var(--ink-secondary)',
                          boxShadow: active ? '0 1px 4px rgba(0,0,0,0.08)' : 'none',
                          transition: 'all 0.15s ease',
                        }}
                      >
                        <span
                          style={{
                            width: 9,
                            height: 9,
                            borderRadius: '50%',
                            background: color,
                            opacity: active ? 1 : 0.35,
                          }}
                        />
                        {item}
                      </button>
                    );
                  })}
                </div>

                <div style={{ width: '100%', height: 340 }}>
                  <ResponsiveContainer>
                    <LineChart data={lineChartData} margin={{ top: 10, right: 20, left: 0, bottom: 10 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                      <XAxis dataKey="service_date" tick={{ fontSize: 11, fill: '#475569' }} minTickGap={24} />
                      <YAxis tick={{ fontSize: 12, fill: '#475569' }} />
                      <Tooltip />
                      <Legend />
                      {(result.charts.all_items || result.charts.top_items || [])
                        .filter((item) => selectedTrendItems.includes(item))
                        .map((item) => {
                          const idx = (result.charts.all_items || result.charts.top_items || []).indexOf(item);
                          return (
                            <Line
                              key={item}
                              type="monotone"
                              dataKey={item}
                              stroke={LINE_COLORS[idx % LINE_COLORS.length]}
                              strokeWidth={2.4}
                              dot={false}
                              activeDot={{ r: 5 }}
                            />
                          );
                        })}
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="grid-2">
                <div className="card">
                  <h3 style={{ margin: '0 0 0.25rem', fontSize: '1.05rem' }}>
                    {result.charts.has_prep_logs
                      ? '2. Average Cooked vs Sold vs Leftover'
                      : '2. Average Sales & Stock-Out Rate by Meal Slot'}
                  </h3>
                  <p style={{ margin: '0 0 1rem', fontSize: '0.84rem', color: 'var(--ink-secondary)' }}>
                    {result.charts.has_prep_logs
                      ? 'Compares cooked quantities against customer demand and leftover waste.'
                      : 'External/POS records without prep logs — showing average sales and early sell-out rate.'}
                  </p>
                  <div style={{ width: '100%', height: 300 }}>
                    <ResponsiveContainer>
                      {result.charts.has_prep_logs ? (
                        <BarChart data={result.charts.prep_vs_sold}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                          <XAxis dataKey="item_id" tick={{ fontSize: 11, fill: '#475569' }} />
                          <YAxis tick={{ fontSize: 12, fill: '#475569' }} />
                          <Tooltip />
                          <Legend />
                          <Bar dataKey="units_prepared" name="Cooked" fill="#18181B" radius={[4, 4, 0, 0]} />
                          <Bar dataKey="units_sold" name="Sold" fill="#FACC15" radius={[4, 4, 0, 0]} />
                          <Bar dataKey="leftover_units" name="Leftover" fill="#71717A" radius={[4, 4, 0, 0]} />
                        </BarChart>
                      ) : (
                        <BarChart data={result.charts.prep_vs_sold}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                          <XAxis dataKey="meal_slot" tick={{ fontSize: 11, fill: '#475569' }} />
                          <YAxis tick={{ fontSize: 12, fill: '#475569' }} />
                          <Tooltip />
                          <Legend />
                          <Bar dataKey="units_sold" name="Avg Sold" fill="#FACC15" radius={[4, 4, 0, 0]} />
                          <Bar dataKey="stockout_pct" name="Sell-Out %" fill="#DC2626" radius={[4, 4, 0, 0]} />
                        </BarChart>
                      )}
                    </ResponsiveContainer>
                  </div>
                </div>

                <div className="card">
                  <h3 style={{ margin: '0 0 0.25rem', fontSize: '1.05rem' }}>3. Cost Comparison: Usual Prep vs Smart Plan (CP-4)</h3>
                  <p style={{ margin: '0 0 1rem', fontSize: '0.84rem', color: 'var(--ink-secondary)' }}>
                    Compares wasted-food cost against missed-order cost across planning strategies.
                  </p>
                  <div style={{ width: '100%', height: 300 }}>
                    {friendlyPolicyRows.length ? (
                      <ResponsiveContainer>
                        <BarChart data={friendlyPolicyRows}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#E4E4E7" vertical={false} />
                          <XAxis dataKey="policyLabel" tick={{ fontSize: 11, fill: '#3F3F46' }} />
                          <YAxis tick={{ fontSize: 12, fill: '#3F3F46' }} />
                          <Tooltip />
                          <Legend />
                          <Bar dataKey="total_waste_cost" name="Waste Cost" fill="#71717A" radius={[4, 4, 0, 0]} />
                          <Bar dataKey="total_lost_sales_cost" name="Missed-Order Cost" fill="#DC2626" radius={[4, 4, 0, 0]} />
                          <Bar dataKey="total_cost" name="Total Cost" fill="#18181B" radius={[4, 4, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    ) : (
                      <div className="alert alert-info">Add at least 8 days of records to see the full cost comparison chart.</div>
                    )}
                  </div>
                </div>
              </div>

              <div className="card">
                <h3 style={{ margin: '0 0 0.4rem', fontSize: '1.1rem' }}>Download Summary Reports</h3>
                <p style={{ margin: '0 0 1rem', fontSize: '0.88rem', color: 'var(--ink-secondary)' }}>
                  Download your 10-page report, 7-slide summary deck, or full results spreadsheet.
                </p>
                <div style={{ display: 'flex', gap: '0.9rem', flexWrap: 'wrap' }}>
                  <a className="btn btn-primary" href="/api/deliverables/Smart_Canteen_Food_Waste_Planner_Report.pdf" download>
                    <Download size={16} /> 10-Page PDF Report
                  </a>
                  <a className="btn btn-secondary" href="/api/deliverables/Smart_Canteen_Food_Waste_Planner_Presentation.pptx" download>
                    <Download size={16} /> 7-Slide Summary Deck
                  </a>
                  <a className="btn btn-secondary" href="/api/deliverables/final_results.csv" download>
                    <Download size={16} /> Full Results Spreadsheet
                  </a>
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
