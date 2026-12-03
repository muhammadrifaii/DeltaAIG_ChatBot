import React, { useState } from 'react';
import {
  Bookmark,
  Check,
  Database,
  Home,
  MessageSquare,
  PanelLeftClose,
  Pencil,
  Plus,
  Search,
  Settings,
  Trash2,
  User,
  X,
} from 'lucide-react';

function groupSessionsByDate(sessions, t) {
  const now = new Date();
  const startOfToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const oneDay = 86400000;
  const groups = [
    { key: 'today', label: t.today, items: [] },
    { key: 'yesterday', label: t.yesterday, items: [] },
    { key: 'week', label: t.prev7Days, items: [] },
    { key: 'older', label: t.older, items: [] },
  ];

  for (const s of sessions) {
    const ts = new Date(s.updated_at || s.created_at).getTime();
    if (ts >= startOfToday) groups[0].items.push(s);
    else if (ts >= startOfToday - oneDay) groups[1].items.push(s);
    else if (ts >= startOfToday - 7 * oneDay) groups[2].items.push(s);
    else groups[3].items.push(s);
  }
  return groups.filter((g) => g.items.length > 0);
}

export function Sidebar({
  t,
  activeView,
  setActiveView,
  sessions,
  activeSessionId,
  searchQuery,
  setSearchQuery,
  onNewChat,
  onSelectSession,
  onRenameSession,
  onDeleteSession,
  onDeleteAllSessions,
  onOpenSettings,
  profile,
  dbConnected,
  mobileOpen,
  setMobileOpen,
  collapsed,
  onToggleCollapse,
  sidebarWidth,
  onResizeWidth,
}) {
  const [editingId, setEditingId] = useState(null);
  const [editTitle, setEditTitle] = useState('');
  const [confirmClearAll, setConfirmClearAll] = useState(false);
  const [isResizing, setIsResizing] = useState(false);
  const [isDesktop, setIsDesktop] = useState(() =>
    typeof window !== 'undefined' ? window.innerWidth >= 1024 : true
  );

  React.useEffect(() => {
    const mq = window.matchMedia('(min-width: 1024px)');
    const onChange = (e) => setIsDesktop(e.matches);
    setIsDesktop(mq.matches);
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, []);

  React.useEffect(() => {
    if (!isResizing) return;
    const handleMove = (e) => {
      const next = Math.min(460, Math.max(220, e.clientX));
      onResizeWidth(next);
    };
    const handleUp = () => {
      setIsResizing(false);
      document.body.style.cursor = '';
      document.body.style.userSelect = '';
    };
    document.body.style.cursor = 'col-resize';
    document.body.style.userSelect = 'none';
    window.addEventListener('mousemove', handleMove);
    window.addEventListener('mouseup', handleUp);
    return () => {
      document.body.style.cursor = '';
      document.body.style.userSelect = '';
      window.removeEventListener('mousemove', handleMove);
      window.removeEventListener('mouseup', handleUp);
    };
  }, [isResizing, onResizeWidth]);

  const grouped = groupSessionsByDate(sessions, t);

  const startRename = (e, sess) => {
    e.stopPropagation();
    setEditingId(sess.id);
    setEditTitle(sess.title);
  };

  const commitRename = (e, id) => {
    e.stopPropagation();
    if (editTitle.trim()) onRenameSession(id, editTitle.trim());
    setEditingId(null);
  };

  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 bg-black/65 z-30 lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      <aside
        style={isDesktop && !collapsed ? { width: `${sidebarWidth}px` } : undefined}
        className={`fixed lg:relative inset-y-0 left-0 z-40 w-[285px] max-w-[85vw] lg:max-w-none shrink-0 border-r border-[#2e364f] bg-[#191d2b] flex flex-col min-h-0 transition-transform duration-200 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        } ${collapsed ? 'lg:hidden' : ''}`}
      >
        {/* Header Logo + Home & Collapse Controls (logo-only, no text next to logo) */}
        <div className="px-4 py-3.5 min-h-[64px] border-b border-[#2e364f] flex items-center justify-between gap-3">
          <button
            type="button"
            onClick={() => { setActiveView('landing'); setMobileOpen(false); }}
            className="flex items-center text-left cursor-pointer min-w-0 group/logo"
            title={t.navHome}
          >
            <img
              src="https://deltarune.com/assets/images/logo.png"
              alt="Deltarune"
              className="h-6 w-auto object-contain shrink-0 group-hover/logo:opacity-90 transition-opacity"
            />
          </button>

          <div className="flex items-center gap-1.5 shrink-0">
            <div className="relative group/home">
              <button
                type="button"
                onClick={() => { setActiveView('landing'); setMobileOpen(false); }}
                title={t.navHome}
                aria-label={t.navHome}
                className="w-9 h-9 inline-flex items-center justify-center rounded-[10px] bg-[#202638] border border-[#2e364f] text-[#c7bfa8] hover:text-[#12151f] hover:bg-[#e09f3e] hover:border-[#e09f3e] transition-colors duration-150 cursor-pointer"
              >
                <Home className="w-[18px] h-[18px] stroke-[2]" />
              </button>
              <div
                role="tooltip"
                className="pointer-events-none absolute right-0 top-full mt-2 z-50 px-2.5 py-1 rounded-[8px] bg-[#0d1018] border border-[#2e364f] text-[12px] font-medium text-[#f0e7d5] whitespace-nowrap opacity-0 translate-y-0.5 group-hover/home:opacity-100 group-hover/home:translate-y-0 group-focus-within/home:opacity-100 transition-all duration-150"
              >
                {t.navHome}
              </div>
            </div>

            <div className="relative group/collapse">
              <button
                type="button"
                onClick={() => {
                  if (isDesktop) onToggleCollapse();
                  else setMobileOpen(false);
                }}
                title={t.collapseSidebar}
                aria-label={t.collapseSidebar}
                className="w-9 h-9 inline-flex items-center justify-center rounded-[10px] bg-[#202638] border border-[#2e364f] text-[#c7bfa8] hover:text-[#12151f] hover:bg-[#e09f3e] hover:border-[#e09f3e] transition-colors duration-150 cursor-pointer"
              >
                <PanelLeftClose className="w-[18px] h-[18px] stroke-[2]" />
              </button>
              <div
                role="tooltip"
                className="pointer-events-none absolute right-0 top-full mt-2 z-50 px-2.5 py-1 rounded-[8px] bg-[#0d1018] border border-[#2e364f] text-[12px] font-medium text-[#f0e7d5] whitespace-nowrap opacity-0 translate-y-0.5 group-hover/collapse:opacity-100 group-hover/collapse:translate-y-0 group-focus-within/collapse:opacity-100 transition-all duration-150"
              >
                {t.collapseSidebar}
              </div>
            </div>
          </div>
        </div>

        {/* New Chat + Search */}
        <div className="p-3 space-y-2.5">
          <button
            type="button"
            onClick={() => { onNewChat(); setActiveView('chat'); setMobileOpen(false); }}
            className="w-full btn-gold-primary cursor-pointer"
          >
            <Plus className="w-4 h-4" />
            <span>{t.newChat}</span>
          </button>

          <div className="relative">
            <Search className="w-3.5 h-3.5 text-[#8d95ab] absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder={t.searchHistory}
              className="w-full pl-8.5 pr-3 py-2 rounded-[10px] border border-[#2e364f] bg-[#0d1018] text-[13px] text-[#f0e7d5] placeholder:text-[#8d95ab] focus:outline-none focus:border-[#2ec4b6]"
            />
          </div>
        </div>

        {/* Navigation Links */}
        <div className="px-3 pb-2.5 space-y-1 border-b border-[#2e364f]">
          <button
            type="button"
            onClick={() => { setActiveView('chat'); setMobileOpen(false); }}
            className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-[10px] text-[14px] font-medium cursor-pointer transition-colors border ${
              activeView === 'chat'
                ? 'bg-[#202638] border-[#e09f3e] text-[#f0e7d5]'
                : 'border-transparent text-[#c7bfa8] hover:bg-[#202638] hover:text-[#f0e7d5]'
            }`}
          >
            <MessageSquare className="w-4 h-4" />
            <span>{t.chatsTab}</span>
          </button>

          <button
            type="button"
            onClick={() => { setActiveView('bookmarks'); setMobileOpen(false); }}
            className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-[10px] text-[14px] font-medium cursor-pointer transition-colors border ${
              activeView === 'bookmarks'
                ? 'bg-[#202638] border-[#e09f3e] text-[#f0e7d5]'
                : 'border-transparent text-[#c7bfa8] hover:bg-[#202638] hover:text-[#f0e7d5]'
            }`}
          >
            <Bookmark className="w-4 h-4" />
            <span>{t.bookmarksTab}</span>
          </button>

          <button
            type="button"
            onClick={() => { setActiveView('database'); setMobileOpen(false); }}
            className={`w-full flex items-center justify-between px-3 py-2 rounded-[10px] text-[14px] font-medium cursor-pointer transition-colors border ${
              activeView === 'database'
                ? 'bg-[#202638] border-[#e09f3e] text-[#f0e7d5]'
                : 'border-transparent text-[#c7bfa8] hover:bg-[#202638] hover:text-[#f0e7d5]'
            }`}
          >
            <span className="flex items-center gap-2.5">
              <Database className="w-4 h-4 text-[#2ec4b6]" />
              <span>{t.dbTab}</span>
            </span>
            <span className={`w-2 h-2 rounded-full ${dbConnected ? 'bg-[#4ade80]' : 'bg-[#f59e0b]'}`} />
          </button>
        </div>

        {/* Grouped Chat History */}
        <div className="flex-1 min-h-0 scroll-area px-3 py-3 space-y-4">
          {grouped.length === 0 ? (
            <p className="text-[13px] text-[#8d95ab] px-2">{t.noHistory}</p>
          ) : (
            grouped.map((group) => (
              <div key={group.key}>
                <div className="px-2 pb-1.5 text-[11px] font-semibold uppercase tracking-wider text-[#8d95ab]">
                  {group.label}
                </div>
                <div className="space-y-1">
                  {group.items.map((sess) => {
                    const isActive = sess.id === activeSessionId && activeView === 'chat';
                    return (
                      <div
                        key={sess.id}
                        onClick={() => { onSelectSession(sess.id); setActiveView('chat'); setMobileOpen(false); }}
                        className={`group flex items-center justify-between gap-1.5 px-3 py-2 rounded-[10px] text-[13px] cursor-pointer transition-colors border ${
                          isActive
                            ? 'bg-[#202638] border-[#2ec4b6]/70 text-[#f0e7d5] font-medium'
                            : 'border-transparent text-[#c7bfa8] hover:bg-[#202638] hover:text-[#f0e7d5]'
                        }`}
                      >
                        {editingId === sess.id ? (
                          <div className="flex items-center gap-1 w-full" onClick={(e) => e.stopPropagation()}>
                            <input
                              type="text"
                              value={editTitle}
                              onChange={(e) => setEditTitle(e.target.value)}
                              onKeyDown={(e) => {
                                if (e.key === 'Enter') commitRename(e, sess.id);
                                if (e.key === 'Escape') setEditingId(null);
                              }}
                              autoFocus
                              className="w-full px-2.5 py-1 rounded-[8px] border border-[#2ec4b6] bg-[#0d1018] text-[13px] text-[#f0e7d5] focus:outline-none"
                            />
                            <button type="button" onClick={(e) => commitRename(e, sess.id)} className="p-1 text-[#4ade80] cursor-pointer">
                              <Check className="w-3.5 h-3.5" />
                            </button>
                            <button type="button" onClick={() => setEditingId(null)} className="p-1 text-[#8d95ab] cursor-pointer">
                              <X className="w-3.5 h-3.5" />
                            </button>
                          </div>
                        ) : (
                          <>
                            <span className="truncate">{sess.title}</span>
                            <div className="flex lg:opacity-0 lg:group-hover:opacity-100 items-center gap-0.5 shrink-0 transition-opacity">
                              <button
                                type="button"
                                title={t.renameChat}
                                onClick={(e) => startRename(e, sess)}
                                className="p-1.5 rounded-[8px] hover:bg-[#12151f] text-[#8d95ab] hover:text-[#f0e7d5] cursor-pointer"
                              >
                                <Pencil className="w-3.5 h-3.5" />
                              </button>
                              <button
                                type="button"
                                title={t.deleteChat}
                                onClick={(e) => { e.stopPropagation(); onDeleteSession(sess.id); }}
                                className="p-1.5 rounded-[8px] hover:bg-[#12151f] text-[#8d95ab] hover:text-[#f43f5e] cursor-pointer"
                              >
                                <Trash2 className="w-3.5 h-3.5" />
                              </button>
                            </div>
                          </>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            ))
          )}
        </div>

        {/* Footer: Delete All + Profile + Settings */}
        <div className="p-3 border-t border-[#2e364f] space-y-2">
          {sessions.length > 0 && (
            <button
              type="button"
              onClick={() => setConfirmClearAll(true)}
              className="w-full flex items-center gap-2 px-3 py-2 rounded-[10px] text-[12px] text-[#8d95ab] hover:text-[#f43f5e] hover:bg-[#202638] transition-colors cursor-pointer"
            >
              <Trash2 className="w-3.5 h-3.5" />
              <span>{t.deleteAllHistory}</span>
            </button>
          )}

          <div className="flex items-center justify-between gap-2 px-3 py-2 rounded-[10px] bg-[#202638] border border-[#2e364f]">
            <div className="flex items-center gap-2.5 min-w-0">
              <div className="relative w-8 h-8 rounded-[8px] bg-[#e09f3e] text-[#12151f] flex items-center justify-center shrink-0">
                <User className="w-4 h-4" />
                <span className={`absolute -bottom-0.5 -right-0.5 w-2.5 h-2.5 rounded-full border-2 border-[#202638] ${dbConnected ? 'bg-[#4ade80]' : 'bg-[#f59e0b]'}`} />
              </div>
              <div className="min-w-0">
                <div className="text-[13px] font-medium text-[#f0e7d5] truncate">
                  {profile?.display_name || 'Player'}
                </div>
                <div className="text-[11px] text-[#8d95ab] uppercase tabular-nums">
                  {profile?.preferred_lang || 'id'} · {dbConnected ? 'Neo4j Ready' : 'Neo4j Offline'}
                </div>
              </div>
            </div>
            <button
              type="button"
              onClick={onOpenSettings}
              title={t.settingsTab}
              className="p-2 rounded-[8px] hover:bg-[#12151f] text-[#c7bfa8] hover:text-[#f0e7d5] cursor-pointer"
            >
              <Settings className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Horizontal Resize Handle */}
        {!collapsed && (
          <div
            role="separator"
            aria-orientation="vertical"
            onMouseDown={(e) => {
              e.preventDefault();
              setIsResizing(true);
            }}
            onDoubleClick={() => onResizeWidth(285)}
            title="Drag to resize sidebar (double-click to reset)"
            className={`hidden lg:block absolute top-0 right-0 bottom-0 w-1.5 cursor-col-resize z-50 transition-colors ${
              isResizing ? 'bg-[#e09f3e]' : 'hover:bg-[#e09f3e]/60'
            }`}
          />
        )}
      </aside>

      {/* Delete All Confirmation Modal */}
      {confirmClearAll && (
        <div className="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4">
          <div className="codex-panel max-w-md w-full p-6 space-y-4">
            <h3 className="font-codex text-[22px] leading-[1.2] text-[#f0e7d5]">
              {t.deleteAllConfirmTitle}
            </h3>
            <p className="text-[14px] text-[#c7bfa8]">{t.deleteAllConfirmDesc}</p>
            <div className="flex justify-end gap-2.5 pt-2">
              <button type="button" onClick={() => setConfirmClearAll(false)} className="btn-codex-ghost cursor-pointer">
                {t.cancel}
              </button>
              <button
                type="button"
                onClick={() => { setConfirmClearAll(false); onDeleteAllSessions(); }}
                className="rounded-[10px] bg-[#f43f5e] text-white font-semibold text-[14px] py-2.5 px-4 cursor-pointer hover:opacity-90"
              >
                {t.confirmDelete}
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
