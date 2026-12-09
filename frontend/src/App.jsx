import { useEffect } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import AIPanel from './components/AIPanel';
import CapaTable from './components/CapaTable';
import FiveWhys from './components/FiveWhys';
import Fishbone from './components/Fishbone';
import IncidentForm from './components/IncidentForm';
import MissingEvidence from './components/MissingEvidence';
import RootCauses from './components/RootCauses';
import SaveBar from './components/SaveBar';
import SavedList from './components/SavedList';
import { loadInvestigations, resetForm } from './rcaSlice';
import './App.css';

function App() {
  const dispatch = useDispatch();
  const aiStatus = useSelector((state) => state.rca.aiStatus);
  const rcaNumber = useSelector((state) => state.rca.rcaNumber);
  const resetToken = useSelector((state) => state.rca.resetToken);

  // Load the saved list once when the app opens.
  useEffect(() => {
    dispatch(loadInvestigations());
  }, [dispatch]);

  return (
    <div className="app">
      <header className="topbar">
        <div className="topbar-inner">
          <div className="brand">
            <span className="brand-mark">RCA</span>
            <div>
              <div className="brand-name">PharmaRCA</div>
              <div className="brand-sub">
                API manufacturing · deviation analysis
              </div>
            </div>
          </div>

          <div className="topbar-actions">
            {rcaNumber && <span className="rca-tag">{rcaNumber}</span>}
            <button
              type="button"
              className="btn btn-outline"
              onClick={() => dispatch(resetForm())}
            >
              New Investigation
            </button>
          </div>
        </div>
      </header>

      <div className="page">
        {aiStatus === 'done' && (
          <div className="banner">
            <span className="banner-icon" aria-hidden="true">
              !
            </span>
            <p>
              <strong>AI-generated suggestions.</strong> Review and confirm
              before saving.
            </p>
          </div>
        )}

        <main className="workspace">
          {/* LEFT: the editable RCA report */}
          <div className="form-column">
            <IncidentForm />
            <FiveWhys />
            <Fishbone />
            <RootCauses />
            <MissingEvidence />
            <CapaTable />
            <SaveBar />
          </div>

          {/* RIGHT: AI assistant and saved records */}
          <aside className="side-column">
            {/* The key clears the panel's local file/text when reset. */}
            <AIPanel key={resetToken} />
            <SavedList />
          </aside>
        </main>
      </div>
    </div>
  );
}

export default App;
