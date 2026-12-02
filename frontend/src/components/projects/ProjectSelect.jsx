import { Field, Select } from '../ui/Field';

/** A labelled dropdown of the user's projects. */
export default function ProjectSelect({ projects, value, onChange, label = 'Project', className }) {
  return (
    <Field label={label} className={className}>
      {(props) => (
        <Select {...props} value={value || ''} onChange={(event) => onChange(event.target.value)} disabled={!projects.length}>
          {projects.length === 0 ? <option value="">No projects yet</option> : projects.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}
        </Select>
      )}
    </Field>
  );
}
