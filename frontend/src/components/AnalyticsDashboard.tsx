import React, { useEffect, useState } from 'react';
import { PlayCircle, Clock, CheckCircle, AlertTriangle, Layers, Send } from 'lucide-react';
import { getOverview } from '../api/client';

interface OverviewData {
  total_projects: number;
  projects_by_status: Record<string, number>;
  upcoming_posts: number;
}

const AnalyticsDashboard: React.FC = () => {
  const [data, setData] = useState<OverviewData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchStats = async () => {
      try {
        const res = await getOverview();
        setData(res.data as any);
      } catch (err) {
        console.error('Failed to fetch analytics overview:', err);
      } finally {
        setLoading(false);
      }
    };
    fetchStats();
  }, []);

  const total = data?.total_projects || 0;
  const ready = data?.projects_by_status?.ready || 0;
  const published = data?.projects_by_status?.published || 0;
  const upcoming = data?.upcoming_posts || 0;
  const failed = data?.projects_by_status?.failed || 0;

  const stats = [
    {
      label: 'Total Projects',
      value: loading ? '-' : total.toString(),
      sub: 'All created jobs',
      icon: <Layers className="w-6 h-6 text-blue-400" />,
      color: 'border-blue-500/30 bg-blue-500/5',
    },
    {
      label: 'Ready / Complete',
      value: loading ? '-' : (ready + published).toString(),
      sub: `${ready} ready, ${published} published`,
      icon: <CheckCircle className="w-6 h-6 text-green-400" />,
      color: 'border-green-500/30 bg-green-500/5',
    },
    {
      label: 'Queued Releases',
      value: loading ? '-' : upcoming.toString(),
      sub: 'Scheduled in queue',
      icon: <Clock className="w-6 h-6 text-yellow-400" />,
      color: 'border-yellow-500/30 bg-yellow-500/5',
    },
    {
      label: 'Failed Steps',
      value: loading ? '-' : failed.toString(),
      sub: 'Need attention',
      icon: <AlertTriangle className="w-6 h-6 text-red-400" />,
      color: 'border-red-500/30 bg-red-500/5',
    },
  ];

  return (
    <div className="space-y-6">
      {/* 4 Stat Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {stats.map((s) => (
          <div
            key={s.label}
            className={`p-5 rounded-xl border ${s.color} bg-gray-800/80 backdrop-blur flex items-center justify-between shadow-sm`}
          >
            <div>
              <div className="text-gray-400 text-xs uppercase tracking-wider font-medium">{s.label}</div>
              <div className="text-3xl font-extrabold text-white mt-1">{s.value}</div>
              <div className="text-xs text-gray-500 mt-0.5">{s.sub}</div>
            </div>
            <div className="p-3 bg-gray-900/60 rounded-xl border border-gray-700/50">{s.icon}</div>
          </div>
        ))}
      </div>

      {/* Production Automation Pipeline Status */}
      <div className="bg-gray-800 rounded-xl border border-gray-700 p-6 shadow-sm">
        <h3 className="text-base font-semibold text-white mb-2 flex items-center gap-2">
          <PlayCircle className="w-5 h-5 text-indigo-400" />
          Multi-Platform Content Automation Engine
        </h3>
        <p className="text-xs text-gray-400 mb-6">
          Content Autopilot transforms a single topic or prompt into complete social-ready assets across all channels.
        </p>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="p-4 rounded-lg bg-gray-900/60 border border-gray-700/60 space-y-1.5">
            <div className="text-xs font-semibold text-red-400 flex items-center gap-1.5">
              <span>●</span> YouTube Shorts
            </div>
            <p className="text-xs text-gray-300">
              Generates high-CTR 9:16 Shorts with SEO-optimized titles, descriptions, and tag arrays.
            </p>
          </div>

          <div className="p-4 rounded-lg bg-gray-900/60 border border-gray-700/60 space-y-1.5">
            <div className="text-xs font-semibold text-teal-400 flex items-center gap-1.5">
              <span>●</span> TikTok
            </div>
            <p className="text-xs text-gray-300">
              Creates trending hook captions paired with relevant algorithmic hashtag clusters.
            </p>
          </div>

          <div className="p-4 rounded-lg bg-gray-900/60 border border-gray-700/60 space-y-1.5">
            <div className="text-xs font-semibold text-sky-400 flex items-center gap-1.5">
              <span>●</span> X (Twitter)
            </div>
            <p className="text-xs text-gray-300">
              Crafts concise 280-character post copy and thread hooks optimized for viral engagement.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};

export default AnalyticsDashboard;
