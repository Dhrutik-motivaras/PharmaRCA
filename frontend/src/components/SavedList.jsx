import { useDispatch, useSelector } from 'react-redux';
import { loadInvestigation, loadInvestigations } from '../rcaSlice';

export default function SavedList() {
  const dispatch = useDispatch();
  const {
    savedList,
    savedId,
    listStatus,
    listError,
    loadingId,
    loadError,
  } = useSelector((state) => state.rca);

  // Ignore any malformed rows instead of crashing the list.
  const items = savedList.filter((item) => item && typeof item === 'object');

  return (
    <section className="card saved-card">
      <div className="saved-head">
        <h2>Saved investigations</h2>
        <button
          type="button"
          className="add-link"
          onClick={() => dispatch(loadInvestigations())}
        >
          {listStatus === 'loading' ? 'Loading…' : 'Refresh'}
        </button>
      </div>

      {listError && <p className="error-text">{listError}</p>}
      {loadError && <p className="error-text">{loadError}</p>}

      {items.length === 0 && listStatus !== 'error' && (
        <p className="muted small">
          {listStatus === 'loading'
            ? 'Loading investigations…'
            : 'No investigations saved yet.'}
        </p>
      )}

      <ul className="saved-list">
        {items.map((item, index) => (
          <li key={item.id ?? index}>
            <button
              type="button"
              className={`saved-item${savedId === item.id ? ' active' : ''}`}
              onClick={() => dispatch(loadInvestigation(item.id))}
              disabled={loadingId === item.id}
            >
              <span className="saved-item-top">
                <span className="rca-number">
                  {item.rca_number || `#${item.id}`}
                </span>
                <span className="status-pill">{item.status || 'saved'}</span>
              </span>
              <span className="saved-title">
                {/* Display-only fallback: the stored title is not changed. */}
                {String(item.title || item.form?.title || '').trim() ||
                  'Untitled investigation'}
              </span>
              <span className="saved-meta">
                Batch {item.batch_number || '—'}
                {loadingId === item.id ? ' · Loading…' : ''}
              </span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
