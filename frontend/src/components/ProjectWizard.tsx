import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { createProject, runFullPipeline, listVoices } from '../api/client';
import { Sparkles, Loader2, CheckCircle2, AlertCircle, Clock, Volume2, Wand2 } from 'lucide-react';

interface Voice {
  voice_id: string;
  name: string;
  description: string;
}

const DURATION_PRESETS = [
  { id: 45, label: '⚡ Short (~45s)', desc: 'Fast viral hook, 1 quick lesson', words: '~100 words' },
  { id: 75, label: '⏱️ Standard (~75s)', desc: 'Rich story with narrative arc & payoff', words: '~180 words' },
  { id: 120, label: '🎬 Extended (~120s)', desc: 'In-depth multi-point breakdown', words: '~290 words' },
  { id: 180, label: '📹 Long-form (~180s)', desc: 'Full 3-minute mini-documentary', words: '~420 words' },
];

const ProjectWizard = () => {
  const [step, setStep] = useState(1);
  const [prompt, setPrompt] = useState('');
  const [style, setStyle] = useState('educational');
  const [platforms, setPlatforms] = useState<string[]>(['youtube', 'tiktok']);
  const [targetDuration, setTargetDuration] = useState<number>(75);
  const [voiceId, setVoiceId] = useState('en-US-ChristopherNeural');
  const [voices, setVoices] = useState<Voice[]>([]);
  
  const [loading, setLoading] = useState(false);
  const [statusMessage, setStatusMessage] = useState('');
  const [error, setError] = useState<string | null>(null);

  const navigate = useNavigate();

  useEffect(() => {
    listVoices()
      .then(res => {
        if (res.data && res.data.length > 0) {
          setVoices(res.data);
          // Prefer Edge TTS Christopher or first voice
          const defaultVoice = res.data.find(v => v.voice_id === 'en-US-ChristopherNeural') || res.data[0];
          setVoiceId(defaultVoice.voice_id);
        }
      })
      .catch(() => {
        // High quality fallback voice roster
        setVoices([
          { voice_id: 'en-US-ChristopherNeural', name: 'Christopher (Edge TTS)', description: 'Viral Short-form Hook & Dynamic Narrator (Free Neural)' },
          { voice_id: 'en-US-GuyNeural', name: 'Guy (Edge TTS)', description: 'Casual, Natural & Conversational American (Free Neural)' },
          { voice_id: 'en-US-JennyNeural', name: 'Jenny (Edge TTS)', description: 'Warm, Crisp & Engaging Storyteller (Free Neural)' },
          { voice_id: 'en-GB-RyanNeural', name: 'Ryan (Edge TTS)', description: 'Sophisticated British Accent & Cinematic Tone (Free Neural)' },
          { voice_id: 'pNInz6obpgDQGcFmaJgB', name: 'Adam (ElevenLabs)', description: 'Viral Hook & Dynamic Narration (Male)' },
          { voice_id: 'ErXwobaYiN019PkySvjV', name: 'Antoni (ElevenLabs)', description: 'Energetic & Punchy Storyteller (Male)' },
          { voice_id: 'EXAVITQu4vr4xnSDxMaL', name: 'Bella (ElevenLabs)', description: 'Expressive, Emotional & Conversational (Female)' },
        ]);
      });
  }, []);

  const togglePlatform = (p: string) => {
    setPlatforms(prev => 
      prev.includes(p) ? prev.filter(x => x !== p) : [...prev, p]
    );
  };

  const handleGenerate = async () => {
    if (!prompt.trim()) {
      setError('Please enter a topic or prompt for your video.');
      setStep(1);
      return;
    }
    if (platforms.length === 0) {
      setError('Please select at least one target platform.');
      setStep(2);
      return;
    }

    setError(null);
    setLoading(true);
    setStatusMessage('Creating project in database...');

    try {
      // 1. Create Project with target duration
      const createRes = await createProject({
        prompt,
        style,
        target_platforms: platforms,
        target_duration: targetDuration,
      });

      const projectId = createRes.data.id;

      // 2. Run Generation Pipeline (Script -> Voice -> AI Scenes -> Video Assembly)
      setStatusMessage(`Gemini is scripting a ~${targetDuration}s narrative with scene directions...`);
      await runFullPipeline(projectId, voiceId);

      setStatusMessage('Video and subtitles assembled! Opening studio...');
      setTimeout(() => {
        navigate(`/projects/${projectId}`);
      }, 800);

    } catch (err: any) {
      console.error('Generation error:', err);
      const detail = err.response?.data?.detail || err.message || 'Failed to generate content. Make sure backend is running.';
      setError(detail);
      setLoading(false);
    }
  };

  return (
    <div className="max-w-2xl mx-auto bg-gray-800 rounded-xl p-8 shadow-xl border border-gray-700">
      {/* Progress Header */}
      <div className="mb-8">
        <div className="flex justify-between items-center mb-2">
          {[1, 2, 3, 4].map((s) => (
            <div
              key={s}
              className={`h-2 flex-1 rounded-full mx-1 transition-colors duration-300 ${
                s <= step ? 'bg-blue-500' : 'bg-gray-700'
              }`}
            />
          ))}
        </div>
        <div className="flex justify-between text-xs text-gray-400 font-medium">
          <span>Topic & Length</span>
          <span>Platforms</span>
          <span>Voice</span>
          <span>Generate</span>
        </div>
      </div>

      {error && (
        <div className="mb-6 p-4 bg-red-900/40 border border-red-700 rounded-lg flex items-start space-x-3 text-red-200">
          <AlertCircle className="w-5 h-5 flex-shrink-0 mt-0.5" />
          <div className="text-sm">
            <span className="font-semibold">Error:</span> {error}
          </div>
        </div>
      )}

      {loading ? (
        <div className="py-12 text-center space-y-4">
          <div className="inline-block p-4 bg-blue-600/20 rounded-full text-blue-400 animate-pulse">
            <Sparkles className="w-10 h-10 animate-spin" />
          </div>
          <h3 className="text-xl font-bold text-white">AI Content Engine in Progress</h3>
          <p className="text-gray-400 text-sm max-w-md mx-auto">{statusMessage}</p>
          <div className="pt-4 flex justify-center items-center space-x-2 text-xs text-gray-500">
            <Loader2 className="w-4 h-4 animate-spin" />
            <span>Generating script, neural voiceover & AI motion scenes...</span>
          </div>
        </div>
      ) : (
        <>
          {step === 1 && (
            <div className="space-y-6">
              <div>
                <h3 className="text-xl font-semibold text-white mb-1">What is your video about?</h3>
                <p className="text-sm text-gray-400 mb-3">
                  Gemini will write an engaging script and self-generate custom visuals for every scene.
                </p>
                <textarea
                  className="w-full bg-gray-900 border border-gray-700 rounded-lg p-4 text-white focus:outline-none focus:border-blue-500 h-28 transition-colors text-sm"
                  placeholder="e.g. The forgotten Greek myth of Prometheus stealing fire, his punishment, and what it teaches about human resilience..."
                  value={prompt}
                  onChange={(e) => setPrompt(e.target.value)}
                />
              </div>

              {/* Target Video Duration */}
              <div>
                <div className="flex items-center justify-between mb-2">
                  <label className="text-sm font-medium text-gray-300 flex items-center space-x-1.5">
                    <Clock className="w-4 h-4 text-indigo-400" />
                    <span>Target Video Length</span>
                  </label>
                  <span className="text-xs text-gray-400">
                    {targetDuration > 60 ? 'Extended short-form' : 'Bite-sized hook'}
                  </span>
                </div>
                <div className="grid grid-cols-2 gap-2.5">
                  {DURATION_PRESETS.map((d) => (
                    <button
                      key={d.id}
                      type="button"
                      onClick={() => setTargetDuration(d.id)}
                      className={`p-3 text-left rounded-lg border transition-all ${
                        targetDuration === d.id
                          ? 'border-indigo-500 bg-indigo-600/15 text-white'
                          : 'border-gray-700 bg-gray-900 text-gray-400 hover:border-gray-600'
                      }`}
                    >
                      <div className="font-semibold text-sm flex items-center justify-between">
                        <span>{d.label}</span>
                        <span className="text-[10px] text-gray-400 font-mono">{d.words}</span>
                      </div>
                      <div className="text-xs text-gray-400 mt-1">{d.desc}</div>
                    </button>
                  ))}
                </div>
              </div>

              {/* Content Style Presets */}
              <div>
                <label className="block text-sm font-medium text-gray-300 mb-2">Narrative Style</label>
                <div className="grid grid-cols-2 gap-2.5">
                  {[
                    { id: 'educational', label: 'Educational', desc: 'Informative & clear facts' },
                    { id: 'storytelling', label: 'Storytelling', desc: 'Dramatic suspense & narrative arc' },
                    { id: 'listicle', label: 'Listicle', desc: 'Fast-paced top points format' },
                    { id: 'motivational', label: 'Motivational', desc: 'Inspiring & punchy takeaways' },
                  ].map((s) => (
                    <button
                      key={s.id}
                      type="button"
                      onClick={() => setStyle(s.id)}
                      className={`p-3 text-left rounded-lg border transition-all ${
                        style === s.id
                          ? 'border-blue-500 bg-blue-600/10 text-white'
                          : 'border-gray-700 bg-gray-900 text-gray-400 hover:border-gray-600'
                      }`}
                    >
                      <div className="font-medium text-sm">{s.label}</div>
                      <div className="text-xs text-gray-500 mt-0.5">{s.desc}</div>
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}

          {step === 2 && (
            <div className="space-y-5">
              <div>
                <h3 className="text-xl font-semibold text-white mb-1">Target Platforms</h3>
                <p className="text-sm text-gray-400 mb-4">Optimized aspect ratios, metadata, and tags generated for each.</p>
              </div>

              <div className="space-y-3">
                {[
                  { id: 'youtube', label: 'YouTube Shorts & Videos', desc: '9:16 or 16:9, SEO titles, descriptions & tags' },
                  { id: 'tiktok', label: 'TikTok', desc: '1080x1920 vertical format with viral captions' },
                  { id: 'twitter', label: 'X (Twitter)', desc: '280-char post copy with media cards' },
                ].map((p) => {
                  const active = platforms.includes(p.id);
                  return (
                    <div
                      key={p.id}
                      onClick={() => togglePlatform(p.id)}
                      className={`p-4 rounded-lg border cursor-pointer flex items-center justify-between transition-all ${
                        active
                          ? 'border-blue-500 bg-blue-600/10 text-white'
                          : 'border-gray-700 bg-gray-900 text-gray-400 hover:border-gray-600'
                      }`}
                    >
                      <div>
                        <div className="font-semibold text-sm">{p.label}</div>
                        <div className="text-xs text-gray-500">{p.desc}</div>
                      </div>
                      <div className={`w-5 h-5 rounded flex items-center justify-center border ${active ? 'bg-blue-600 border-blue-500 text-white' : 'border-gray-600'}`}>
                        {active && <CheckCircle2 className="w-4 h-4" />}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {step === 3 && (
            <div className="space-y-5">
              <div>
                <div className="flex items-center justify-between mb-1">
                  <h3 className="text-xl font-semibold text-white">Voiceover Voice</h3>
                  <span className="text-xs text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-500/20 font-medium">
                    Edge TTS + ElevenLabs
                  </span>
                </div>
                <p className="text-sm text-gray-400 mb-4">
                  Select a neural voice. Edge TTS voices are free and unlimited with humanized pacing; ElevenLabs provides cloned voices.
                </p>
              </div>

              <div className="space-y-2.5 max-h-72 overflow-y-auto pr-1">
                {voices.map((v) => {
                  const isEdge = v.voice_id.startsWith('en-');
                  return (
                    <div
                      key={v.voice_id}
                      onClick={() => setVoiceId(v.voice_id)}
                      className={`p-3 rounded-lg border cursor-pointer flex items-center justify-between transition-all ${
                        voiceId === v.voice_id
                          ? 'border-blue-500 bg-blue-600/15 text-white shadow-md'
                          : 'border-gray-700 bg-gray-900 text-gray-400 hover:border-gray-600'
                      }`}
                    >
                      <div>
                        <div className="flex items-center space-x-2">
                          <span className="font-medium text-sm text-white">{v.name}</span>
                          <span className={`text-[10px] px-1.5 py-0.5 rounded font-mono ${
                            isEdge ? 'bg-blue-900/50 text-blue-300 border border-blue-700/50' : 'bg-purple-900/50 text-purple-300 border border-purple-700/50'
                          }`}>
                            {isEdge ? 'Free Neural' : 'ElevenLabs'}
                          </span>
                        </div>
                        <div className="text-xs text-gray-400 mt-0.5">{v.description}</div>
                      </div>
                      {voiceId === v.voice_id && <CheckCircle2 className="w-5 h-5 text-blue-400 shrink-0" />}
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {step === 4 && (
            <div className="space-y-5">
              <div>
                <h3 className="text-xl font-semibold text-white mb-1">Review & Launch</h3>
                <p className="text-sm text-gray-400 mb-4">Your video will be generated with custom AI visuals, subtitles, and audio.</p>
              </div>

              <div className="bg-gray-900 p-4 rounded-lg border border-gray-700 space-y-3 text-sm">
                <div>
                  <span className="text-gray-400 text-xs uppercase tracking-wider font-semibold">Topic</span>
                  <p className="text-white font-medium mt-0.5 line-clamp-3">{prompt}</p>
                </div>

                <div className="grid grid-cols-3 gap-2 pt-2 border-t border-gray-800">
                  <div>
                    <span className="text-gray-400 text-xs">Target Duration</span>
                    <p className="text-white font-semibold flex items-center space-x-1 mt-0.5">
                      <Clock className="w-3.5 h-3.5 text-indigo-400" />
                      <span>~{targetDuration}s</span>
                    </p>
                  </div>
                  <div>
                    <span className="text-gray-400 text-xs">Voice</span>
                    <p className="text-white font-semibold flex items-center space-x-1 mt-0.5 truncate">
                      <Volume2 className="w-3.5 h-3.5 text-blue-400 shrink-0" />
                      <span className="truncate">{voices.find(v => v.voice_id === voiceId)?.name || 'Default'}</span>
                    </p>
                  </div>
                  <div>
                    <span className="text-gray-400 text-xs">Platforms</span>
                    <p className="text-white font-semibold mt-0.5 capitalize">{platforms.join(', ')}</p>
                  </div>
                </div>

                <div className="p-3 bg-blue-950/40 border border-blue-800/60 rounded-lg flex items-start space-x-2 text-xs text-blue-200">
                  <Wand2 className="w-4 h-4 text-blue-400 shrink-0 mt-0.5" />
                  <span>
                    <strong>Self-Generating AI Visuals:</strong> Every scene will have a custom-generated 1080x1920 AI scene visual with smooth cinematic Ken Burns camera motion.
                  </span>
                </div>
              </div>
            </div>
          )}

          <div className="mt-8 flex justify-between pt-4 border-t border-gray-700">
            <button
              type="button"
              onClick={() => setStep((s) => Math.max(s - 1, 1))}
              disabled={step === 1}
              className="px-5 py-2 rounded-lg bg-gray-700 text-gray-300 font-medium hover:bg-gray-650 disabled:opacity-40 transition-colors"
            >
              Back
            </button>
            
            {step < 4 ? (
              <button
                type="button"
                onClick={() => setStep((s) => Math.min(s + 1, 4))}
                className="px-6 py-2 rounded-lg bg-blue-600 text-white font-medium hover:bg-blue-500 transition-colors"
              >
                Next
              </button>
            ) : (
              <button
                type="button"
                onClick={handleGenerate}
                className="px-6 py-2 rounded-lg bg-green-600 hover:bg-green-500 text-white font-medium flex items-center space-x-2 transition-colors shadow-lg shadow-green-900/30"
              >
                <Sparkles className="w-4 h-4" />
                <span>Generate Video Content</span>
              </button>
            )}
          </div>
        </>
      )}
    </div>
  );
};

export default ProjectWizard;
