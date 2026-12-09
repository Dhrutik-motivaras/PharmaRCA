// A numbered card that wraps each RCA section.
export default function Section({ number, title, subtitle, actions, children }) {
  return (
    <section className="card section">
      <header className="section-head">
        <div className="section-heading">
          <span className="section-number">{number}</span>
          <div>
            <h2>{title}</h2>
            {subtitle && <p className="section-subtitle">{subtitle}</p>}
          </div>
        </div>
        {actions && <div className="section-actions">{actions}</div>}
      </header>
      {children}
    </section>
  );
}
