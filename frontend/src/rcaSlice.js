import { createAsyncThunk, createSlice } from '@reduxjs/toolkit';
import {
  analyzeText,
  createInvestigation,
  extractPdfText,
  fetchInvestigation,
  fetchInvestigations,
  getApiErrorMessage,
  updateInvestigation,
} from './api';
import {
  EMPTY_FORM,
  FISHBONE_CATEGORIES,
  emptyCapa,
  emptyFishbone,
  emptyMissingEvidence,
  emptyRootCause,
  normalizeCapa,
  normalizeContributingFactors,
  normalizeFishbone,
  normalizeFiveWhys,
  normalizeForm,
  normalizeMissingEvidence,
  normalizeRootCauses,
  text,
} from './rcaSchema';

// A blank investigation. A function gives every reset fresh objects.
const emptyDraft = () => ({
  form: { ...EMPTY_FORM },
  fiveWhys: [],
  fishbone: emptyFishbone(),
  rootCauses: [],
  contributingFactors: [],
  missingEvidence: [],
  capa: [],
  sourceText: '',
});

// A new analysis replaces the previous draft completely. Any loaded record
// identity is dropped, so Save always creates a new record instead of
// overwriting the one that was open before.
const startFreshDraft = (state) => {
  Object.assign(state, emptyDraft());
  state.aiFields = [];
  state.savedId = null;
  state.rcaNumber = '';
  state.reviewed = false;
  state.saveStatus = 'idle';
  state.saveError = '';
  state.savedMessage = '';
};

const initialState = {
  ...emptyDraft(),
  aiStatus: 'idle', // idle | loading | done | error
  errorMessage: '',
  aiFields: [], // paths the AI filled, e.g. "form.title"
  savedId: null,
  rcaNumber: '',
  reviewed: false,
  savedList: [],
  // Bumped by resetForm so the AI panel can clear its local inputs too.
  resetToken: 0,
  saveStatus: 'idle', // idle | saving | saved | error
  saveError: '',
  savedMessage: '',
  listStatus: 'idle', // idle | loading | loaded | error
  listError: '',
  loadingId: null,
  loadError: '',
};

// Build the list of field paths the AI actually filled.
// Components use it to show (and later hide) the "AI suggested" badge.
const collectAiFields = ({
  form,
  fiveWhys,
  fishbone,
  rootCauses,
  contributingFactors,
  missingEvidence,
  capa,
}) => {
  const fields = [];

  Object.keys(EMPTY_FORM).forEach((key) => {
    if (text(form[key]).trim()) fields.push(`form.${key}`);
  });

  fiveWhys.forEach((row, index) => {
    ['question', 'answer', 'evidence'].forEach((key) => {
      if (text(row[key]).trim()) fields.push(`fiveWhys.${index}.${key}`);
    });
  });

  FISHBONE_CATEGORIES.forEach(({ key }) => {
    (fishbone[key] || []).forEach((cause, index) => {
      if (text(cause).trim()) fields.push(`fishbone.${key}.${index}`);
    });
  });

  rootCauses.forEach((cause, index) => {
    Object.keys(cause).forEach((key) => {
      if (key === 'id') return; // The id is not an editable AI value.
      if (text(cause[key]).trim()) fields.push(`rootCauses.${index}.${key}`);
    });
  });

  contributingFactors.forEach((factor, index) => {
    if (text(factor).trim()) fields.push(`contributingFactors.${index}`);
  });

  missingEvidence.forEach((item, index) => {
    Object.keys(item).forEach((key) => {
      if (text(item[key]).trim()) fields.push(`missingEvidence.${index}.${key}`);
    });
  });

  // "status" always defaults to "Proposed", so it is never an AI value.
  const capaKeys = [
    'type',
    'action',
    'explanation',
    'linked_root_cause',
    'suggested_owner',
    'target_days',
  ];
  capa.forEach((action, index) => {
    capaKeys.forEach((key) => {
      if (text(action[key]).trim()) fields.push(`capa.${index}.${key}`);
    });
  });

  return fields;
};

// Editing one value removes its badge and marks the draft as unsaved again.
const noteEdit = (state, path) => {
  state.aiFields = state.aiFields.filter((item) => item !== path);
  state.saveStatus = 'idle';
  state.savedMessage = '';
};

// After adding/removing a row, indexes shift, so drop the whole group's badges.
const noteEditGroup = (state, prefix) => {
  state.aiFields = state.aiFields.filter((item) => !item.startsWith(prefix));
  state.saveStatus = 'idle';
  state.savedMessage = '';
};

