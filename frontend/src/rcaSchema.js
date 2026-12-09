// Default shapes and normalizers for the RCA data.
// AI output and saved records can contain nulls, so the UI always receives
// plain strings and arrays. This keeps every component simple.

export const EMPTY_FORM = {
  title: '',
  batch_number: '',
  product_name: '',
  process_stage: '',
  equipment: '',
  date_of_occurrence: '',
  severity: '',
  description: '',
  immediate_action: '',
};

export const SEVERITIES = ['Minor', 'Major', 'Critical'];
export const CONFIDENCES = ['High', 'Medium', 'Low'];
export const CAPA_STATUSES = [
  'Proposed',
  'Approved',
  'In progress',
  'Completed',
];

// Keys match the backend JSON exactly, so saving needs almost no mapping.
export const FISHBONE_CATEGORIES = [
  { key: 'man', label: 'Man' },
  { key: 'machine', label: 'Machine' },
  { key: 'material', label: 'Material' },
  { key: 'method', label: 'Method' },
  { key: 'measurement', label: 'Measurement' },
  { key: 'environment', label: 'Environment' },
];

export const emptyFishbone = () =>
  Object.fromEntries(FISHBONE_CATEGORIES.map(({ key }) => [key, []]));

// A root cause category is one of the six standard cause categories.
export const ROOT_CAUSE_CATEGORIES = FISHBONE_CATEGORIES.map(
  ({ label }) => label,
);

// The AI may describe the category freely ("Equipment", "Human error", …).
// These are mapped onto the six standard categories.
const CATEGORY_ALIASES = {
  Man: [
    'human',
    'human error',
    'people',
    'person',
    'personnel',
    'operator',
    'employee',
    'training',
  ],
  Machine: [
    'equipment',
    'tool',
    'tools',
    'instrument',
    'instruments',
    'facility',
    'utilities',
  ],
  Material: [
    'raw material',
    'raw materials',
    'ingredient',
    'ingredients',
    'component',
    'components',
    'excipient',
    'packaging',
  ],
  Method: [
    'process',
    'procedure',
    'sop',
    'work instruction',
    'workflow',
    'batch record',
    'documentation',
  ],
  Measurement: [
    'measurement system',
    'calibration',
    'inspection',
    'testing',
    'test',
    'assay',
    'analysis',
  ],
  Environment: [
    'environmental',
    'facility condition',
    'room',
    'room condition',
    'hvac',
    'temperature',
    'humidity',
    'lighting',
    'cleanroom',
  ],
};

// Anything unknown becomes blank so the dropdown only ever shows (and saves)
// one of the six standard categories.
export const normalizeRootCauseCategory = (value) => {
  const normalized = text(value).trim().toLowerCase();
  if (!normalized) return '';

  const exact = ROOT_CAUSE_CATEGORIES.find(
    (label) => label.toLowerCase() === normalized,
  );
  if (exact) return exact;

  return (
    Object.keys(CATEGORY_ALIASES).find((label) =>
      CATEGORY_ALIASES[label].includes(normalized),
    ) || ''
  );
};

// A root cause gets its id from the backend. A cause added by hand gets a
// local id so a CAPA action can link to it before the record is saved.
const nextLocalCauseId = () =>
  `local-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 7)}`;

export const emptyRootCause = () => ({
  id: nextLocalCauseId(),
  description: '',
  category: '',
  confidence: 'Medium',
  supporting_evidence: '',
  evidence_status: 'unconfirmed',
});

export const emptyMissingEvidence = () => ({
  item: '',
  reason: '',
  related_cause: '',
});

export const emptyCapa = () => ({
  type: 'Corrective',
  action: '',
  explanation: '',
  linked_root_cause: '',
  suggested_owner: '',
  target_days: '',
  status: 'Proposed',
});

// Convert null/undefined/numbers into a safe string.
export const text = (value) =>
  value === null || value === undefined ? '' : String(value);

