import React, { useState } from 'react';
import { Play, Volume2, Share2, Copy, Check, Sparkles, Youtube, Twitter, Download } from 'lucide-react';
import { Project, Platform } from '../types';

interface VideoPreviewProps {
  project?: Project | null;
  onRefresh?: () => void;
}

export const VideoPreview: React.FC<VideoPreviewProps> = ({ project }) => {
  const [platform, setPlatform] = useState<Platform>('youtube');
  const [copied, setCopied] = useState<string | null>(null);

  const videoSrc = project?.video_path || project?.videoUrl;
  const audioSrc = project?.audio_path;

  const platformMeta = project?.metadata?.platform_metadata;
  const youtubeData = platformMeta?.youtube;
  const tiktokData = platformMeta?.tiktok;
  const twitterData = platformMeta?.twitter;

  const copyToClipboard = (text: string, type: string) => {
    navigator.clipboard.writeText(text);
    setCopied(type);
    setTimeout(() => setCopied(null), 2000);
  };

  const getPlatformIcon = (p: Platform) => {
    switch (p) {
      case 'youtube':
        return <Youtube className="w-4 h-4 text-red-500" />;
      case 'tiktok':
        return <span className="font-bold text-teal-400 text-xs">TT</span>;
      case 'twitter':
        return <Twitter className="w-4 h-4 text-sky-400" />;
    }
  };

  return (
    <div className="bg-gray-800 rounded-xl p-6 border border-gray-700 shadow-xl">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        {/* Phone Frame Mockup (5 cols) */}
        <div className="lg:col-span-5 flex flex-col items-center">
          <div className="w-[300px] h-[580px] bg-black rounded-[40px] border-[8px] border-gray-700 overflow-hidden relative shadow-2xl flex flex-col justify-between">
            {/* Phone Notch */}
            <div className="absolute top-2 left-1/2 -translate-x-1/2 w-28 h-5 bg-gray-800 rounded-full z-20 flex items-center justify-center">
              <div className="w-3 h-3 rounded-full bg-gray-900 border border-gray-700"></div>
            </div>

            {/* Video or Audio Screen */}
            <div className="w-full h-full relative flex items-center justify-center bg-gray-950">
              {videoSrc ? (
                <video
                  className="w-full h-full object-cover"
                  controls
                  playsInline
                  src={videoSrc}
                  poster=""
                >
                  Your browser does not support the video tag.
                </video>
              ) : audioSrc ? (
                <div className="p-6 text-center space-y-4 flex flex-col items-center justify-center h-full w-full bg-gradient-to-b from-gray-900 via-indigo-950 to-gray-900">
                  <div className="w-20 h-20 rounded-full bg-indigo-600/30 border border-indigo-500/50 flex items-center justify-center animate-pulse">
                    <Volume2 className="w-10 h-10 text-indigo-400" />
                  </div>
                  <div>
                    <h3 className="font-semibold text-white text-base">Voiceover Audio Ready</h3>
                    <p className="text-xs text-gray-400 mt-1 max-w-[200px] line-clamp-2">
                      {project?.prompt || 'Generated audio from script'}
                    </p>
                  </div>
                  <audio
                    className="w-full mt-4"
                    controls
                    src={audioSrc}
                  />
                  <div className="text-[10px] text-gray-400 bg-gray-800/80 px-2 py-1 rounded">
                    ElevenLabs Natural Speech
                  </div>
                </div>
              ) : (
                <div className="text-center p-6 text-gray-500 space-y-3">
                  <div className="w-14 h-14 mx-auto rounded-full bg-gray-900 border border-gray-800 flex items-center justify-center">
                    <Play className="w-6 h-6 text-gray-600 ml-1" />
                  </div>
                  <p className="text-sm font-medium text-gray-400">Preview will appear here</p>
                  <p className="text-xs text-gray-600">
                    Generate script & audio to preview the video player
                  </p>
                </div>
              )}
            </div>

            {/* Phone Home Bar */}
            <div className="absolute bottom-1 left-1/2 -translate-x-1/2 w-32 h-1 bg-gray-600 rounded-full z-20"></div>
          </div>

          {/* Quick Media Actions */}
          <div className="flex flex-col sm:flex-row items-center gap-2 mt-4 w-full justify-center text-xs">
            {videoSrc && (
              <a
                href={videoSrc}
                target="_blank"
                rel="noreferrer"
                download="video.mp4"
                className="w-full sm:w-auto px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white font-medium rounded-lg shadow-md transition flex items-center justify-center gap-1.5"
              >
                <Download className="w-4 h-4" /> Download 1080×1920 MP4
              </a>
            )}
            {audioSrc && (
              <a
                href={audioSrc}
                target="_blank"
                rel="noreferrer"
                download="voiceover.mp3"
                className="w-full sm:w-auto px-3 py-2 bg-gray-800 hover:bg-gray-700 text-gray-300 font-medium rounded-lg border border-gray-700 transition flex items-center justify-center gap-1.5"
              >
                <Volume2 className="w-3.5 h-3.5" /> Audio
              </a>
            )}
          </div>
        </div>

        {/* Platform Metadata & Script Tabs (7 cols) */}
        <div className="lg:col-span-7 space-y-6">
          {/* Platform Selector Tabs */}
          <div>
            <label className="block text-xs font-semibold text-gray-400 uppercase tracking-wider mb-2">
              Platform Copy & Metadata
            </label>
            <div className="flex space-x-2 bg-gray-900 p-1.5 rounded-lg border border-gray-700/60">
              {(['youtube', 'tiktok', 'twitter'] as Platform[]).map((p) => (
                <button
                  key={p}
                  onClick={() => setPlatform(p)}
                  className={`flex-1 flex items-center justify-center gap-2 py-2 px-3 rounded-md text-sm font-medium transition ${
                    platform === p
                      ? 'bg-gray-800 text-white shadow'
                      : 'text-gray-400 hover:text-gray-200'
                  }`}
                >
                  {getPlatformIcon(p)}
                  <span className="capitalize">{p === 'twitter' ? 'X / Twitter' : p}</span>
                </button>
              ))}
            </div>
          </div>

          {/* Platform-Specific Details */}
          {platform === 'youtube' && (
            <div className="space-y-4 bg-gray-900/60 p-5 rounded-lg border border-gray-700">
              <div className="flex justify-between items-center">
                <span className="text-xs font-medium text-red-400 flex items-center gap-1.5">
                  <Youtube className="w-3.5 h-3.5" /> YouTube Shorts Format
                </span>
                <button
                  onClick={() => copyToClipboard(youtubeData?.title || project?.prompt || '', 'yt-title')}
                  className="text-xs text-gray-400 hover:text-white flex items-center gap-1"
                >
                  {copied === 'yt-title' ? <Check className="w-3.5 h-3.5 text-green-400" /> : <Copy className="w-3.5 h-3.5" />}
                  {copied === 'yt-title' ? 'Copied' : 'Copy Title'}
                </button>
              </div>

              <div>
                <label className="block text-xs text-gray-400 mb-1">Optimized Title (max 100 chars)</label>
                <input
                  readOnly
                  className="w-full bg-gray-900 border border-gray-700 rounded-md p-2.5 text-sm text-white font-medium focus:outline-none"
                  value={youtubeData?.title || project?.prompt || 'Untitled Video'}
                />
              </div>

              <div>
                <div className="flex justify-between items-center mb-1">
                  <label className="text-xs text-gray-400">Description</label>
                  <button
                    onClick={() => copyToClipboard(youtubeData?.description || project?.script || '', 'yt-desc')}
                    className="text-xs text-gray-400 hover:text-white flex items-center gap-1"
                  >
                    {copied === 'yt-desc' ? <Check className="w-3.5 h-3.5 text-green-400" /> : <Copy className="w-3.5 h-3.5" />}
                    {copied === 'yt-desc' ? 'Copied' : 'Copy'}
                  </button>
                </div>
                <textarea
                  readOnly
                  rows={4}
                  className="w-full bg-gray-900 border border-gray-700 rounded-md p-2.5 text-xs text-gray-300 focus:outline-none font-mono"
                  value={youtubeData?.description || project?.script || ''}
                />
              </div>

              {youtubeData?.tags && youtubeData.tags.length > 0 && (
                <div>
                  <label className="block text-xs text-gray-400 mb-1.5">Tags</label>
                  <div className="flex flex-wrap gap-1.5">
                    {youtubeData.tags.map((tag, idx) => (
                      <span key={idx} className="bg-gray-800 text-gray-300 text-xs px-2.5 py-1 rounded-full border border-gray-700">
                        #{tag}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          {platform === 'tiktok' && (
            <div className="space-y-4 bg-gray-900/60 p-5 rounded-lg border border-gray-700">
              <div className="flex justify-between items-center">
                <span className="text-xs font-medium text-teal-400 flex items-center gap-1.5">
                  <Sparkles className="w-3.5 h-3.5" /> TikTok Trending Caption
                </span>
                <button
                  onClick={() =>
                    copyToClipboard(
                      `${tiktokData?.caption || project?.prompt || ''} ${(tiktokData?.hashtags || []).map((h) => `#${h}`).join(' ')}`,
                      'tt-caption'
                    )
                  }
                  className="text-xs text-gray-400 hover:text-white flex items-center gap-1"
                >
                  {copied === 'tt-caption' ? <Check className="w-3.5 h-3.5 text-green-400" /> : <Copy className="w-3.5 h-3.5" />}
                  {copied === 'tt-caption' ? 'Copied' : 'Copy Caption & Tags'}
                </button>
              </div>

              <div>
                <label className="block text-xs text-gray-400 mb-1">Caption</label>
                <textarea
                  readOnly
                  rows={3}
                  className="w-full bg-gray-900 border border-gray-700 rounded-md p-2.5 text-sm text-white focus:outline-none"
                  value={tiktokData?.caption || project?.prompt || ''}
                />
              </div>

              <div>
                <label className="block text-xs text-gray-400 mb-1.5">Hashtags</label>
                <div className="flex flex-wrap gap-1.5">
                  {(tiktokData?.hashtags || ['fyp', 'viral', 'learnontiktok']).map((tag, idx) => (
                    <span key={idx} className="bg-teal-950/60 text-teal-300 border border-teal-800/60 text-xs px-2.5 py-1 rounded-full">
                      #{tag}
                    </span>
                  ))}
                </div>
              </div>
            </div>
          )}

          {platform === 'twitter' && (
            <div className="space-y-4 bg-gray-900/60 p-5 rounded-lg border border-gray-700">
              <div className="flex justify-between items-center">
                <span className="text-xs font-medium text-sky-400 flex items-center gap-1.5">
                  <Twitter className="w-3.5 h-3.5" /> X / Twitter Post (280 chars)
                </span>
                <button
                  onClick={() => copyToClipboard(twitterData?.tweet_text || project?.prompt || '', 'tw-post')}
                  className="text-xs text-gray-400 hover:text-white flex items-center gap-1"
                >
                  {copied === 'tw-post' ? <Check className="w-3.5 h-3.5 text-green-400" /> : <Copy className="w-3.5 h-3.5" />}
                  {copied === 'tw-post' ? 'Copied' : 'Copy Tweet'}
                </button>
              </div>

              <div>
                <label className="block text-xs text-gray-400 mb-1">Tweet Copy</label>
                <textarea
                  readOnly
                  rows={3}
                  className="w-full bg-gray-900 border border-gray-700 rounded-md p-2.5 text-sm text-white focus:outline-none"
                  value={twitterData?.tweet_text || project?.prompt || ''}
                />
              </div>

              {twitterData?.hashtags && twitterData.hashtags.length > 0 && (
                <div>
                  <label className="block text-xs text-gray-400 mb-1.5">Hashtags</label>
                  <div className="flex flex-wrap gap-1.5">
                    {twitterData.hashtags.map((tag, idx) => (
                      <span key={idx} className="bg-sky-950/60 text-sky-300 border border-sky-800/60 text-xs px-2.5 py-1 rounded-full">
                        #{tag}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Generated Script Display */}
          <div className="border border-gray-700 rounded-lg p-4 bg-gray-900/40">
            <div className="flex justify-between items-center mb-2">
              <h4 className="text-xs font-semibold text-gray-400 uppercase tracking-wider">
                Full Generated Script
              </h4>
              {project?.script && (
                <button
                  onClick={() => copyToClipboard(project.script || '', 'script')}
                  className="text-xs text-gray-400 hover:text-white flex items-center gap-1"
                >
                  {copied === 'script' ? <Check className="w-3.5 h-3.5 text-green-400" /> : <Copy className="w-3.5 h-3.5" />}
                  {copied === 'script' ? 'Copied' : 'Copy Script'}
                </button>
              )}
            </div>
            <p className="text-sm text-gray-300 whitespace-pre-wrap font-sans leading-relaxed max-h-48 overflow-y-auto pr-2">
              {project?.script || 'No script generated yet.'}
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};

export default VideoPreview;
