import { useDispatch, useSelector } from 'react-redux';
import { loadInvestigations, saveInvestigation, setReviewed } from '../rcaSlice';

export default function SaveBar() {
  const dispatch = useDispatch();
  const {
    reviewed,
    savedId,
    saveStatus,
    saveError,
    savedMessage,
  } = useSelector((state) => state.rca);

  const saving = saveStatus === 'saving';

  const handleSave = async () => {
    try {
      await dispatch(saveInvestigation()).unwrap();
      dispatch(loadInvestigations());
    } catch {
      // The error message is already stored in Redux.
    }
  };

  return (
    <div className="card save-bar">
      <label className="review-check">
        <input
          type="checkbox"
          checked={reviewed}
          onChange={(event) => dispatch(setReviewed(event.target.checked))}
        />
        <span>
          I have reviewed these causes and they are confirmed by a qualified
          person
        </span>
      </label>

      <div className="save-actions">
        {saveStatus === 'error' && <span className="error-text">{saveError}</span>}
        {savedMessage && <span className="success-text">{savedMessage}</span>}
        <button
          type="button"
          className="btn btn-primary"
          onClick={handleSave}
          disabled={!reviewed || saving}
        >
          {saving
            ? 'Saving…'
            : savedId
              ? 'Update Investigation'
              : 'Save Investigation'}
        </button>
      </div>
    </div>
  );
}