// ---------------------------------------------------------
// Async thunks (one per API operation)
// ---------------------------------------------------------

export const extractPdf = createAsyncThunk(
  'rca/extractPdf',
  async (file, { rejectWithValue }) => {
    try {
      const data = await extractPdfText(file);
      return text(data?.text);
    } catch (error) {
      return rejectWithValue(getApiErrorMessage(error));
    }
  },
);

export const runAnalysis = createAsyncThunk(
  'rca/runAnalysis',
  async (sourceText, { rejectWithValue }) => {
    try {
      const analysis = await analyzeText(sourceText);
      return { analysis, sourceText };
    } catch (error) {
      return rejectWithValue(getApiErrorMessage(error));
    }
  },
);

// Exact body expected by backend/main.py InvestigationPayload.
const buildPayload = (state) => {
  // Root cause ids are the only valid CAPA links.
  const causeIds = new Set(
    state.rootCauses.map((cause) => cause.id).filter(Boolean),
  );

  return {
    form: state.form,
    five_whys: state.fiveWhys,
    fishbone: state.fishbone,
    root_causes: state.rootCauses,
    contributing_factors: state.contributingFactors,
    missing_evidence: state.missingEvidence,
    capa: state.capa.map((item) => ({
      ...item,
      linked_root_cause: causeIds.has(item.linked_root_cause)
        ? item.linked_root_cause
        : '',
    })),
    source_text: state.sourceText,
    status: 'saved',
  };
};

export const saveInvestigation = createAsyncThunk(
  'rca/saveInvestigation',
  async (_, { getState, rejectWithValue }) => {
    const state = getState().rca;
    const payload = buildPayload(state);

    try {
      // POST creates a new record; PUT updates the one already loaded/saved.
      return state.savedId
        ? await updateInvestigation(state.savedId, payload)
        : await createInvestigation(payload);
    } catch (error) {
      return rejectWithValue(getApiErrorMessage(error));
    }
  },
);

export const loadInvestigations = createAsyncThunk(
  'rca/loadInvestigations',
  async (_, { rejectWithValue }) => {
    try {
      return await fetchInvestigations();
    } catch (error) {
      return rejectWithValue(getApiErrorMessage(error));
    }
  },
);

export const loadInvestigation = createAsyncThunk(
  'rca/loadInvestigation',
  async (id, { rejectWithValue }) => {
    try {
      return await fetchInvestigation(id);
    } catch (error) {
      return rejectWithValue(getApiErrorMessage(error));
    }
  },
);

// Copy a saved record into the editable draft.
const applyRecord = (state, record) => {
  const safe = record && typeof record === 'object' ? record : {};
  const formSource =
    safe.form && typeof safe.form === 'object' ? safe.form : safe;

  state.form = normalizeForm(formSource);
  state.fiveWhys = normalizeFiveWhys(safe.five_whys);
  state.fishbone = normalizeFishbone(safe.fishbone);
  state.rootCauses = normalizeRootCauses(safe.root_causes);
  state.contributingFactors = normalizeContributingFactors(
    safe.contributing_factors,
  );
  state.missingEvidence = normalizeMissingEvidence(safe.missing_evidence);
  state.capa = normalizeCapa(safe.capa);
  state.sourceText = text(safe.source_text);

  state.savedId = safe.id ?? null;
  state.rcaNumber = text(safe.rca_number);
  state.reviewed = false;
  state.aiFields = []; // A saved record shows no "AI suggested" badges.
  state.aiStatus = 'idle';
  state.errorMessage = '';
  state.saveStatus = 'idle';
  state.saveError = '';
  state.savedMessage = '';
};