export const normalizeForm = (raw) => {
  const source = raw && typeof raw === 'object' && !Array.isArray(raw) ? raw : {};
  const form = { ...EMPTY_FORM };

  Object.keys(EMPTY_FORM).forEach((key) => {
    form[key] = text(source[key]).trim();
  });

  // Only the three allowed severities are kept; anything else becomes blank.
  const severity = form.severity.toLowerCase();
  form.severity =
    SEVERITIES.find((option) => option.toLowerCase() === severity) || '';

  return form;
};

export const normalizeFiveWhys = (raw) => {
  if (!Array.isArray(raw)) return [];

  return raw
    .filter((row) => row && typeof row === 'object')
    .map((row, index) => ({
      why: text(row.why) || String(index + 1),
      question: text(row.question),
      answer: text(row.answer),
      evidence: text(row.evidence),
    }))
    .filter((row) => row.question || row.answer || row.evidence);
};

export const normalizeFishbone = (raw) => {
  const source = raw && typeof raw === 'object' ? raw : {};
  const fishbone = emptyFishbone();

  FISHBONE_CATEGORIES.forEach(({ key }) => {
    const causes = Array.isArray(source[key]) ? source[key] : [];
    fishbone[key] = causes
      .map((cause) => text(cause).trim())
      .filter((cause) => cause !== '');
  });

  return fishbone;
};

// Unknown or missing confidence is treated as Low (the conservative choice).
const normalizeConfidence = (value) => {
  const normalized = text(value).trim().toLowerCase();
  return (
    CONFIDENCES.find((option) => option.toLowerCase() === normalized) || 'Low'
  );
};

export const normalizeEvidenceStatus = (value) =>
  text(value).toLowerCase().includes('support') ? 'supported' : 'unconfirmed';

export const normalizeRootCauses = (raw) => {
  if (!Array.isArray(raw)) return [];

  return raw
    .filter((item) => item && typeof item === 'object')
    .map((item) => ({
      id: text(item.id),
      description: text(item.description),
      category: normalizeRootCauseCategory(item.category),
      confidence: normalizeConfidence(item.confidence),
      supporting_evidence: text(item.supporting_evidence),
      evidence_status: normalizeEvidenceStatus(item.evidence_status),
    }))
    .filter((item) => item.description || item.category || item.supporting_evidence);
};

export const normalizeContributingFactors = (raw) => {
  if (!Array.isArray(raw)) return [];

  return raw
    .map((item) => {
      if (item && typeof item === 'object') {
        return text(item.description || item.factor || item.name);
      }
      return text(item);
    })
    .filter((item) => item.trim() !== '');
};

export const normalizeMissingEvidence = (raw) => {
  if (!Array.isArray(raw)) return [];

  return raw
    .filter((item) => item && typeof item === 'object')
    .map((item) => ({
      item: text(item.item),
      reason: text(item.reason),
      related_cause: text(item.related_cause),
    }))
    .filter((item) => item.item || item.reason || item.related_cause);
};

// Unknown or missing CAPA status falls back to "Proposed".
export const normalizeCapaStatus = (value) => {
  const normalized = text(value).trim().toLowerCase();
  return (
    CAPA_STATUSES.find((option) => option.toLowerCase() === normalized) ||
    'Proposed'
  );
};

export const normalizeCapa = (raw) => {
  if (!Array.isArray(raw)) return [];

  return raw
    .filter((item) => item && typeof item === 'object')
    .map((item) => {
      const type = text(item.type).trim().toLowerCase();
      return {
        type: type.startsWith('prev') ? 'Preventive' : 'Corrective',
        action: text(item.action),
        explanation: text(item.explanation),
        linked_root_cause: text(item.linked_root_cause),
        suggested_owner: text(item.suggested_owner),
        target_days: text(item.target_days),
        status: normalizeCapaStatus(item.status),
      };
    })
    .filter((item) => item.action || item.explanation);
};
