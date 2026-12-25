import React from 'react';
import PlatformConnector from '../components/PlatformConnector';

const Settings = () => {
  return (
    <div className="max-w-2xl space-y-8">
      <div>
        <h1 className="text-2xl font-bold mb-2">Settings</h1>
        <p className="text-sm text-gray-400 mb-6">Manage platform accounts, publishing authorization, and system preferences.</p>

        {/* Informative Guidance Card */}
        <div className="mb-6 p-4 rounded-xl bg-indigo-950/40 border border-indigo-500/30 text-xs text-indigo-200 space-y-2">
          <div className="font-semibold text-indigo-300 text-sm flex items-center gap-1.5">
            <span>ℹ️</span> How Social Media Publishing Works
          </div>
          <p className="leading-relaxed">
            Social platforms (<strong>YouTube</strong>, <strong>TikTok</strong>, <strong>X</strong>) strictly require official <strong>OAuth 2.0 authorization</strong> to upload videos to an account. Typing an account handle tags your content metadata, but live API uploads require adding your Developer API credentials to <code className="bg-indigo-900/60 px-1.5 py-0.5 rounded text-indigo-200">backend/.env</code>.
          </p>
          <div className="pt-1 flex items-center gap-2 text-indigo-300">
            <span className="font-medium">💡 Fast Alternative:</span>
            <span>You can download the full-res 1080×1920 MP4 directly from any project page and upload it in seconds via YouTube Studio or the TikTok app!</span>
          </div>
        </div>

        <h2 className="text-lg font-medium mb-4 text-gray-300">Connected Platforms</h2>
        <PlatformConnector />
      </div>
      <div>
        <h2 className="text-lg font-medium mb-4 text-gray-300">App Preferences</h2>
        <div className="bg-gray-800 p-6 rounded-lg border border-gray-700 space-y-4">
          <div>
            <label className="block text-sm text-gray-400 mb-1">Timezone</label>
            <select className="w-full bg-gray-900 border border-gray-700 rounded p-2 text-white">
              <option>UTC</option>
              <option>America/New_York</option>
              <option>Europe/London</option>
            </select>
          </div>
          <div>
            <label className="block text-sm text-gray-400 mb-1">Default Style</label>
            <select className="w-full bg-gray-900 border border-gray-700 rounded p-2 text-white">
              <option>Educational</option>
              <option>Entertaining</option>
            </select>
          </div>
        </div>
      </div>
    </div>
  );
};

export default Settings;
