import { useLayoutEffect, useRef } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import Section from './Section';
import { addCapa, removeCapa, updateCapa } from '../rcaSlice';
import { CAPA_STATUSES } from '../rcaSchema';

// A textarea that grows with its content, so the whole text stays readable
// without an inner scrollbar. It never gets smaller than 3 rows (rows={3}).
function AutoGrowTextarea({ value, placeholder, onChange }) {
  const ref = useRef(null);

  useLayoutEffect(() => {
    const node = ref.current;
    if (!node) return;
    // Reset first so the box can also shrink when text is deleted.
    node.style.height = 'auto';
    node.style.height = `${node.scrollHeight}px`;
  }, [value]);

  return (
    <textarea
      ref={ref}
      className="control auto-grow"
      rows={3}
      value={value}
      placeholder={placeholder}
      onChange={onChange}
    />
  );
}

// A short, readable label for a root cause description.
const shortCause = (description, index) => {
  const clean = String(description || '').trim().replace(/\s+/g, ' ');
  if (!clean) return `Root cause ${index + 1}`;
  return clean.length > 70 ? `${clean.slice(0, 70)}…` : clean;
};

export default function CapaTable() {
  const dispatch = useDispatch();
  const { capa, rootCauses, aiFields } = useSelector((state) => state.rca);

  const isAi = (index, key) => aiFields.includes(`capa.${index}.${key}`);
  const set = (index, key, value) =>
    dispatch(updateCapa({ index, key, value }));

  // A CAPA action links to a root cause by its id. Causes without an id
  // (very old records) cannot be linked.
  const causeOptions = rootCauses
    .map((cause, index) => ({
      value: cause.id,
      label: shortCause(cause.description, index),
    }))
    .filter((option) => option.value);

  // If the linked cause was deleted, the row shows "Unlinked" instead.
  const linkedValue = (current) =>
    causeOptions.some((option) => option.value === current) ? current : '';

  return (
    <Section
      number="06"
      title="CAPA"
      subtitle="Corrective and preventive actions, linked to the root causes."
      actions={
        <button
          type="button"
          className="btn btn-small btn-ghost"
          onClick={() => dispatch(addCapa())}
        >
          + Add action
        </button>
      }
    >
      {capa.length === 0 ? (
        <p className="empty-state">
          No actions yet. Add a corrective or preventive action.
        </p>
      ) : (
        <div className="capa-cards">
          {capa.map((row, index) => (
            <article className="capa-card" key={index}>
              <header className="capa-card-head">
                <span className="cause-index">Action {index + 1}</span>
                <button
                  type="button"
                  className="icon-btn"
                  onClick={() => dispatch(removeCapa(index))}
                  aria-label="Remove CAPA action"
                >
                  ×
                </button>
              </header>

              <div className="capa-row capa-row-top">
                <label className="field">
                  <span className="field-label">
                    Type
                    {isAi(index, 'type') && (
                      <span className="ai-badge">AI suggested</span>
                    )}
                  </span>
                  <select
                    className="control"
                    value={row.type}
                    onChange={(event) =>
                      set(index, 'type', event.target.value)
                    }
                  >
                    <option value="Corrective">Corrective</option>
                    <option value="Preventive">Preventive</option>
                  </select>
                </label>

                <label className="field">
                  <span className="field-label">Status</span>
                  <select
                    className="control"
                    value={row.status}
                    onChange={(event) =>
                      set(index, 'status', event.target.value)
                    }
                  >
                    {CAPA_STATUSES.map((option) => (
                      <option key={option} value={option}>
                        {option}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="field">
                  <span className="field-label">
                    Target days
                    {isAi(index, 'target_days') && (
                      <span className="ai-badge">AI suggested</span>
                    )}
                  </span>
                  <input
                    className="control"
                    type="number"
                    min="1"
                    value={row.target_days}
                    placeholder="30"
                    onChange={(event) =>
                      set(index, 'target_days', event.target.value)
                    }
                  />
                </label>
              </div>

              <label className={`field${isAi(index, 'action') ? ' ai-filled' : ''}`}>
                <span className="field-label">
                  Action
                  {isAi(index, 'action') && (
                    <span className="ai-badge">AI suggested</span>
                  )}
                </span>
                <AutoGrowTextarea
                  value={row.action}
                  placeholder="Clear, actionable step"
                  onChange={(event) =>
                    set(index, 'action', event.target.value)
                  }
                />
              </label>

              <label
                className={`field${isAi(index, 'explanation') ? ' ai-filled' : ''}`}
              >
                <span className="field-label">
                  Explanation
                  {isAi(index, 'explanation') && (
                    <span className="ai-badge">AI suggested</span>
                  )}
                </span>
                <AutoGrowTextarea
                  value={row.explanation}
                  placeholder="Why this action addresses the cause"
                  onChange={(event) =>
                    set(index, 'explanation', event.target.value)
                  }
                />
              </label>

              <div className="capa-row capa-row-bottom">
                <label className="field">
                  <span className="field-label">
                    Linked root cause
                    {isAi(index, 'linked_root_cause') && (
                      <span className="ai-badge">AI suggested</span>
                    )}
                  </span>
                  <select
                    className="control"
                    value={linkedValue(row.linked_root_cause)}
                    onChange={(event) =>
                      set(index, 'linked_root_cause', event.target.value)
                    }
                  >
                    <option value="">Unlinked</option>
                    {causeOptions.map((option) => (
                      <option key={option.value} value={option.value}>
                        {option.label}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="field">
                  <span className="field-label">
                    Suggested owner
                    {isAi(index, 'suggested_owner') && (
                      <span className="ai-badge">AI suggested</span>
                    )}
                  </span>
                  <input
                    className="control"
                    value={row.suggested_owner}
                    placeholder="e.g. QA Manager"
                    onChange={(event) =>
                      set(index, 'suggested_owner', event.target.value)
                    }
                  />
                </label>
              </div>
            </article>
          ))}
        </div>
      )}
    </Section>
  );
}
