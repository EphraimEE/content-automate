import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { listProjects, deleteProject } from '../api/client';
import { Project } from '../types';
import { Plus, Trash2, Video, Eye, Loader2, Sparkles } from 'lucide-react';

const Projects = () => {
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');

  const fetchProjects = async () => {
    try {
      const res = await listProjects();
      setProjects(res.data.items || []);
    } catch (err) {
      console.error('Failed to fetch projects:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchProjects();
  }, []);

  const handleDelete = async (id: string, e: React.MouseEvent) => {
    e.preventDefault();
    if (!window.confirm('Are you sure you want to delete this project?')) return;
    try {
      await deleteProject(id);
      setProjects(prev => prev.filter(p => p.id !== id));
    } catch (err) {
      console.error('Failed to delete project:', err);
    }
  };

  const filtered = projects.filter(p => 
    (p.prompt || p.topic || '').toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="space-y-6">
      {/* Header Bar */}
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Content Projects</h1>
          <p className="text-sm text-gray-400">Manage and distribute your automated video campaigns.</p>
        </div>
        <Link
          to="/projects/new"
          className="bg-blue-600 hover:bg-blue-500 text-white px-4 py-2.5 rounded-lg flex items-center space-x-2 font-medium transition-colors shadow-lg shadow-blue-900/30"
        >
          <Plus size={18} />
          <span>New Project</span>
        </Link>
      </div>

      {/* Search Input */}
      <div className="bg-gray-800 p-4 rounded-xl border border-gray-700 flex items-center justify-between">
        <input
          type="text"
          placeholder="Search by topic or prompt..."
          className="bg-gray-900 border border-gray-700 rounded-lg px-4 py-2 text-white placeholder-gray-500 w-full sm:w-80 focus:outline-none focus:border-blue-500 text-sm"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <span className="text-xs text-gray-500 ml-4">{filtered.length} project(s)</span>
      </div>

      {/* Projects Table / Grid */}
      {loading ? (
        <div className="py-20 text-center text-gray-400 flex flex-col items-center justify-center space-y-3">
          <Loader2 className="w-8 h-8 animate-spin text-blue-500" />
          <p className="text-sm">Loading projects...</p>
        </div>
      ) : filtered.length === 0 ? (
        <div className="bg-gray-800 rounded-xl p-12 text-center border border-gray-700 space-y-4">
          <div className="w-16 h-16 bg-blue-600/10 text-blue-400 rounded-2xl flex items-center justify-center mx-auto">
            <Sparkles size={32} />
          </div>
          <h3 className="text-lg font-semibold text-white">No projects found</h3>
          <p className="text-sm text-gray-400 max-w-sm mx-auto">
            {search ? 'No projects matched your search query.' : 'Create your first automated content campaign to get started.'}
          </p>
          <Link
            to="/projects/new"
            className="inline-flex items-center space-x-2 bg-blue-600 hover:bg-blue-500 text-white px-5 py-2.5 rounded-lg font-medium text-sm transition-colors"
          >
            <Plus size={16} />
            <span>Create Content</span>
          </Link>
        </div>
      ) : (
        <div className="bg-gray-800 rounded-xl overflow-hidden border border-gray-700 shadow-xl">
          <div className="overflow-x-auto">
            <table className="w-full text-left">
              <thead className="bg-gray-900 border-b border-gray-700 text-xs font-semibold text-gray-400 uppercase tracking-wider">
                <tr>
                  <th className="p-4">Prompt & Topic</th>
                  <th className="p-4">Style</th>
                  <th className="p-4">Status</th>
                  <th className="p-4">Platforms</th>
                  <th className="p-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-700/60">
                {filtered.map(p => (
                  <tr key={p.id} className="hover:bg-gray-750 transition-colors">
                    <td className="p-4 max-w-md">
                      <Link to={`/projects/${p.id}`} className="font-medium text-white hover:text-blue-400 line-clamp-1 transition-colors">
                        {p.prompt}
                      </Link>
                      <div className="text-xs text-gray-500 mt-0.5">ID: {p.id.slice(0, 8)}...</div>
                    </td>
                    <td className="p-4 text-sm text-gray-300 capitalize">
                      {p.style}
                    </td>
                    <td className="p-4">
                      <span className={`px-2.5 py-1 rounded-full text-xs font-medium ${
                        p.status === 'ready' ? 'bg-green-900/60 text-green-300 border border-green-700' :
                        p.status === 'failed' ? 'bg-red-900/60 text-red-300 border border-red-700' :
                        p.status === 'published' ? 'bg-blue-900/60 text-blue-300 border border-blue-700' :
                        'bg-yellow-900/60 text-yellow-300 border border-yellow-700'
                      }`}>
                        {p.status}
                      </span>
                    </td>
                    <td className="p-4 text-sm text-gray-400">
                      <div className="flex space-x-1.5">
                        {(p.target_platforms || []).map((plat: any) => (
                          <span key={plat} className="px-2 py-0.5 bg-gray-900 rounded text-xs text-gray-300 capitalize border border-gray-700">
                            {plat}
                          </span>
                        ))}
                      </div>
                    </td>
                    <td className="p-4 text-right">
                      <div className="flex items-center justify-end space-x-2">
                        <Link
                          to={`/projects/${p.id}`}
                          className="p-1.5 bg-gray-700 hover:bg-gray-600 rounded text-gray-300 hover:text-white transition-colors"
                          title="View Studio"
                        >
                          <Eye size={16} />
                        </Link>
                        <button
                          type="button"
                          onClick={(e) => handleDelete(p.id, e)}
                          className="p-1.5 bg-red-900/40 hover:bg-red-800 text-red-300 rounded transition-colors"
                          title="Delete Project"
                        >
                          <Trash2 size={16} />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};

export default Projects;
