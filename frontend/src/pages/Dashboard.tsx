import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Plus, ArrowRight, Play, Clock, Sparkles } from 'lucide-react';
import AnalyticsDashboard from '../components/AnalyticsDashboard';
import { listProjects } from '../api/client';
import { Project } from '../types';

const Dashboard: React.FC = () => {
  const [recentProjects, setRecentProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchRecent = async () => {
      try {
        const res = await listProjects();
        setRecentProjects((res.data.items || []).slice(0, 5));
      } catch (err) {
        console.error('Failed to load recent projects:', err);
      } finally {
        setLoading(false);
      }
    };
    fetchRecent();
  }, []);

  return (
    <div className="space-y-8 max-w-7xl mx-auto pb-12">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight">Mission Control</h1>
          <p className="text-xs text-gray-400 mt-1">
            Automate scriptwriting, voiceover synthesis, and multi-platform publishing.
          </p>
        </div>
        <Link
          to="/projects/new"
          className="inline-flex items-center gap-2 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 text-white px-4 py-2.5 rounded-lg text-sm font-medium shadow-md transition"
        >
          <Plus className="w-4 h-4" />
          Create New Project
        </Link>
      </div>

      {/* Analytics Overview Cards */}
      <AnalyticsDashboard />

      {/* Recent Projects Section */}
      <div className="bg-gray-800 rounded-xl border border-gray-700 p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold text-white">Recent Projects</h2>
          <Link
            to="/projects"
            className="text-xs text-blue-400 hover:text-blue-300 font-medium flex items-center gap-1"
          >
            View All <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>

        {loading ? (
          <div className="text-xs text-gray-500 py-6 text-center">Loading recent projects...</div>
        ) : recentProjects.length === 0 ? (
          <div className="text-center py-8 bg-gray-900/40 rounded-lg border border-gray-700/50 space-y-3">
            <Sparkles className="w-8 h-8 text-gray-600 mx-auto" />
            <p className="text-sm text-gray-400 font-medium">No projects created yet</p>
            <Link
              to="/projects/new"
              className="inline-block text-xs bg-blue-600 hover:bg-blue-500 text-white px-3 py-1.5 rounded-md"
            >
              Generate your first video
            </Link>
          </div>
        ) : (
          <div className="divide-y divide-gray-700/60">
            {recentProjects.map((p) => (
              <div key={p.id} className="py-3.5 flex items-center justify-between gap-4">
                <div className="min-w-0 flex-1">
                  <Link
                    to={`/projects/${p.id}`}
                    className="text-sm font-medium text-white hover:text-blue-400 truncate block transition"
                  >
                    {p.prompt || 'Untitled Project'}
                  </Link>
                  <div className="flex items-center gap-2 text-xs text-gray-400 mt-0.5">
                    <span className="capitalize">{p.style} style</span>
                    <span>•</span>
                    <span className="uppercase text-[10px] bg-gray-900 px-2 py-0.5 rounded text-gray-300 border border-gray-700/50">
                      {p.status}
                    </span>
                  </div>
                </div>

                <div className="flex items-center gap-3">
                  <Link
                    to={`/projects/${p.id}`}
                    className="px-3 py-1.5 bg-gray-700 hover:bg-gray-600 text-xs font-medium text-white rounded-lg transition"
                  >
                    Open Studio
                  </Link>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

export default Dashboard;
