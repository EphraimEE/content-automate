import React, { useState, useEffect } from 'react';
import { Outlet, Link, useLocation } from 'react-router-dom';
import { LayoutDashboard, FolderKanban, Calendar, Settings } from 'lucide-react';
import { listPlatforms } from '../api/client';
import { PlatformAccount } from '../types';

const Layout = () => {
  const location = useLocation();
  const [accounts, setAccounts] = useState<PlatformAccount[]>([]);

  useEffect(() => {
    listPlatforms()
      .then(res => setAccounts(res.data || []))
      .catch(() => {});
  }, [location.pathname]);

  const getAccountStatus = (plat: string): 'oauth' | 'tag_only' | 'none' => {
    const acc = accounts.find(a => a.platform.toLowerCase() === plat && a.is_active);
    if (!acc) return 'none';
    return acc.oauth_connected ? 'oauth' : 'tag_only';
  };

  const statusTitle = (label: string, plat: string) => {
    const st = getAccountStatus(plat);
    if (st === 'oauth') return `${label}: OAuth Authorized`;
    if (st === 'tag_only') return `${label}: Tag Only (OAuth required to publish)`;
    return `${label}: Not Connected`;
  };

  const navItems = [
    { name: 'Dashboard', path: '/', icon: <LayoutDashboard size={20} /> },
    { name: 'Projects', path: '/projects', icon: <FolderKanban size={20} /> },
    { name: 'Schedule', path: '/schedule', icon: <Calendar size={20} /> },
    { name: 'Settings', path: '/settings', icon: <Settings size={20} /> },
  ];

  return (
    <div className="flex h-screen bg-gray-900 text-gray-100 overflow-hidden">
      <div className="w-64 bg-gray-800 border-r border-gray-700 flex flex-col">
        <div className="p-4 border-b border-gray-700">
          <div className="text-xl font-bold bg-gradient-to-r from-blue-400 to-indigo-400 bg-clip-text text-transparent">
            Content Autopilot
          </div>
          <div className="text-xs text-gray-500 mt-0.5">Short-form Video Studio</div>
        </div>
        <nav className="flex-1 p-4 space-y-2">
          {navItems.map((item) => (
            <Link
              key={item.name}
              to={item.path}
              className={`flex items-center space-x-3 p-3 rounded-lg transition-colors ${
                location.pathname === item.path
                  ? 'bg-blue-600/20 text-blue-400 border border-blue-500/30 font-medium'
                  : 'text-gray-400 hover:bg-gray-700/60 hover:text-white'
              }`}
            >
              {item.icon}
              <span>{item.name}</span>
            </Link>
          ))}
        </nav>
        <div className="p-4 border-t border-gray-700 text-xs text-gray-400">
          <div className="text-[11px] font-semibold text-gray-400 uppercase tracking-wider mb-2">
            Publishing Channels
          </div>
          <div className="flex items-center justify-between bg-gray-900/80 p-2 rounded-lg border border-gray-700">
            <Link
              to="/settings"
              className="flex items-center space-x-1.5 hover:text-white transition-colors"
              title={statusTitle('YouTube', 'youtube')}
            >
              <span
                className={`w-2.5 h-2.5 rounded-full transition-colors ${
                  getAccountStatus('youtube') === 'oauth'
                    ? 'bg-red-500 shadow-[0_0_8px_rgba(239,68,68,0.6)]'
                    : getAccountStatus('youtube') === 'tag_only'
                    ? 'bg-amber-400'
                    : 'bg-gray-600'
                }`}
              />
              <span className="text-[11px] font-medium">YT</span>
            </Link>
            <Link
              to="/settings"
              className="flex items-center space-x-1.5 hover:text-white transition-colors"
              title={statusTitle('TikTok', 'tiktok')}
            >
              <span
                className={`w-2.5 h-2.5 rounded-full transition-colors ${
                  getAccountStatus('tiktok') === 'oauth'
                    ? 'bg-cyan-400 shadow-[0_0_8px_rgba(34,211,238,0.6)]'
                    : getAccountStatus('tiktok') === 'tag_only'
                    ? 'bg-amber-400'
                    : 'bg-gray-600'
                }`}
              />
              <span className="text-[11px] font-medium">TikTok</span>
            </Link>
            <Link
              to="/settings"
              className="flex items-center space-x-1.5 hover:text-white transition-colors"
              title={statusTitle('X / Twitter', 'twitter')}
            >
              <span
                className={`w-2.5 h-2.5 rounded-full transition-colors ${
                  getAccountStatus('twitter') === 'oauth'
                    ? 'bg-sky-400 shadow-[0_0_8px_rgba(56,189,248,0.6)]'
                    : getAccountStatus('twitter') === 'tag_only'
                    ? 'bg-amber-400'
                    : 'bg-gray-600'
                }`}
              />
              <span className="text-[11px] font-medium">X</span>
            </Link>
          </div>
        </div>
      </div>
      <div className="flex-1 flex flex-col overflow-hidden">
        <header className="h-16 border-b border-gray-700 flex items-center justify-between px-6 bg-gray-800/40 backdrop-blur-sm">
          <h2 className="text-lg font-semibold capitalize text-gray-200">
            {location.pathname === '/' ? 'Dashboard' : location.pathname.split('/')[1]}
          </h2>
          <div className="flex items-center space-x-3 text-xs text-gray-400">
            <span className="inline-block w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
            <span>Local Engine Active</span>
          </div>
        </header>
        <main className="flex-1 overflow-auto p-6 bg-gray-900">
          <Outlet />
        </main>
      </div>
    </div>
  );
};

export default Layout;
