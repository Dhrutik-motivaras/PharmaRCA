import { useDispatch, useSelector } from 'react-redux';
import Field from './Field';
import Section from './Section';
import {
  addContributingFactor,
  addRootCause,
  removeContributingFactor,
  removeRootCause,
  updateContributingFactor,
  updateRootCause,
} from '../rcaSlice';
import { CONFIDENCES, ROOT_CAUSE_CATEGORIES } from '../rcaSchema';

export default function RootCauses() {
  const dispatch = useDispatch();
  const { rootCauses, contributingFactors, aiFields } = useSelector(
    (state) => state.rca,
  );

  return (
    <Section
      number="04"
      title="Root causes"
      subtitle="A cause is only confirmed when the evidence actually supports it."
      actions={
        <button
          type="button"
          className="btn btn-small btn-ghost"
          onClick={() => dispatch(addRootCause())}
        >
          + Add root cause
        </button>
      }
    >
      {rootCauses.length === 0 ? (
        <p className="empty-state">
          No root causes yet. Run the AI analysis to draft them.
        </p>
      ) : (
        <div className="stack">
          {rootCauses.map((cause, index) => {
            const isAi = (key) =>
              aiFields.includes(`rootCauses.${index}.${key}`);

            return (
              <div className="cause-card" key={index}>
                <div className="cause-head">
                  <span className="cause-index">Cause {index + 1}</span>
                  <button
                    type="button"
                    className="btn btn-small btn-ghost danger"
                    onClick={() => dispatch(removeRootCause(index))}
                  >
                    Remove
                  </button>
                </div>

                <Field
                  label="Description"
                  value={cause.description}
                  onChange={(value) =>
                    dispatch(
                      updateRootCause({
                        index,
                        key: 'description',
                        value,
                      }),
                    )
                  }
                  ai={isAi('description')}
                  multiline
                  rows={2}
                  placeholder="What failed, and why?"
                />

                <div className="grid grid-2">
                  <Field
                    label="Category"
                    value={cause.category}
                    onChange={(value) =>
                      dispatch(
                        updateRootCause({ index, key: 'category', value }),
                      )
                    }
                    ai={isAi('category')}
                    options={ROOT_CAUSE_CATEGORIES}
                  />
                  <Field
                    label="Confidence"
                    value={cause.confidence}
                    onChange={(value) =>
                      dispatch(
                        updateRootCause({ index, key: 'confidence', value }),
                      )
                    }
                    ai={isAi('confidence')}
                    options={CONFIDENCES}
                  />
                </div>

                <Field
                  label="Supporting evidence"
                  value={cause.supporting_evidence}
                  onChange={(value) =>
                    dispatch(
                      updateRootCause({
                        index,
                        key: 'supporting_evidence',
                        value,
                      }),
                    )
                  }
                  ai={isAi('supporting_evidence')}
                  multiline
                  rows={2}
                  placeholder="Batch record, log or result that supports this"
                />

                <div className="status-row">
                  <span className="field-label">Evidence status</span>
                  <div className="status-line">
                    <span
                      className={`status-dot ${
                        cause.evidence_status === 'supported'
                          ? 'supported'
                          : 'unconfirmed'
                      }`}
                    />
                    <select
                      className={`status-chip ${
                        cause.evidence_status === 'supported'
                          ? 'supported'
                          : 'unconfirmed'
                      }`}
                      value={cause.evidence_status}
                      aria-label="Evidence status"
                      onChange={(event) =>
                        dispatch(
                          updateRootCause({
                            index,
                            key: 'evidence_status',
                            value: event.target.value,
                          }),
                        )
                      }
                    >
                      <option value="supported">Supported</option>
                      <option value="unconfirmed">
                        Unconfirmed - needs verification
                      </option>
                    </select>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      <div className="subsection">
        <div className="subsection-head">
          <h3>Contributing factors</h3>
          <button
            type="button"
            className="add-link"
            onClick={() => dispatch(addContributingFactor())}
          >
            + Add factor
          </button>
        </div>

        {contributingFactors.length === 0 ? (
          <p className="muted small">
            No contributing factors identified. Add any conditions that made the
            event more likely.
          </p>
        ) : (
          <div className="factor-list">
            {contributingFactors.map((factor, index) => {
              const ai = aiFields.includes(`contributingFactors.${index}`);

              return (
                <div
                  className={`factor-row${ai ? ' ai-filled' : ''}`}
                  key={index}
                >
                  <input
                    className="control"
                    value={factor}
                    placeholder="e.g. Training not refreshed after SOP revision"
                    onChange={(event) =>
                      dispatch(
                        updateContributingFactor({
                          index,
                          value: event.target.value,
                        }),
                      )
                    }
                  />
                  {ai && <span className="ai-badge">AI suggested</span>}
                  <button
                    type="button"
                    className="icon-btn"
                    onClick={() => dispatch(removeContributingFactor(index))}
                    aria-label="Remove contributing factor"
                  >
                    ×
                  </button>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </Section>
  );
}
