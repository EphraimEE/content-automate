import React, { useState, useEffect } from 'react';
import { listPlatforms, connectPlatform, disconnectPlatform, getAuthUrl } from '../api/client';
import { PlatformAccount } from '../types';
import { CheckCircle2, XCircle, Plus, Loader2, ExternalLink, AlertTriangle, Tag } from 'lucide-react';

interface PlatformConfig {
  id: 'youtube' | 'tiktok' | 'twitter';
  name: string;
  dotColor: string;
  badgeBg: string;
  placeholder: string;
  iconName: string;
}

const PLATFORM_CONFIGS: PlatformConfig[] = [
  {
    id: 'youtube',
    name: 'YouTube Shorts',
    dotColor: 'bg-red-500',
    badgeBg: 'bg-red-500/10 text-red-400 border-red-500/20',
    placeholder: 'Channel Name or Handle (e.g. @MyChannel)',
    iconName: 'youtube'
  },
  {
    id: 'tiktok',
    name: 'TikTok',
    dotColor: 'bg-cyan-400',
    badgeBg: 'bg-cyan-500/10 text-cyan-400 border-cyan-500/20',
    placeholder: '@username (e.g. @creativepilot)',
    iconName: 'tiktok'
  },
  {
    id: 'twitter',
    name: 'X (Twitter)',
    dotColor: 'bg-sky-400',
    badgeBg: 'bg-sky-500/10 text-sky-400 border-sky-500/20',
    placeholder: '@handle (e.g. @autopilot_ai)',
    iconName: 'twitter'
  },
];

