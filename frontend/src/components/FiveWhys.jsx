import { useDispatch, useSelector } from 'react-redux';
import Field from './Field';
import Section from './Section';
import { updateWhy } from '../rcaSlice';

export default function FiveWhys() {
  const dispatch = useDispatch();
  const { fiveWhys, aiFields } = useSelector((state) => state.rca);

  return (
    <Section
      number="02"
      title="5 Whys"
      subtitle="Follow the causal chain from the symptom to the process failure."
    >
      {fiveWhys.length === 0 ? (
        <p className="empty-state">
          No 5 Whys yet. Run the AI analysis to draft them from the source
          document.
        </p>
      ) : (
        <div className="why-list">
          {fiveWhys.map((row, index) => (
            <div className="why-row" key={index}>
              <div className="why-index">
                <span>Why</span>
                <input
                  className="why-number"
                  type="number"
                  min="1"
                  value={row.why}
                  aria-label={`Why number for row ${index + 1}`}
                  onChange={(event) =>
                    dispatch(
                      updateWhy({
                        index,
                        key: 'why',
                        value: event.target.value,
                      }),
                    )
                  }
                />
              </div>
              <div className="why-fields">
                <div className="span-2">
                  <Field
                    label="Question"
                    value={row.question}
                    onChange={(value) =>
                      dispatch(updateWhy({ index, key: 'question', value }))
                    }
                    ai={aiFields.includes(`fiveWhys.${index}.question`)}
                    placeholder="Why did this happen?"
                  />
                </div>
                <Field
                  label="Answer"
                  value={row.answer}
                  onChange={(value) =>
                    dispatch(updateWhy({ index, key: 'answer', value }))
                  }
                  ai={aiFields.includes(`fiveWhys.${index}.answer`)}
                  multiline
                  rows={2}
                />
                <Field
                  label="Evidence"
                  value={row.evidence}
                  onChange={(value) =>
                    dispatch(updateWhy({ index, key: 'evidence', value }))
                  }
                  ai={aiFields.includes(`fiveWhys.${index}.evidence`)}
                  placeholder="Fact from the batch record"
                />
              </div>
            </div>
          ))}
        </div>
      )}
    </Section>
  );
}
