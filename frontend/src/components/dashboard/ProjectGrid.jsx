import { FolderGit2, Clock3, Code2, ArrowRight, Plus } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

export default function ProjectGrid({ projects }) {
  // Navigation is used when a person clicks a project card.
  const navigate = useNavigate();

  return (
    <section>
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-lg font-bold text-slate-800">Your Projects</h2>
        <button onClick={() => navigate('/projects')} className="text-sm font-semibold text-indigo-600 hover:text-indigo-700 flex items-center gap-1">
          View All <ArrowRight className="w-4 h-4" />
        </button>
      </div>
      
      {/* Choose either project cards or a helpful first-project message. */}
      {projects && projects.length > 0 ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {projects.map((project) => (
            <div key={project.id} className="bg-white/90 p-5 rounded-2xl border border-slate-200 shadow-sm hover:-translate-y-0.5 hover:border-indigo-300 hover:shadow-lg hover:shadow-indigo-100/70 transition-all group cursor-pointer" onClick={() => navigate('/projects')}>
              <div className="flex justify-between items-start mb-3">
                <div className="flex items-center gap-2">
                  <div className="rounded-lg bg-indigo-50 p-2"><FolderGit2 className="w-4 h-4 text-indigo-600" /></div>
                  <h3 className="font-semibold text-slate-800 group-hover:text-indigo-700 transition-colors">{project.name}</h3>
                </div>
                <span className={`px-2 py-0.5 text-[10px] font-bold uppercase rounded-full border ${
                  'bg-emerald-50 text-emerald-700 border-emerald-200'
                }`}>
                  Ready
                </span>
              </div>
              <p className="text-sm text-slate-500 mb-4 line-clamp-2 min-h-10">{project.description || 'Workspace connected and ready for your next agent task.'}</p>
              
              <div className="space-y-2 text-xs">
                <div className="flex items-center gap-2 text-slate-600">
                  <Code2 className="w-4 h-4 text-slate-400" />
                  <span className="truncate">{project.repository_path || 'Workspace path not configured'}</span>
                </div>
                <div className="flex items-center justify-between text-slate-600">
                  <div className="flex items-center gap-2">
                    <Clock3 className="w-4 h-4 text-slate-400" />
                    <span>Ready to run</span>
                  </div>
                  <span className="text-slate-400">{project.created_at ? new Date(project.created_at).toLocaleDateString() : 'New project'}</span>
                </div>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="bg-slate-50 rounded-xl border border-dashed border-slate-300 p-8 text-center">
          <FolderGit2 className="w-10 h-10 text-indigo-400 mx-auto mb-3" />
          <h3 className="text-slate-700 font-medium mb-1">No Projects Found</h3>
          <p className="text-sm text-slate-500 mb-4">You haven't created any projects yet.</p>
          <button onClick={() => navigate('/projects/new')} className="bg-indigo-600 text-white px-4 py-2 rounded-lg text-sm font-semibold hover:bg-indigo-700 transition-colors inline-flex items-center gap-2">
            <Plus className="w-4 h-4" /> Create Your First Project
          </button>
        </div>
      )}
    </section>
  );
}