const PlatformConnector: React.FC = () => {
  const [accounts, setAccounts] = useState<PlatformAccount[]>([]);
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState<string | null>(null);
  const [connectingPlatform, setConnectingPlatform] = useState<string | null>(null);
  const [handleInput, setHandleInput] = useState('');
  const [error, setError] = useState<string | null>(null);

  const fetchAccounts = async () => {
    try {
      const res = await listPlatforms();
      setAccounts(res.data || []);
      setError(null);
    } catch (err: any) {
      console.error('Error fetching platform accounts:', err);
      setError('Failed to load connected platforms from backend.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAccounts();
  }, []);

  const handleOAuthConnect = async (platformId: string) => {
    setActionLoading(platformId);
    setError(null);
    try {
      const res = await getAuthUrl(platformId);
      if (res.data?.url) {
        window.location.href = res.data.url;
      }
    } catch (err: any) {
      console.error('OAuth initiation failed:', err);
      setError(
        err.response?.data?.detail ||
          `Failed to start OAuth for ${platformId}. Configure OAuth client credentials in backend/.env.`
      );
    } finally {
      setActionLoading(null);
    }
  };

  const handleStartTagOnly = (platformId: string, existingName?: string) => {
    setConnectingPlatform(platformId);
    setHandleInput(existingName || '');
    setError(null);
  };

  const handleCancelConnect = () => {
    setConnectingPlatform(null);
    setHandleInput('');
  };

  const handleConfirmTagOnly = async (platformId: string) => {
    if (!handleInput.trim()) {
      setError('Please provide an account name or handle.');
      return;
    }

    setActionLoading(platformId);
    setError(null);
    try {
      await connectPlatform(platformId, handleInput.trim());
      await fetchAccounts();
      setConnectingPlatform(null);
      setHandleInput('');
    } catch (err: any) {
      console.error('Tag save failed:', err);
      setError(err.response?.data?.detail || 'Failed to save handle tag.');
    } finally {
      setActionLoading(null);
    }
  };

  const handleDisconnect = async (platformId: string, accountId?: string) => {
    setActionLoading(platformId);
    setError(null);
    try {
      await disconnectPlatform(platformId, accountId);
      await fetchAccounts();
    } catch (err: any) {
      console.error('Disconnect failed:', err);
      setError(err.response?.data?.detail || 'Failed to disconnect account.');
    } finally {
      setActionLoading(null);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center p-8 bg-gray-800 rounded-xl border border-gray-700">
        <Loader2 className="w-6 h-6 animate-spin text-blue-500 mr-2" />
        <span className="text-gray-300">Loading social platform connections...</span>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {error && (
        <div className="p-3 bg-red-900/50 border border-red-700 text-red-200 text-sm rounded-lg flex items-center justify-between">
          <span>{error}</span>
          <button onClick={() => setError(null)} className="text-red-300 hover:text-white ml-2 text-xs">Dismiss</button>
        </div>
      )}

      {PLATFORM_CONFIGS.map((p) => {
        const account = accounts.find(
          (a) => a.platform.toLowerCase() === p.id && a.is_active
        );
        const isOAuthConnected = !!(account && account.oauth_connected);
        const isTagOnly = !!(account && !account.oauth_connected);
        const isConnectingThis = connectingPlatform === p.id;
        const isBusy = actionLoading === p.id;

        return (
          <div
            key={p.id}
            className={`p-5 rounded-xl border transition-all ${
              isOAuthConnected
                ? 'bg-gray-800/90 border-emerald-700/50 shadow-md'
                : isTagOnly
                ? 'bg-gray-800/80 border-amber-700/40'
                : 'bg-gray-800/50 border-gray-700/60'
            }`}
          >
            <div className="flex items-center justify-between flex-wrap gap-3">
              <div className="flex items-center space-x-4">
                <div
                  className={`w-3.5 h-3.5 rounded-full ${
                    isOAuthConnected
                      ? p.dotColor
                      : isTagOnly
                      ? 'bg-amber-400'
                      : 'bg-gray-600 ring-2 ring-gray-700'
                  }`}
                />
                <div>
                  <div className="flex items-center space-x-2 flex-wrap gap-y-1">
                    <span className="font-semibold text-white">{p.name}</span>
                    {isOAuthConnected ? (
                      <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                        <CheckCircle2 className="w-3 h-3 mr-1" />
                        OAuth Authorized
                      </span>
                    ) : isTagOnly ? (
                      <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium bg-amber-500/10 text-amber-400 border border-amber-500/30">
                        <AlertTriangle className="w-3 h-3 mr-1" />
                        Tag Only (OAuth Required for Auto-Upload)
                      </span>
                    ) : (
                      <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium bg-gray-700/60 text-gray-400">
                        <XCircle className="w-3 h-3 mr-1" />
                        Not Connected
                      </span>
                    )}
                  </div>
                  <div className="text-sm text-gray-400 mt-1 flex items-center space-x-2">
                    {account ? (
                      <>
                        <span className="text-gray-300 font-mono text-xs bg-gray-900 px-2 py-0.5 rounded border border-gray-700">
                          {account.account_name}
                        </span>
                        {isTagOnly && (
                          <span className="text-xs text-amber-300/80">
                            Saved for metadata formatting only — authorize OAuth to publish directly.
                          </span>
                        )}
                      </>
                    ) : (
                      <span>Authorize via OAuth 2.0 to enable direct video uploads.</span>
                    )}
                  </div>
                </div>
              </div>

              {!isConnectingThis && (
                <div className="flex items-center space-x-2">
                  {!isOAuthConnected && (
                    <button
                      onClick={() => handleOAuthConnect(p.id)}
                      disabled={isBusy}
                      className="px-3.5 py-1.5 rounded-lg text-sm font-medium bg-blue-600 hover:bg-blue-500 text-white transition-colors flex items-center space-x-1.5 disabled:opacity-50"
                    >
                      {isBusy ? (
                        <Loader2 className="w-4 h-4 animate-spin" />
                      ) : (
                        <ExternalLink className="w-4 h-4" />
                      )}
                      <span>Authorize OAuth</span>
                    </button>
                  )}

                  {!account && (
                    <button
                      onClick={() => handleStartTagOnly(p.id)}
                      disabled={isBusy}
                      className="px-3 py-1.5 rounded-lg text-xs font-medium bg-gray-700/80 hover:bg-gray-700 text-gray-300 border border-gray-600 transition-colors flex items-center space-x-1 disabled:opacity-50"
                      title="Save handle name as a display tag only (no auto-upload)"
                    >
                      <Tag className="w-3.5 h-3.5" />
                      <span>Tag Only</span>
                    </button>
                  )}

                  {account && (
                    <button
                      onClick={() => handleDisconnect(p.id, account?.id)}
                      disabled={isBusy}
                      className="px-3.5 py-1.5 rounded-lg text-sm font-medium bg-gray-700 hover:bg-red-600/80 hover:text-white text-gray-300 transition-colors disabled:opacity-50"
                    >
                      {isBusy ? <Loader2 className="w-4 h-4 animate-spin" /> : 'Remove'}
                    </button>
                  )}
                </div>
              )}
            </div>

            {/* Inline Tag-Only Form */}
            {isConnectingThis && (
              <div className="mt-4 pt-4 border-t border-gray-700/80">
                <p className="text-xs text-amber-300/90 mb-2 flex items-center gap-1.5">
                  <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                  <span>
                    <strong>Tag Only Mode:</strong> Saves your handle for caption/metadata formatting only. Direct video publishing requires OAuth 2.0 authorization.
                  </span>
                </p>
                <div className="flex items-center space-x-2">
                  <input
                    type="text"
                    value={handleInput}
                    onChange={(e) => setHandleInput(e.target.value)}
                    placeholder={p.placeholder}
                    className="flex-1 bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-sm text-white placeholder-gray-500 focus:outline-none focus:border-blue-500 font-mono"
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') handleConfirmTagOnly(p.id);
                    }}
                    autoFocus
                  />
                  <button
                    onClick={() => handleConfirmTagOnly(p.id)}
                    disabled={isBusy || !handleInput.trim()}
                    className="px-4 py-2 bg-amber-600 hover:bg-amber-500 text-white text-sm font-medium rounded-lg disabled:opacity-50 transition-colors flex items-center space-x-1"
                  >
                    {isBusy ? <Loader2 className="w-4 h-4 animate-spin" /> : <span>Save Tag Only</span>}
                  </button>
                  <button
                    onClick={handleCancelConnect}
                    disabled={isBusy}
                    className="px-3 py-2 bg-gray-700 hover:bg-gray-600 text-gray-300 text-sm rounded-lg transition-colors"
                  >
                    Cancel
                  </button>
                </div>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
};

export default PlatformConnector;