const rcaSlice = createSlice({
  name: 'rca',
  initialState,
  reducers: {
    setReviewed(state, action) {
      state.reviewed = Boolean(action.payload);
    },

    // Called when Analyze is pressed: the previous results go away before the
    // request starts, so nothing stale is shown while loading.
    prepareAnalysis(state) {
      startFreshDraft(state);
      state.errorMessage = '';
    },

    // Switching tabs hides messages that belonged to the other tab.
    clearAiNotice(state) {
      if (state.aiStatus === 'done' || state.aiStatus === 'error') {
        state.aiStatus = 'idle';
      }
      state.errorMessage = '';
    },

    updateFormField(state, action) {
      const { key, value } = action.payload;
      state.form[key] = value;
      noteEdit(state, `form.${key}`);
    },

    updateWhy(state, action) {
      const { index, key, value } = action.payload;
      if (!state.fiveWhys[index]) return;
      state.fiveWhys[index][key] = value;
      noteEdit(state, `fiveWhys.${index}.${key}`);
    },

    updateFishboneCause(state, action) {
      const { category, index, value } = action.payload;
      if (state.fishbone[category]?.[index] === undefined) return;
      state.fishbone[category][index] = value;
      noteEdit(state, `fishbone.${category}.${index}`);
    },

    addFishboneCause(state, action) {
      const category = action.payload;
      if (!Array.isArray(state.fishbone[category])) return;
      state.fishbone[category].push('');
      noteEditGroup(state, `fishbone.${category}.`);
    },

    removeFishboneCause(state, action) {
      const { category, index } = action.payload;
      if (!Array.isArray(state.fishbone[category])) return;
      state.fishbone[category].splice(index, 1);
      noteEditGroup(state, `fishbone.${category}.`);
    },

    updateRootCause(state, action) {
      const { index, key, value } = action.payload;
      if (!state.rootCauses[index]) return;
      state.rootCauses[index][key] = value;
      noteEdit(state, `rootCauses.${index}.${key}`);
    },

    addRootCause(state) {
      state.rootCauses.push(emptyRootCause());
      noteEditGroup(state, 'rootCauses.');
    },

    removeRootCause(state, action) {
      const [removed] = state.rootCauses.splice(action.payload, 1);

      // A CAPA action cannot stay linked to a cause that no longer exists.
      if (removed?.id) {
        state.capa.forEach((item, index) => {
          if (item.linked_root_cause === removed.id) {
            item.linked_root_cause = '';
            state.aiFields = state.aiFields.filter(
              (path) => path !== `capa.${index}.linked_root_cause`,
            );
          }
        });
      }

      noteEditGroup(state, 'rootCauses.');
    },

    updateContributingFactor(state, action) {
      const { index, value } = action.payload;
      if (state.contributingFactors[index] === undefined) return;
      state.contributingFactors[index] = value;
      noteEdit(state, `contributingFactors.${index}`);
    },

    addContributingFactor(state) {
      state.contributingFactors.push('');
      noteEditGroup(state, 'contributingFactors.');
    },

    removeContributingFactor(state, action) {
      state.contributingFactors.splice(action.payload, 1);
      noteEditGroup(state, 'contributingFactors.');
    },

    updateMissingEvidence(state, action) {
      const { index, key, value } = action.payload;
      if (!state.missingEvidence[index]) return;
      state.missingEvidence[index][key] = value;
      noteEdit(state, `missingEvidence.${index}.${key}`);
    },

    addMissingEvidence(state) {
      state.missingEvidence.push(emptyMissingEvidence());
      noteEditGroup(state, 'missingEvidence.');
    },

    removeMissingEvidence(state, action) {
      state.missingEvidence.splice(action.payload, 1);
      noteEditGroup(state, 'missingEvidence.');
    },

    updateCapa(state, action) {
      const { index, key, value } = action.payload;
      if (!state.capa[index]) return;
      state.capa[index][key] = value;
      noteEdit(state, `capa.${index}.${key}`);
    },

    addCapa(state) {
      state.capa.push(emptyCapa());
      noteEditGroup(state, 'capa.');
    },

    removeCapa(state, action) {
      state.capa.splice(action.payload, 1);
      noteEditGroup(state, 'capa.');
    },

    resetForm(state) {
      Object.assign(state, emptyDraft());
      state.aiStatus = 'idle';
      state.errorMessage = '';
      state.aiFields = [];
      state.savedId = null;
      state.rcaNumber = '';
      state.reviewed = false;
      state.saveStatus = 'idle';
      state.saveError = '';
      state.savedMessage = '';
      state.loadError = '';
      state.resetToken += 1;
      // savedList is intentionally kept.
    },
  },

  extraReducers: (builder) => {
    builder
      // --- PDF text extraction ---
      .addCase(extractPdf.pending, (state) => {
        state.aiStatus = 'loading';
        state.errorMessage = '';
      })
      .addCase(extractPdf.fulfilled, (state, action) => {
        const extracted = text(action.payload).trim();
        state.sourceText = extracted;
        if (!extracted) {
          state.aiStatus = 'error';
          state.errorMessage =
            'No readable text was found in this PDF. Try another file.';
        }
      })
      .addCase(extractPdf.rejected, (state, action) => {
        state.aiStatus = 'error';
        state.errorMessage =
          action.payload || action.error.message || 'PDF extraction failed.';
      })

      // --- AI analysis ---
      .addCase(runAnalysis.pending, (state) => {
        startFreshDraft(state);
        state.aiStatus = 'loading';
        state.errorMessage = '';
      })
      .addCase(runAnalysis.fulfilled, (state, action) => {
        const analysis = action.payload?.analysis || {};

        const form = normalizeForm(analysis.form);
        const fiveWhys = normalizeFiveWhys(analysis.five_whys);
        const fishbone = normalizeFishbone(analysis.fishbone);
        const rootCauses = normalizeRootCauses(analysis.root_causes);
        const contributingFactors = normalizeContributingFactors(
          analysis.contributing_factors,
        );
        const missingEvidence = normalizeMissingEvidence(
          analysis.missing_evidence,
        );
        const capa = normalizeCapa(analysis.capa);

        state.form = form;
        state.fiveWhys = fiveWhys;
        state.fishbone = fishbone;
        state.rootCauses = rootCauses;
        state.contributingFactors = contributingFactors;
        state.missingEvidence = missingEvidence;
        state.capa = capa;
        state.sourceText = action.payload?.sourceText || state.sourceText;

        state.aiFields = collectAiFields({
          form,
          fiveWhys,
          fishbone,
          rootCauses,
          contributingFactors,
          missingEvidence,
          capa,
        });
        state.aiStatus = 'done';
        state.errorMessage = '';

        // A fresh analysis is a new draft, not an update of an older record.
        state.savedId = null;
        state.rcaNumber = '';
        state.reviewed = false;
        state.saveStatus = 'idle';
        state.saveError = '';
        state.savedMessage = '';
      })
      .addCase(runAnalysis.rejected, (state, action) => {
        state.aiStatus = 'error';
        state.errorMessage =
          action.payload || action.error.message || 'AI analysis failed.';
      })

      // --- Save / update ---
      .addCase(saveInvestigation.pending, (state) => {
        state.saveStatus = 'saving';
        state.saveError = '';
        state.savedMessage = '';
      })
      .addCase(saveInvestigation.fulfilled, (state, action) => {
        const record = action.payload || {};
        state.savedId = record.id ?? state.savedId;
        state.rcaNumber = text(record.rca_number) || state.rcaNumber;
        state.saveStatus = 'saved';
        state.saveError = '';
        state.savedMessage = state.rcaNumber
          ? `Saved as ${state.rcaNumber}`
          : 'Investigation saved.';
      })
      .addCase(saveInvestigation.rejected, (state, action) => {
        state.saveStatus = 'error';
        state.saveError =
          action.payload || action.error.message || 'Could not save.';
      })

      // --- Saved list ---
      .addCase(loadInvestigations.pending, (state) => {
        state.listStatus = 'loading';
        state.listError = '';
      })
      .addCase(loadInvestigations.fulfilled, (state, action) => {
        state.savedList = Array.isArray(action.payload) ? action.payload : [];
        state.listStatus = 'loaded';
        state.listError = '';
      })
      .addCase(loadInvestigations.rejected, (state, action) => {
        state.listStatus = 'error';
        state.listError =
          action.payload || action.error.message || 'Could not load the list.';
      })

      // --- Open one saved record ---
      .addCase(loadInvestigation.pending, (state, action) => {
        state.loadingId = action.meta.arg;
        state.loadError = '';
      })
      .addCase(loadInvestigation.fulfilled, (state, action) => {
        applyRecord(state, action.payload);
        state.loadingId = null;
      })
      .addCase(loadInvestigation.rejected, (state, action) => {
        state.loadingId = null;
        state.loadError =
          action.payload ||
          action.error.message ||
          'Could not load that investigation.';
      });
  },
});

export const {
  setReviewed,
  prepareAnalysis,
  clearAiNotice,
  updateFormField,
  updateWhy,
  updateFishboneCause,
  addFishboneCause,
  removeFishboneCause,
  updateRootCause,
  addRootCause,
  removeRootCause,
  updateContributingFactor,
  addContributingFactor,
  removeContributingFactor,
  updateMissingEvidence,
  addMissingEvidence,
  removeMissingEvidence,
  updateCapa,
  addCapa,
  removeCapa,
  resetForm,
} = rcaSlice.actions;

export default rcaSlice.reducer;
