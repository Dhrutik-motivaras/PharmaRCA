// One labelled input, select or textarea.
// The "AI suggested" badge is visible only while `ai` is true; the slice
// removes a field's path as soon as the user edits it.
export default function Field({
  label,
  value,
  onChange,
  ai = false,
  placeholder = '',
  type = 'text',
  options,
  multiline = false,
  rows = 3,
  hint = '',
}) {
  const handleChange = (event) => onChange(event.target.value);

  let control;
  if (options) {
    control = (
      <select className="control" value={value ?? ''} onChange={handleChange}>
        <option value="">Select…</option>
        {options.map((option) => (
          <option key={option} value={option}>
            {option}
          </option>
        ))}
      </select>
    );
  } else if (multiline) {
    control = (
      <textarea
        className="control"
        rows={rows}
        value={value ?? ''}
        placeholder={placeholder}
        onChange={handleChange}
      />
    );
  } else {
    control = (
      <input
        className="control"
        type={type}
        value={value ?? ''}
        placeholder={placeholder}
        onChange={handleChange}
      />
    );
  }

  return (
    <label className={`field${ai ? ' ai-filled' : ''}`}>
      <span className="field-label">
        {label}
        {ai && <span className="ai-badge">AI suggested</span>}
      </span>
      {control}
      {hint && <span className="field-hint">{hint}</span>}
    </label>
  );
}
