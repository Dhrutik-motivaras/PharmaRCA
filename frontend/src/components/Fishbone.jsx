import { useDispatch, useSelector } from 'react-redux';
import Section from './Section';
import {
  addFishboneCause,
  removeFishboneCause,
  updateFishboneCause,
} from '../rcaSlice';
import { FISHBONE_CATEGORIES } from '../rcaSchema';

// One editable cause line inside a fishbone box.
function CauseInput({ value, ai, onChange, onRemove }) {
  return (
    <div className={`cause-row${ai ? ' ai-filled' : ''}`}>
      <div className="cause-line">
        <input
          className="control"
          value={value}
          placeholder="Potential cause"
          onChange={(event) => onChange(event.target.value)}
        />
        <button
          type="button"
          className="icon-btn"
          onClick={onRemove}
          aria-label="Remove cause"
        >
          ×
        </button>
      </div>
      {ai && <span className="ai-badge">AI suggested</span>}
    </div>
  );
}

export default function Fishbone() {
  const dispatch = useDispatch();
  const { fishbone, aiFields } = useSelector((state) => state.rca);

  return (
    <Section
      number="03"
      title="Fishbone (6M)"
      subtitle="Potential causes grouped by category. Add or remove any cause."
    >
      <div className="fishbone-grid">
        {FISHBONE_CATEGORIES.map(({ key, label }) => {
          const causes = fishbone[key] || [];

          return (
            <div className="fishbone-box" key={key}>
              <div className="fishbone-head">
                <span className={`dot dot-${key}`} />
                {label}
                <span className="count">{causes.length}</span>
              </div>

              <div className="cause-list">
                {causes.length === 0 && (
                  <p className="muted small">No causes identified.</p>
                )}
                {causes.map((cause, index) => (
                  <CauseInput
                    key={`${key}-${index}`}
                    value={cause}
                    ai={aiFields.includes(`fishbone.${key}.${index}`)}
                    onChange={(value) =>
                      dispatch(
                        updateFishboneCause({ category: key, index, value }),
                      )
                    }
                    onRemove={() =>
                      dispatch(removeFishboneCause({ category: key, index }))
                    }
                  />
                ))}
              </div>

              <button
                type="button"
                className="add-link"
                onClick={() => dispatch(addFishboneCause(key))}
              >
                + Add cause
              </button>
            </div>
          );
        })}
      </div>
    </Section>
  );
}
