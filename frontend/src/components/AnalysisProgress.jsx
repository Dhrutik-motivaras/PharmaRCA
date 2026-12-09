import { useEffect, useState } from 'react';

// The backend answers once, at the end, so this is a timed visual progress.
// The durations only drive the animation, never the request itself.
const STEPS = [
  { label: 'Extracting details', duration: 3000 },
  { label: '5 Whys', duration: 5000 },
  { label: 'Fishbone', duration: 4500 },
  { label: 'Root causes', duration: 5500 },
  { label: 'Missing evidence', duration: 4000 },
  { label: 'CAPA', duration: 4500 },
];

function stepIndex(elapsed) {
  let total = 0;
  for (let index = 0; index < STEPS.length; index += 1) {
    total += STEPS[index].duration;
    if (elapsed < total) return index;
  }
  return STEPS.length - 1;
}

// Mounted only while an analysis runs, so it starts from zero every time.
export default function AnalysisProgress() {
  const [elapsed, setElapsed] = useState(0);

  useEffect(() => {
    const startedAt = Date.now();
    const timer = setInterval(() => setElapsed(Date.now() - startedAt), 400);
    return () => clearInterval(timer);
  }, []);

  const activeIndex = stepIndex(elapsed);

  return (
    <div className="progress">
      <div className="progress-head">
        <span>Building the RCA</span>
        <span className="muted small">{Math.floor(elapsed / 1000)}s</span>
      </div>
      <ul className="steps">
        {STEPS.map((step, index) => (
          <li
            key={step.label}
            className={`step${index < activeIndex ? ' done' : ''}${
              index === activeIndex ? ' active' : ''
            }`}
          >
            <span className="step-icon" aria-hidden="true">
              {index < activeIndex ? '✓' : ''}
            </span>
            {step.label}
          </li>
        ))}
      </ul>
      <p className="hint">Analysis usually takes 10–30 seconds.</p>
    </div>
  );
}
