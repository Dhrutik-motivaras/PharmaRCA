import { useDispatch, useSelector } from 'react-redux';
import Field from './Field';
import Section from './Section';
import {
  addMissingEvidence,
  removeMissingEvidence,
  updateMissingEvidence,
} from '../rcaSlice';

export default function MissingEvidence() {
  const dispatch = useDispatch();
  const { missingEvidence, aiFields } = useSelector((state) => state.rca);

  return (
    <Section
      number="05"
      title="Missing evidence"
      subtitle="Records that must be obtained before a cause can be confirmed."
      actions={
        <button
          type="button"
          className="btn btn-small btn-ghost"
          onClick={() => dispatch(addMissingEvidence())}
        >
          + Add item
        </button>
      }
    >
      {missingEvidence.length === 0 ? (
        <p className="empty-state">
          No evidence gaps listed. Add records or checks that are still missing.
        </p>
      ) : (
        <div className="evidence-list">
          {missingEvidence.map((row, index) => (
            <div className="evidence-row" key={index}>
              <Field
                label="Evidence item"
                value={row.item}
                onChange={(value) =>
                  dispatch(
                    updateMissingEvidence({ index, key: 'item', value }),
                  )
                }
                ai={aiFields.includes(`missingEvidence.${index}.item`)}
                placeholder="e.g. Equipment calibration log"
              />
              <Field
                label="Why it is needed"
                value={row.reason}
                onChange={(value) =>
                  dispatch(
                    updateMissingEvidence({ index, key: 'reason', value }),
                  )
                }
                ai={aiFields.includes(`missingEvidence.${index}.reason`)}
                placeholder="e.g. Confirms the sensor was in calibration"
              />
              <Field
                label="Related cause"
                value={row.related_cause}
                onChange={(value) =>
                  dispatch(
                    updateMissingEvidence({
                      index,
                      key: 'related_cause',
                      value,
                    }),
                  )
                }
                ai={aiFields.includes(`missingEvidence.${index}.related_cause`)}
                placeholder="Short cause reference"
              />
              <button
                type="button"
                className="icon-btn evidence-remove"
                onClick={() => dispatch(removeMissingEvidence(index))}
                aria-label="Remove missing evidence item"
              >
                ×
              </button>
            </div>
          ))}
        </div>
      )}
    </Section>
  );
}
