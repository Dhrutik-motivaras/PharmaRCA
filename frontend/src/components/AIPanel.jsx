import { useRef, useState } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import AnalysisProgress from './AnalysisProgress';
import {
  clearAiNotice,
  extractPdf,
  prepareAnalysis,
  runAnalysis,
} from '../rcaSlice';

const TABS = [
  { id: 'pdf', label: 'Upload PDF' },
  { id: 'text', label: 'Paste Text' },
  { id: 'email', label: 'Paste Email' },
];

export default function AIPanel() {
  const dispatch = useDispatch();
  const { aiStatus, errorMessage, sourceText } = useSelector(
    (state) => state.rca,
  );

  const loading = aiStatus === 'loading';
  const [tab, setTab] = useState('pdf');
  const [file, setFile] = useState(null);
  const [text, setText] = useState('');
  const [email, setEmail] = useState('');
  const [localError, setLocalError] = useState('');
  const fileInputRef = useRef(null);
  const error = localError || errorMessage;

  const clearFile = () => {
    setFile(null);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const handleFile = (event) => {
    const picked = event.target.files?.[0] || null;
    setLocalError('');

    if (!picked) {
      setFile(null);
      return;
    }
    if (!picked.name.toLowerCase().endsWith('.pdf')) {
      setFile(null);
      setLocalError('Only PDF files are accepted. Choose a .pdf file.');
      if (fileInputRef.current) fileInputRef.current.value = '';
      return;
    }
    setFile(picked);
  };

  const handleAnalyze = async () => {
    setLocalError('');

    if (tab === 'pdf') {
      if (!file) {
        setLocalError('Choose a PDF file first.');
        return;
      }
      // A new analysis always starts from a clean draft.
      dispatch(prepareAnalysis());

      try {
        // 1) Extract the PDF text, 2) send that text to the AI workflow.
        const extracted = await dispatch(extractPdf(file)).unwrap();
        if (!extracted || !extracted.trim()) return; // slice shows the message
        await dispatch(runAnalysis(extracted)).unwrap();
      } catch {
        // The error message is already stored in Redux.
      }
      return;
    }

    const source = (tab === 'text' ? text : email).trim();
    if (!source) {
      setLocalError(
        tab === 'text'
          ? 'Paste the deviation text before analyzing.'
          : 'Paste the email text before analyzing.',
      );
      return;
    }

    // Only the active tab's text is analysed, and it replaces the old draft.
    dispatch(prepareAnalysis());

    try {
      await dispatch(runAnalysis(source)).unwrap();
    } catch {
      // The error message is already stored in Redux.
    }
  };

  return (
    <section className="card ai-panel">
      <header className="ai-head">
        <div>
          <h2>
            AI Assistant <span className="ai-chip">AI</span>
          </h2>
          <p className="section-subtitle">
            Draft a complete RCA from a deviation document.
          </p>
        </div>
      </header>

      <div className="ai-body">
        <div className="tabs" role="tablist" aria-label="Source type">
          {TABS.map((item) => (
            <button
              key={item.id}
              type="button"
              role="tab"
              aria-selected={tab === item.id}
              className={`tab${tab === item.id ? ' active' : ''}`}
              onClick={() => {
                if (item.id === tab) return;
                setTab(item.id);
                setLocalError('');
                // Do not keep showing the other tab's result or source hint.
                if (!loading) dispatch(clearAiNotice());
              }}
            >
              {item.label}
            </button>
          ))}
        </div>

        {tab === 'pdf' && (
          <div className="stack-tight">
            <label className="dropzone" htmlFor="rca-pdf">
              <input
                ref={fileInputRef}
                id="rca-pdf"
                className="sr-only"
                type="file"
                accept=".pdf"
                onChange={handleFile}
              />
              <span className="dropzone-title">Upload deviation PDF</span>
              <span className="hint">
                PDF only. The text is extracted, then analysed.
              </span>
            </label>

            {file && (
              <div className="file-chip">
                <span className="file-tag">PDF</span>
                <span className="file-name">{file.name}</span>
                <button
                  type="button"
                  className="icon-btn"
                  onClick={clearFile}
                  aria-label="Remove PDF"
                >
                  ×
                </button>
              </div>
            )}
          </div>
        )}

        {tab === 'text' && (
          <div className="stack-tight">
            <textarea
              className="control source-textarea"
              value={text}
              placeholder="Paste the deviation report, batch record excerpt or investigation notes…"
              onChange={(event) => setText(event.target.value)}
            />
            <span className="hint">{text.trim().length} characters · minimum 30</span>
          </div>
        )}

        {tab === 'email' && (
          <div className="stack-tight">
            <textarea
              className="control source-textarea"
              value={email}
              placeholder="Paste the email thread about the deviation…"
              onChange={(event) => setEmail(event.target.value)}
            />
            <span className="hint">
              {email.trim().length} characters · minimum 30
            </span>
          </div>
        )}

        <button
          type="button"
          className="btn btn-primary analyze-btn"
          onClick={handleAnalyze}
          disabled={loading}
        >
          {loading ? 'Analyzing…' : 'Analyze with AI'}
        </button>

        {error && (
          <div className="alert alert-error" role="alert">
            {error}
          </div>
        )}

        {loading && <AnalysisProgress />}

        {!loading && aiStatus === 'done' && (
          <div className="alert alert-success">
            AI draft ready. Review the suggestions on the left.
          </div>
        )}

        {!loading && aiStatus === 'idle' && !error && (
          <p className="hint">
            Fields fill automatically after analysis and stay fully editable.
          </p>
        )}

        {!loading && aiStatus === 'done' && sourceText && (
          <p className="hint">Source text: {sourceText.length} characters.</p>
        )}
      </div>
    </section>
  );
}
