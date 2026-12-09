import { useDispatch, useSelector } from 'react-redux';
import Field from './Field';
import Section from './Section';
import { updateFormField } from '../rcaSlice';
import { SEVERITIES } from '../rcaSchema';

export default function IncidentForm() {
  const dispatch = useDispatch();
  const { form, aiFields } = useSelector((state) => state.rca);

  const isAi = (key) => aiFields.includes(`form.${key}`);
  const set = (key) => (value) => dispatch(updateFormField({ key, value }));

  return (
    <Section
      number="01"
      title="Incident details"
      subtitle="Auto-filled from the source document, then editable by you."
    >
      <div className="grid grid-2">
        <div className="span-2">
          <Field
            label="Title"
            value={form.title}
            onChange={set('title')}
            ai={isAi('title')}
            placeholder="e.g. Out-of-spec assay after drying"
          />
        </div>

        <Field
          label="Batch number"
          value={form.batch_number}
          onChange={set('batch_number')}
          ai={isAi('batch_number')}
          placeholder="e.g. API-2401-017"
        />
        <Field
          label="Product name"
          value={form.product_name}
          onChange={set('product_name')}
          ai={isAi('product_name')}
          placeholder="e.g. Atorvastatin calcium"
        />
        <Field
          label="Process stage"
          value={form.process_stage}
          onChange={set('process_stage')}
          ai={isAi('process_stage')}
          placeholder="e.g. Crystallization"
        />
        <Field
          label="Equipment"
          value={form.equipment}
          onChange={set('equipment')}
          ai={isAi('equipment')}
          placeholder="e.g. Reactor R-204"
        />
        <Field
          label="Date of occurrence"
          value={form.date_of_occurrence}
          onChange={set('date_of_occurrence')}
          ai={isAi('date_of_occurrence')}
          placeholder="YYYY-MM-DD"
        />
        <Field
          label="Severity"
          value={form.severity}
          onChange={set('severity')}
          ai={isAi('severity')}
          options={SEVERITIES}
        />

        <div className="span-2">
          <Field
            label="Description"
            value={form.description}
            onChange={set('description')}
            ai={isAi('description')}
            multiline
            rows={4}
            placeholder="What happened, where and when?"
          />
        </div>
        <div className="span-2">
          <Field
            label="Immediate action"
            value={form.immediate_action}
            onChange={set('immediate_action')}
            ai={isAi('immediate_action')}
            multiline
            rows={3}
            placeholder="Containment or immediate correction taken"
          />
        </div>
      </div>
    </Section>
  );
}
