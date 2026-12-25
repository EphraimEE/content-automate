import React, { useState, useEffect } from 'react';
import ContentCalendar from '../components/ContentCalendar';
import {
  getScheduledPosts,
  listProjects,
  schedulePost,
  cancelPost,
  publishNow
} from '../api/client';
import { ScheduledPost, Project } from '../types';
import {
  Calendar as CalendarIcon,
  Clock,
  Send,
  Trash2,
  Plus,
  Loader2,
  CheckCircle2,
  AlertCircle,
  ExternalLink
} from 'lucide-react';
import { format, addDays, parseISO } from 'date-fns';

const Schedule = () => {
  const [posts, setPosts] = useState<ScheduledPost[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedPost, setSelectedPost] = useState<ScheduledPost | null>(null);
  const [loading, setLoading] = useState(true);

  // Quick Schedule Form State
  const [projectId, setProjectId] = useState<string>('');
  const [platform, setPlatform] = useState<string>('youtube');
  const [dateTime, setDateTime] = useState<string>(() => {
    const tomorrow = addDays(new Date(), 1);
    tomorrow.setHours(10, 0, 0, 0);
    return format(tomorrow, "yyyy-MM-dd'T'HH:mm");
  });

  const [submitting, setSubmitting] = useState(false);
  const [cancellingId, setCancellingId] = useState<string | null>(null);
  const [publishingId, setPublishingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const fetchData = async () => {
    try {
      const [postsRes, projectsRes] = await Promise.all([
        getScheduledPosts(),
        listProjects()
      ]);
      setPosts(postsRes.data || []);
      const projList = projectsRes.data?.items || [];
      setProjects(projList);
      if (projList.length > 0 && !projectId) {
        setProjectId(projList[0].id);
      }
      setError(null);
    } catch (err: any) {
      console.error('Error fetching schedule data:', err);
      setError('Could not load schedule or projects. Please check backend connection.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  const handleQuickSchedule = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!projectId) {
      setError('Please select a project to schedule.');
      return;
    }
    if (!dateTime) {
      setError('Please choose a release date and time.');
      return;
    }

    setSubmitting(true);
    setError(null);
    setSuccess(null);

    try {
      const isoDate = new Date(dateTime).toISOString();
      await schedulePost({
        project_id: projectId,
        platform,
        scheduled_at: isoDate
      });
      setSuccess(`Post scheduled on ${platform.toUpperCase()} for ${format(new Date(dateTime), 'MMM d, h:mm a')}`);
      await fetchData();
    } catch (err: any) {
      console.error('Failed to schedule post:', err);
      setError(err.response?.data?.detail || 'Failed to schedule post.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleCancelPost = async (id: string) => {
    setCancellingId(id);
    setError(null);
    try {
      await cancelPost(id);
      if (selectedPost?.id === id) {
        setSelectedPost(null);
      }
      await fetchData();
    } catch (err: any) {
      console.error('Failed to cancel post:', err);
      setError(err.response?.data?.detail || 'Failed to cancel post.');
    } finally {
      setCancellingId(null);
    }
  };

  const handlePublishNow = async (p: ScheduledPost) => {
    const projId = p.project_id || p.projectId;
    if (!projId) return;

    setPublishingId(p.id);
    setError(null);
    try {
      await publishNow(projId, p.platform as string);
      setSuccess(`Published ${p.platform.toUpperCase()} post immediately!`);
      await fetchData();
    } catch (err: any) {
      console.error('Publish now failed:', err);
      setError(err.response?.data?.detail || 'Failed to publish post immediately.');
    } finally {
      setPublishingId(null);
    }
  };

  const handleCalendarDateSelect = (date: Date) => {
    const selected = new Date(date);
    selected.setHours(12, 0, 0, 0);
    setDateTime(format(selected, "yyyy-MM-dd'T'HH:mm"));
  };

  const getPlatformBadgeColor = (plat: string) => {
    switch (plat.toLowerCase()) {
      case 'youtube':
        return 'bg-red-500/20 text-red-400 border-red-500/30';
      case 'tiktok':
        return 'bg-cyan-500/20 text-cyan-400 border-cyan-500/30';
      case 'twitter':
        return 'bg-sky-500/20 text-sky-400 border-sky-500/30';
      default:
        return 'bg-gray-700 text-gray-300';
    }
  };

  return (
    <div className="flex flex-col xl:flex-row gap-6 h-full pb-8">
      {/* Main Calendar Section */}
      <div className="flex-1 space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-white">Content Scheduler</h1>
            <p className="text-xs text-gray-400">
              Plan, stagger, and automate cross-platform publication for your generated videos.
            </p>
          </div>
          {posts.length > 0 && (
            <span className="text-xs font-medium px-3 py-1 bg-blue-500/10 text-blue-400 border border-blue-500/20 rounded-full">
              {posts.length} {posts.length === 1 ? 'post queued' : 'posts queued'}
            </span>
          )}
        </div>

        {error && (
          <div className="p-3 bg-red-900/40 border border-red-700/80 text-red-200 text-sm rounded-lg flex items-center justify-between">
            <div className="flex items-center space-x-2">
              <AlertCircle className="w-4 h-4 text-red-400 shrink-0" />
              <span>{error}</span>
            </div>
            <button onClick={() => setError(null)} className="text-xs text-red-300 hover:text-white">
              Dismiss
            </button>
          </div>
        )}

        {success && (
          <div className="p-3 bg-emerald-900/40 border border-emerald-700/80 text-emerald-200 text-sm rounded-lg flex items-center justify-between">
            <div className="flex items-center space-x-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
              <span>{success}</span>
            </div>
            <button onClick={() => setSuccess(null)} className="text-xs text-emerald-300 hover:text-white">
              Dismiss
            </button>
          </div>
        )}

        {loading ? (
          <div className="h-96 flex items-center justify-center bg-gray-800 rounded-xl border border-gray-700">
            <Loader2 className="w-8 h-8 animate-spin text-blue-500 mr-3" />
            <span className="text-gray-300">Loading schedule and calendar...</span>
          </div>
        ) : (
          <ContentCalendar
            posts={posts}
            selectedPostId={selectedPost?.id}
            onSelectPost={(post) => setSelectedPost(post)}
            onScheduleDate={handleCalendarDateSelect}
          />
        )}
      </div>

      {/* Sidebar: Quick Schedule Form & Upcoming Queue */}
      <div className="w-full xl:w-96 flex flex-col space-y-5">
        {/* Quick Schedule Panel */}
        <div className="bg-gray-800 rounded-xl p-5 border border-gray-700 shadow-lg">
          <div className="flex items-center space-x-2 mb-4">
            <Plus className="w-4 h-4 text-blue-400" />
            <h2 className="font-semibold text-white text-base">Quick Schedule Post</h2>
          </div>

          <form onSubmit={handleQuickSchedule} className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-gray-300 mb-1">
                Select Project
              </label>
              {projects.length === 0 ? (
                <div className="text-xs text-gray-500 italic p-2 bg-gray-900 rounded border border-gray-700">
                  No projects created yet. Create a project in the wizard first.
                </div>
              ) : (
                <select
                  value={projectId}
                  onChange={(e) => setProjectId(e.target.value)}
                  className="w-full bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-blue-500"
                >
                  {projects.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.prompt ? (p.prompt.length > 35 ? `${p.prompt.slice(0, 35)}...` : p.prompt) : `Project ${p.id.slice(0, 8)}`}
                    </option>
                  ))}
                </select>
              )}
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-gray-300 mb-1">
                  Target Platform
                </label>
                <select
                  value={platform}
                  onChange={(e) => setPlatform(e.target.value)}
                  className="w-full bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-blue-500 capitalize"
                >
                  <option value="youtube">YouTube</option>
                  <option value="tiktok">TikTok</option>
                  <option value="twitter">X (Twitter)</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-medium text-gray-300 mb-1">
                  Time & Date
                </label>
                <input
                  type="datetime-local"
                  value={dateTime}
                  onChange={(e) => setDateTime(e.target.value)}
                  className="w-full bg-gray-900 border border-gray-700 rounded-lg px-2.5 py-1.5 text-xs text-white focus:outline-none focus:border-blue-500"
                  required
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting || projects.length === 0}
              className="w-full py-2.5 bg-blue-600 hover:bg-blue-500 text-white font-medium text-sm rounded-lg transition-colors flex items-center justify-center space-x-2 disabled:opacity-50"
            >
              {submitting ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  <span>Scheduling...</span>
                </>
              ) : (
                <>
                  <CalendarIcon className="w-4 h-4" />
                  <span>Add to Schedule</span>
                </>
              )}
            </button>
          </form>
        </div>

        {/* Upcoming Posts List */}
        <div className="bg-gray-800 rounded-xl p-5 border border-gray-700 shadow-lg flex-1 flex flex-col min-h-[300px]">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center space-x-2">
              <Clock className="w-4 h-4 text-indigo-400" />
              <h2 className="font-semibold text-white text-base">Upcoming Queue</h2>
            </div>
            <span className="text-xs text-gray-500">{posts.length} total</span>
          </div>

          <div className="flex-1 overflow-y-auto space-y-3 max-h-[380px] pr-1">
            {posts.length === 0 ? (
              <div className="text-center py-8 text-gray-500 text-xs">
                <Clock className="w-8 h-8 mx-auto mb-2 opacity-40" />
                No scheduled posts yet.<br />Use the form above or click any calendar date to queue a release.
              </div>
            ) : (
              posts.map((post) => {
                const rawDate = post.scheduled_at || post.scheduledTime;
                const postDate = rawDate ? new Date(rawDate) : null;
                const isCancelling = cancellingId === post.id;
                const isPublishing = publishingId === post.id;

                return (
                  <div
                    key={post.id}
                    className="p-3 bg-gray-900/90 rounded-lg border border-gray-750 hover:border-gray-650 transition-colors"
                  >
                    <div className="flex items-center justify-between mb-1.5">
                      <span
                        className={`text-[10px] font-bold px-2 py-0.5 rounded border uppercase ${getPlatformBadgeColor(
                          post.platform as string
                        )}`}
                      >
                        {post.platform}
                      </span>
                      <span className="text-[11px] text-gray-400 flex items-center space-x-1">
                        <Clock className="w-3 h-3" />
                        <span>{postDate ? format(postDate, 'MMM d, h:mm a') : 'Scheduled'}</span>
                      </span>
                    </div>

                    <div className="text-xs text-gray-200 font-medium line-clamp-2 mb-2">
                      {post.project_prompt || `Project ${post.project_id?.slice(0, 8)}`}
                    </div>

                    <div className="flex items-center justify-between pt-2 border-t border-gray-800">
                      <span className="text-[10px] text-emerald-400 font-mono">
                        ● {post.status}
                      </span>
                      <div className="flex items-center space-x-1">
                        <button
                          onClick={() => handlePublishNow(post)}
                          disabled={isPublishing}
                          className="px-2 py-1 bg-gray-800 hover:bg-blue-600 text-gray-300 hover:text-white rounded text-[11px] transition-colors flex items-center space-x-1 disabled:opacity-50"
                          title="Publish Immediately"
                        >
                          {isPublishing ? (
                            <Loader2 className="w-3 h-3 animate-spin" />
                          ) : (
                            <>
                              <Send className="w-3 h-3" />
                              <span>Publish</span>
                            </>
                          )}
                        </button>
                        <button
                          onClick={() => handleCancelPost(post.id)}
                          disabled={isCancelling}
                          className="p-1 text-gray-400 hover:text-red-400 hover:bg-gray-800 rounded transition-colors disabled:opacity-50"
                          title="Cancel Post"
                        >
                          {isCancelling ? (
                            <Loader2 className="w-3 h-3 animate-spin" />
                          ) : (
                            <Trash2 className="w-3.5 h-3.5" />
                          )}
                        </button>
                      </div>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default Schedule;
