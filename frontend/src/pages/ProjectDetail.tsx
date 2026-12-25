import React, { useEffect, useState } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import {
  ArrowLeft,
  Sparkles,
  Play,
  Volume2,
  Share2,
  Calendar,
  Trash2,
  CheckCircle,
  AlertCircle,
  Loader2,
  Save,
  Clock,
  Send,
  Video
} from 'lucide-react';
import {
  getProject,
  updateProject,
  deleteProject,
  runFullPipeline,
  generateAudio,
  publishNow,
  schedulePost,
  listVoices
} from '../api/client';
import { Project, ProjectStatus, Platform } from '../types';
import VideoPreview from '../components/VideoPreview';

const ProjectDetail: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();

  const [project, setProject] = useState<Project | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Script editing state
  const [isEditingScript, setIsEditingScript] = useState(false);
  const [scriptDraft, setScriptDraft] = useState('');
  const [savingScript, setSavingScript] = useState(false);

  // Generation state
  const [isGenerating, setIsGenerating] = useState(false);
  const [genStatusMessage, setGenStatusMessage] = useState('');

  // Publishing / Scheduling state
  const [selectedPlatform, setSelectedPlatform] = useState<Platform>('youtube');
  const [scheduleDate, setScheduleDate] = useState('');
  const [scheduleTime, setScheduleTime] = useState('14:00');
  const [publishing, setPublishing] = useState(false);
  const [publishMessage, setPublishMessage] = useState<{ text: string; type: 'success' | 'error' } | null>(null);

  const fetchProjectData = async () => {
    if (!id) return;
    try {
      setLoading(true);
      setError(null);
      const res = await getProject(id);
      setProject(res.data);
      setScriptDraft(res.data.script || '');
    } catch (err: any) {
      console.error('Error fetching project:', err);
      setError(err?.response?.data?.detail || 'Failed to load project');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchProjectData();
  }, [id]);

  const handleSaveScript = async () => {
    if (!id || !project) return;
    try {
      setSavingScript(true);
      const res = await updateProject(id, { script: scriptDraft });
      setProject(res.data);
      setIsEditingScript(false);
    } catch (err: any) {
      alert(`Failed to save script: ${err?.response?.data?.detail || err.message}`);
    } finally {
      setSavingScript(false);
    }
  };

  const handleRunPipeline = async () => {
    if (!id) return;
    try {
      setIsGenerating(true);
      setGenStatusMessage('Running AI generation (Gemini Script + ElevenLabs Voiceover + Assembly)...');
      const res = await runFullPipeline(id);
      setGenStatusMessage('Generation complete!');
      await fetchProjectData();
    } catch (err: any) {
      console.error('Pipeline error:', err);
      alert(`Generation failed: ${err?.response?.data?.detail || err.message}`);
    } finally {
      setIsGenerating(false);
    }
  };

  const handleRegenerateAudio = async () => {
    if (!id) return;
    try {
      setIsGenerating(true);
      setGenStatusMessage('Synthesizing speech with ElevenLabs...');
      await generateAudio(id);
      await fetchProjectData();
    } catch (err: any) {
      alert(`Voiceover generation failed: ${err?.response?.data?.detail || err.message}`);
    } finally {
      setIsGenerating(false);
    }
  };

  const handlePublishNow = async () => {
    if (!id) return;
    try {
      setPublishing(true);
      setPublishMessage(null);
      await publishNow(id, selectedPlatform);
      setPublishMessage({
        text: `Successfully uploaded to ${selectedPlatform.toUpperCase()}!`,
        type: 'success'
      });
      await fetchProjectData();
    } catch (err: any) {
      const msg = err?.response?.data?.detail || err.message;
      setPublishMessage({
        text: `Publishing halted: ${msg}`,
        type: 'error'
      });
    } finally {
      setPublishing(false);
    }
  };

  const handleSchedulePost = async () => {
    if (!id || !scheduleDate) {
      alert('Please choose a date to schedule');
      return;
    }
    try {
      setPublishing(true);
      setPublishMessage(null);
      const isoDatetime = new Date(`${scheduleDate}T${scheduleTime}:00`).toISOString();
      await schedulePost({
        project_id: id,
        platform: selectedPlatform,
        scheduled_at: isoDatetime,
      });
      setPublishMessage({
        text: `Scheduled for ${selectedPlatform.toUpperCase()} on ${scheduleDate} at ${scheduleTime}!`,
        type: 'success'
      });
    } catch (err: any) {
      setPublishMessage({
        text: `Scheduling failed: ${err?.response?.data?.detail || err.message}`,
        type: 'error'
      });
    } finally {
      setPublishing(false);
    }
  };

  const handleDelete = async () => {
    if (!id) return;
    if (window.confirm('Are you sure you want to delete this project and its media files?')) {
      try {
        await deleteProject(id);
        navigate('/projects');
      } catch (err: any) {
        alert(`Failed to delete: ${err?.response?.data?.detail || err.message}`);
      }
    }
  };

  const getStatusBadge = (status: ProjectStatus) => {
    switch (status) {
      case 'ready':
        return (
          <span className="px-3 py-1 rounded-full text-xs font-semibold bg-green-500/20 text-green-400 border border-green-500/30 flex items-center gap-1.5">
            <CheckCircle className="w-3.5 h-3.5" /> Ready to Publish
          </span>
        );
      case 'published':
        return (
          <span className="px-3 py-1 rounded-full text-xs font-semibold bg-blue-500/20 text-blue-400 border border-blue-500/30 flex items-center gap-1.5">
            <CheckCircle className="w-3.5 h-3.5" /> Published
          </span>
        );
      case 'failed':
        return (
          <span className="px-3 py-1 rounded-full text-xs font-semibold bg-red-500/20 text-red-400 border border-red-500/30 flex items-center gap-1.5">
            <AlertCircle className="w-3.5 h-3.5" /> Failed
          </span>
        );
      default:
        return (
          <span className="px-3 py-1 rounded-full text-xs font-semibold bg-yellow-500/20 text-yellow-400 border border-yellow-500/30 flex items-center gap-1.5">
            <Clock className="w-3.5 h-3.5" /> {status}
          </span>
        );
    }
  };

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] space-y-4">
        <Loader2 className="w-8 h-8 text-blue-500 animate-spin" />
        <p className="text-gray-400 text-sm">Loading project details...</p>
      </div>
    );
  }

  if (error || !project) {
    return (
      <div className="bg-red-950/40 border border-red-800 rounded-xl p-8 text-center max-w-lg mx-auto mt-12 space-y-4">
        <AlertCircle className="w-12 h-12 text-red-400 mx-auto" />
        <h2 className="text-xl font-bold text-white">Project Not Found</h2>
        <p className="text-gray-400 text-sm">{error || 'Could not load project information.'}</p>
        <Link
          to="/projects"
          className="inline-flex items-center gap-2 px-4 py-2 bg-gray-800 hover:bg-gray-700 text-white rounded-lg text-sm transition"
        >
          <ArrowLeft className="w-4 h-4" /> Back to Projects
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-8 max-w-7xl mx-auto pb-16">
      {/* Top Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-gray-800 pb-6">
        <div className="space-y-2">
          <Link
            to="/projects"
            className="inline-flex items-center gap-1.5 text-xs text-gray-400 hover:text-white transition"
          >
            <ArrowLeft className="w-3.5 h-3.5" /> All Projects
          </Link>
          <div className="flex items-center gap-3 flex-wrap">
            <h1 className="text-2xl font-bold text-white tracking-tight">
              {project.prompt || 'Untitled Project'}
            </h1>
            {getStatusBadge(project.status)}
          </div>
          <div className="flex items-center gap-3 text-xs text-gray-400">
            <span>Style: <strong className="text-gray-200 capitalize">{project.style}</strong></span>
            <span>•</span>
            <span>Target: <strong className="text-gray-200 uppercase">{(project.target_platforms || ['youtube', 'tiktok']).join(', ')}</strong></span>
          </div>
        </div>

        {/* Header Action Buttons */}
        <div className="flex items-center gap-2.5 flex-wrap">
          <button
            onClick={handleRunPipeline}
            disabled={isGenerating}
            className="flex items-center gap-2 px-4 py-2 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 text-white text-sm font-medium rounded-lg shadow-md transition disabled:opacity-50"
          >
            {isGenerating ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
            {project.script ? 'Re-run Pipeline' : 'Generate Full Content'}
          </button>

          <button
            onClick={handleDelete}
            className="p-2 text-gray-400 hover:text-red-400 hover:bg-red-950/30 rounded-lg transition"
            title="Delete Project"
          >
            <Trash2 className="w-5 h-5" />
          </button>
        </div>
      </div>

      {/* Generation Progress Notification */}
      {isGenerating && (
        <div className="bg-blue-950/60 border border-blue-700/60 rounded-xl p-4 flex items-center gap-3 text-blue-200 animate-pulse">
          <Loader2 className="w-5 h-5 animate-spin text-blue-400 flex-shrink-0" />
          <span className="text-sm font-medium">{genStatusMessage}</span>
        </div>
      )}

      {/* Error Message if project failed */}
      {project.error_message && (
        <div className="bg-red-950/50 border border-red-800 rounded-xl p-4 flex items-start gap-3 text-red-200">
          <AlertCircle className="w-5 h-5 text-red-400 flex-shrink-0 mt-0.5" />
          <div>
            <div className="text-sm font-semibold">Generation Note:</div>
            <div className="text-xs text-red-300 mt-0.5">{project.error_message}</div>
          </div>
        </div>
      )}

      {/* Main Video & Audio Preview Component */}
      <VideoPreview project={project} onRefresh={fetchProjectData} />

      {/* 2-Column Section: Script Studio & Publishing Desk */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        {/* Left Column: Script Editor & Segments (7 cols) */}
        <div className="lg:col-span-7 space-y-6">
          <div className="bg-gray-800 rounded-xl p-6 border border-gray-700 space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-blue-400" />
                <h3 className="font-semibold text-white text-base">Script Studio</h3>
              </div>
              <div className="flex items-center gap-2">
                {isEditingScript ? (
                  <>
                    <button
                      onClick={() => setIsEditingScript(false)}
                      className="text-xs text-gray-400 hover:text-white px-2.5 py-1.5 rounded"
                    >
                      Cancel
                    </button>
                    <button
                      onClick={handleSaveScript}
                      disabled={savingScript}
                      className="text-xs bg-blue-600 hover:bg-blue-500 text-white px-3 py-1.5 rounded flex items-center gap-1.5 font-medium shadow"
                    >
                      {savingScript ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Save className="w-3.5 h-3.5" />}
                      Save
                    </button>
                  </>
                ) : (
                  <button
                    onClick={() => setIsEditingScript(true)}
                    className="text-xs bg-gray-700 hover:bg-gray-600 text-gray-200 px-3 py-1.5 rounded transition"
                  >
                    Edit Script
                  </button>
                )}
              </div>
            </div>

            {isEditingScript ? (
              <textarea
                value={scriptDraft}
                onChange={(e) => setScriptDraft(e.target.value)}
                rows={8}
                className="w-full bg-gray-900 border border-blue-500 rounded-lg p-3 text-sm text-gray-200 focus:outline-none font-sans leading-relaxed"
                placeholder="Write or refine the voiceover script here..."
              />
            ) : (
              <div className="bg-gray-900/80 rounded-lg p-4 text-sm text-gray-300 font-sans leading-relaxed whitespace-pre-wrap max-h-72 overflow-y-auto border border-gray-800">
                {project.script || 'No script generated yet. Click "Generate Full Content" above to craft one with Gemini.'}
              </div>
            )}

            {/* Quick Voiceover Regeneration */}
            {project.script && (
              <div className="pt-2 flex items-center justify-between text-xs text-gray-400 border-t border-gray-700/60">
                <span>Want to update voiceover after script edits?</span>
                <button
                  onClick={handleRegenerateAudio}
                  disabled={isGenerating}
                  className="text-indigo-400 hover:text-indigo-300 font-medium flex items-center gap-1 disabled:opacity-50"
                >
                  <Volume2 className="w-3.5 h-3.5" /> Re-generate Audio Only
                </button>
              </div>
            )}
          </div>

          {/* Timed Segments & Visual Keywords */}
          {project.metadata?.segments && project.metadata.segments.length > 0 && (
            <div className="bg-gray-800 rounded-xl p-6 border border-gray-700 space-y-4">
              <h3 className="font-semibold text-white text-base flex items-center gap-2">
                <Video className="w-4 h-4 text-teal-400" />
                Video Segments & Keywords
              </h3>
              <div className="space-y-3">
                {project.metadata.segments.map((seg, i) => (
                  <div key={i} className="bg-gray-900/60 p-3 rounded-lg border border-gray-700/60 text-xs space-y-1.5">
                    <div className="flex justify-between items-center text-gray-400 font-mono">
                      <span>Segment #{i + 1}</span>
                      <span>~{seg.duration_seconds}s</span>
                    </div>
                    <p className="text-gray-200 font-sans text-sm">{seg.text}</p>
                    {seg.keywords && seg.keywords.length > 0 && (
                      <div className="flex items-center gap-1.5 flex-wrap pt-1">
                        <span className="text-gray-500 text-[11px]">B-Roll:</span>
                        {seg.keywords.map((kw, ki) => (
                          <span key={ki} className="bg-gray-800 text-teal-300 px-2 py-0.5 rounded text-[11px] border border-gray-700">
                            {kw}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Right Column: Publishing & Scheduling Desk (5 cols) */}
        <div className="lg:col-span-5 space-y-6">
          <div className="bg-gray-800 rounded-xl p-6 border border-gray-700 space-y-5">
            <div className="flex items-center gap-2">
              <Share2 className="w-4 h-4 text-green-400" />
              <h3 className="font-semibold text-white text-base">Publish & Schedule</h3>
            </div>

            {publishMessage && (
              <div
                className={`p-3.5 rounded-lg text-xs border flex items-start gap-2.5 ${
                  publishMessage.type === 'error'
                    ? 'bg-red-950/40 border-red-500/40 text-red-300'
                    : 'bg-green-950/40 border-green-500/40 text-green-300'
                }`}
              >
                {publishMessage.type === 'error' ? (
                  <AlertCircle className="w-4 h-4 text-red-400 shrink-0 mt-0.5" />
                ) : (
                  <CheckCircle className="w-4 h-4 text-green-400 shrink-0 mt-0.5" />
                )}
                <div className="leading-relaxed">
                  {publishMessage.text}
                </div>
              </div>
            )}

            {/* Target Platform Picker */}
            <div>
              <label className="block text-xs font-medium text-gray-400 mb-1.5">
                Target Platform
              </label>
              <select
                value={selectedPlatform}
                onChange={(e) => setSelectedPlatform(e.target.value as Platform)}
                className="w-full bg-gray-900 border border-gray-700 rounded-lg p-2.5 text-sm text-white focus:outline-none"
              >
                <option value="youtube">YouTube (Shorts)</option>
                <option value="tiktok">TikTok</option>
                <option value="twitter">X / Twitter</option>
              </select>
            </div>

            {/* Instant Publish */}
            <div className="p-4 rounded-lg bg-gray-900/60 border border-gray-700/60 space-y-3">
              <div className="text-xs font-semibold text-gray-300">Instant Broadcast</div>
              <p className="text-xs text-gray-400">
                Immediately trigger platform upload using your connected OAuth account credentials.
              </p>
              <button
                onClick={handlePublishNow}
                disabled={publishing}
                className="w-full py-2.5 bg-green-600 hover:bg-green-500 text-white font-medium rounded-lg text-sm shadow transition flex items-center justify-center gap-2 disabled:opacity-50"
              >
                {publishing ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
                Publish to {selectedPlatform === 'twitter' ? 'X' : selectedPlatform.toUpperCase()} Now
              </button>
            </div>

            {/* Scheduled Release */}
            <div className="p-4 rounded-lg bg-gray-900/60 border border-gray-700/60 space-y-3">
              <div className="text-xs font-semibold text-gray-300 flex items-center gap-1.5">
                <Calendar className="w-3.5 h-3.5 text-indigo-400" />
                Schedule for Later
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-[11px] text-gray-400 mb-1">Date</label>
                  <input
                    type="date"
                    value={scheduleDate}
                    onChange={(e) => setScheduleDate(e.target.value)}
                    className="w-full bg-gray-900 border border-gray-700 rounded p-2 text-xs text-white focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-[11px] text-gray-400 mb-1">Time (UTC)</label>
                  <input
                    type="time"
                    value={scheduleTime}
                    onChange={(e) => setScheduleTime(e.target.value)}
                    className="w-full bg-gray-900 border border-gray-700 rounded p-2 text-xs text-white focus:outline-none"
                  />
                </div>
              </div>
              <button
                onClick={handleSchedulePost}
                disabled={publishing}
                className="w-full py-2 bg-indigo-600 hover:bg-indigo-500 text-white font-medium rounded-lg text-xs shadow transition flex items-center justify-center gap-1.5 disabled:opacity-50"
              >
                <Clock className="w-3.5 h-3.5" />
                Queue in Content Calendar
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default ProjectDetail;
