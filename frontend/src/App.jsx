import React, { useCallback, useEffect, useState } from 'react';
import { PanelLeftOpen } from 'lucide-react';
import { translations } from './i18n/translations';
import { LandingPage } from './components/LandingPage';
import { Sidebar } from './components/Sidebar';
import { ChatPanel } from './components/ChatPanel';
import { KnowledgeGraphPanel } from './components/KnowledgeGraphPanel';
import { DatabasePage } from './components/DatabasePage';
import { BookmarksView } from './components/BookmarksView';
import { SettingsModal } from './components/SettingsModal';

async function apiJson(url, opts = {}) {
  const res = await fetch(url, opts);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || data.error || `HTTP ${res.status}`);
  return data;
}

export default function App() {
  const [activeView, setActiveView] = useState('landing'); // 'landing' | 'chat' | 'database' | 'bookmarks'
  const [profile, setProfile] = useState({ display_name: 'Player / Researcher', preferred_lang: 'id', theme_mode: 'dark' });
  const [dbStatus, setDbStatus] = useState(null);
  const [sessions, setSessions] = useState([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [activeSessionId, setActiveSessionId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [bookmarks, setBookmarks] = useState([]);

  // Knowledge Graph panel state (Neovis.js — default open on desktop >= 1024px, closed on mobile)
  const [kgOpen, setKgOpen] = useState(() => (typeof window !== 'undefined' ? window.innerWidth >= 1024 : true));
  const [graphRequest, setGraphRequest] = useState(() => ({ type: 'overview', ts: Date.now() }));

  // Streaming state
  const [isStreaming, setIsStreaming] = useState(false);
  const [streamingTrace, setStreamingTrace] = useState([]);
  const [streamingContent, setStreamingContent] = useState('');

  // UI state
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [sidebarWidth, setSidebarWidth] = useState(285);

  const lang = profile?.preferred_lang === 'en' ? 'en' : 'id';
  const t = translations[lang];

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', profile?.theme_mode === 'dark' ? 'dark' : 'light');
  }, [profile?.theme_mode]);

  const refreshDbStatus = useCallback(async () => {
    try {
      const data = await apiJson('/api/db/status');
      setDbStatus(data);
    } catch (e) {
      setDbStatus({ connected: false, error: e.message });
    }
  }, []);

  const refreshSessions = useCallback(async (q = '') => {
    try {
      const data = await apiJson(`/api/sessions${q ? `?q=${encodeURIComponent(q)}` : ''}`);
      setSessions(data.sessions || []);
    } catch {
      // Ignore initial load error
    }
  }, []);

  const refreshBookmarks = useCallback(async () => {
    try {
      const data = await apiJson('/api/bookmarks');
      setBookmarks(data.bookmarks || []);
    } catch {
      // Ignore
    }
  }, []);

  const requestGraphOverview = useCallback(() => {
    setGraphRequest({ type: 'overview', ts: Date.now() });
  }, []);

  useEffect(() => {
    apiJson('/api/profile').then(setProfile).catch(() => {});
    refreshDbStatus();
    refreshSessions();
    refreshBookmarks();
  }, [refreshDbStatus, refreshSessions, refreshBookmarks]);

  useEffect(() => {
    const timer = setTimeout(() => {
      refreshSessions(searchQuery);
    }, 220);
    return () => clearTimeout(timer);
  }, [searchQuery, refreshSessions]);

  const handleSaveProfile = async (updates) => {
    try {
      const saved = await apiJson('/api/profile', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(updates),
      });
      setProfile(saved);
    } catch {
      setProfile((prev) => ({ ...prev, ...updates }));
    }
  };

  const handleSetLang = (newLang) => {
    handleSaveProfile({ preferred_lang: newLang });
  };

  const handleNewChat = async () => {
    setActiveSessionId(null);
    setMessages([]);
    requestGraphOverview();
  };

  const handleSelectSession = async (id) => {
    try {
      const data = await apiJson(`/api/sessions/${id}`);
      setActiveSessionId(data.id);
      setMessages(data.messages || []);
      // Restore latest message's relevant Neo4j graph context in Neovis.js
      const lastWithGraph = [...(data.messages || [])]
        .reverse()
        .find((m) => m.graph_snapshot?.nodes?.length > 0 || m.references?.length > 0);
      if (lastWithGraph) {
        const snap = lastWithGraph.graph_snapshot;
        const refIds = (lastWithGraph.references || []).map((r) => r.node_id).filter(Boolean);
        const snapIds = snap?.node_ids || (snap?.nodes || []).map((n) => n.id).filter(Boolean);
        const relevantIds =
          snapIds.length > 0 && snapIds.length <= 15
            ? snapIds
            : refIds.length > 0
            ? refIds
            : snapIds;
        setGraphRequest({
          type: 'chat-graph',
          nodeIds: relevantIds,
          graphSnapshot: snap,
          intent: snap?.intent || null,
          ts: Date.now(),
        });
      } else {
        requestGraphOverview();
      }
    } catch {
      // Ignore
    }
  };

  const handleRenameSession = async (id, title) => {
    try {
      await apiJson(`/api/sessions/${id}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title }),
      });
      refreshSessions(searchQuery);
    } catch {
      // Ignore
    }
  };

  const handleDeleteSession = async (id) => {
    try {
      await apiJson(`/api/sessions/${id}`, { method: 'DELETE' });
      if (activeSessionId === id) {
        setActiveSessionId(null);
        setMessages([]);
      }
      refreshSessions(searchQuery);
      refreshBookmarks();
    } catch {
      // Ignore
    }
  };

  const handleDeleteAllSessions = async () => {
    try {
      await apiJson('/api/sessions', { method: 'DELETE' });
      setActiveSessionId(null);
      setMessages([]);
      refreshSessions('');
      refreshBookmarks();
    } catch {
      // Ignore
    }
  };

  const runChatStream = async (question, regenerateId = null) => {
    if (isStreaming) return;
    setActiveView('chat');
    setIsStreaming(true);
    setStreamingTrace([]);
    setStreamingContent('');

    if (regenerateId) {
      setMessages((prev) => prev.filter((m) => m.id !== regenerateId));
    } else {
      const tempUserMsg = { id: `tmp-${Date.now()}`, role: 'user', content: question };
      setMessages((prev) => [...prev, tempUserMsg]);
    }

    let currentSessionId = activeSessionId;

    try {
      const response = await fetch('/api/chat/stream', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          session_id: currentSessionId,
          question,
          language: lang,
          regenerate_message_id: regenerateId,
        }),
      });

      if (!response.ok || !response.body) {
        throw new Error(`HTTP ${response.status}`);
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        const frames = buffer.split('\n\n');
        buffer = frames.pop() || '';

        for (const frame of frames) {
          const lines = frame.split('\n');
          let eventName = 'message';
          let dataRaw = '';
          for (const line of lines) {
            if (line.startsWith('event:')) eventName = line.slice(6).trim();
            else if (line.startsWith('data:')) dataRaw += line.slice(5).trim();
          }
          if (!dataRaw) continue;
          const payload = JSON.parse(dataRaw);

          if (eventName === 'session') {
            currentSessionId = payload.session_id;
            setActiveSessionId(payload.session_id);
          } else if (eventName === 'stage_start') {
            setStreamingTrace((prev) => {
              const filtered = prev.filter((s) => s.stage_id !== payload.stage_id);
              return [...filtered, { stage_id: payload.stage_id, status: 'running', startedAt: Date.now() }];
            });
          } else if (eventName === 'stage_end') {
            setStreamingTrace((prev) => {
              const idx = prev.findIndex((s) => s.stage_id === payload.stage_id);
              if (idx >= 0) {
                const copy = [...prev];
                copy[idx] = payload;
                return copy;
              }
              return [...prev, payload];
            });
          } else if (eventName === 'token') {
            setStreamingContent((prev) => prev + (payload.delta || ''));
          } else if (eventName === 'final') {
            if (payload.graph?.nodes?.length > 0) {
              setGraphRequest({
                type: 'chat-graph',
                nodeIds: payload.graph.node_ids || payload.graph.nodes.map((n) => n.id).filter(Boolean),
                graphSnapshot: payload.graph,
                intent: payload.graph.intent || payload.intent || null,
                ts: Date.now(),
              });
            }
            if (payload.message) {
              setMessages((prev) => [...prev, payload.message]);
            }
          }
        }
      }
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          role: 'assistant',
          content: `Error: ${err.message}`,
          references: [],
          follow_ups: [],
        },
      ]);
    } finally {
      setIsStreaming(false);
      setStreamingTrace([]);
      setStreamingContent('');
      refreshSessions(searchQuery);
      refreshDbStatus();
    }
  };

  const handleToggleBookmark = async (msgId) => {
    try {
      const res = await apiJson(`/api/messages/${msgId}/bookmark`, { method: 'POST' });
      setMessages((prev) => prev.map((m) => (m.id === msgId ? { ...m, is_bookmarked: res.is_bookmarked } : m)));
      refreshBookmarks();
    } catch {
      // Ignore
    }
  };

  const handleSetFeedback = async (msgId, feedback) => {
    try {
      const res = await apiJson(`/api/messages/${msgId}/feedback`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ feedback }),
      });
      setMessages((prev) => prev.map((m) => (m.id === msgId ? { ...m, feedback: res.feedback } : m)));
    } catch {
      // Ignore
    }
  };

  const handleFocusReferenceNode = (nodeId, msgGraph, msgRefs = []) => {
    setKgOpen(true);
    const snap = msgGraph?.nodes?.length ? msgGraph : null;
    const refIds = (msgRefs || []).map((r) => r.node_id).filter(Boolean);
    const snapIds = snap ? snap.node_ids || snap.nodes.map((n) => n.id).filter(Boolean) : [];
    const relevantIds =
      snapIds.length > 0 && snapIds.length <= 15
        ? snapIds
        : refIds.length > 0
        ? refIds
        : snapIds;
    if (relevantIds.length > 0) {
      if (nodeId && !relevantIds.includes(nodeId)) relevantIds.push(nodeId);
      setGraphRequest({
        type: 'chat-graph',
        nodeIds: relevantIds,
        graphSnapshot: snap,
        intent: snap?.intent || null,
        focusNodeId: nodeId,
        ts: Date.now(),
      });
    } else if (nodeId) {
      setGraphRequest({
        type: 'chat-graph',
        nodeIds: [nodeId],
        focusNodeId: nodeId,
        ts: Date.now(),
      });
    }
  };

  const handleExploreInGraph = (req) => {
    setActiveView('chat');
    setKgOpen(true);
    setGraphRequest({ ...req, ts: Date.now() });
  };

  const handleBuildVector = async () => {
    try {
      const res = await apiJson('/api/vector/build', { method: 'POST' });
      await refreshDbStatus();
      return { ok: true, ...res };
    } catch (e) {
      return { ok: false, error: e.message };
    }
  };

  if (activeView === 'landing') {
    return (
      <LandingPage
        t={t}
        lang={lang}
        setLang={handleSetLang}
        dbStatus={dbStatus}
        onStartChat={() => {
          setActiveView('chat');
          requestGraphOverview();
        }}
        onOpenDb={() => {
          setActiveView('database');
          refreshDbStatus();
        }}
        onSelectSample={(q) => {
          runChatStream(q);
        }}
      />
    );
  }

  return (
    <div className="h-dvh w-full overflow-hidden flex bg-[#12151f] text-[#c7bfa8]">
      <Sidebar
        t={t}
        activeView={activeView}
        setActiveView={(v) => {
          setActiveView(v);
          if (v === 'database') refreshDbStatus();
          if (v === 'bookmarks') refreshBookmarks();
        }}
        sessions={sessions}
        activeSessionId={activeSessionId}
        searchQuery={searchQuery}
        setSearchQuery={setSearchQuery}
        onNewChat={handleNewChat}
        onSelectSession={handleSelectSession}
        onRenameSession={handleRenameSession}
        onDeleteSession={handleDeleteSession}
        onDeleteAllSessions={handleDeleteAllSessions}
        onOpenSettings={() => setSettingsOpen(true)}
        profile={profile}
        dbConnected={!!dbStatus?.connected}
        mobileOpen={mobileSidebarOpen}
        setMobileOpen={setMobileSidebarOpen}
        collapsed={sidebarCollapsed}
        onToggleCollapse={() => setSidebarCollapsed((c) => !c)}
        sidebarWidth={sidebarWidth}
        onResizeWidth={setSidebarWidth}
      />

      {activeView === 'chat' && (
        <>
          <ChatPanel
            t={t}
            messages={messages}
            isStreaming={isStreaming}
            streamingTrace={streamingTrace}
            streamingContent={streamingContent}
            onSendMessage={(q) => runChatStream(q)}
            onRegenerate={(msgId, q) => runChatStream(q, msgId)}
            onToggleBookmark={handleToggleBookmark}
            onSetFeedback={handleSetFeedback}
            onFocusReferenceNode={handleFocusReferenceNode}
            kgOpen={kgOpen}
            onToggleKg={() => {
              setKgOpen((prev) => !prev);
            }}
            onOpenMobileSidebar={() => setMobileSidebarOpen(true)}
            sidebarCollapsed={sidebarCollapsed}
            onExpandSidebar={() => setSidebarCollapsed(false)}
            dbConnected={!!dbStatus?.connected}
          />

          {kgOpen && (
            <KnowledgeGraphPanel
              t={t}
              lang={lang}
              dbStatus={dbStatus}
              graphRequest={graphRequest}
              onAskAboutNode={(node) => {
                const prompt =
                  lang === 'id'
                    ? `Jelaskan detail tentang ${node.display_name} (${node.primary_label}) dan hubungannya di Deltarune.`
                    : `Explain details about ${node.display_name} (${node.primary_label}) and its relationships in Deltarune.`;
                runChatStream(prompt);
              }}
              onClose={() => setKgOpen(false)}
            />
          )}
        </>
      )}

      {activeView === 'database' && (
        <div className="flex-1 flex flex-col min-w-0 min-h-0 h-full">
          <div className={`${sidebarCollapsed ? 'flex' : 'lg:hidden flex'} px-4 py-3 border-b border-[#2e364f] bg-[#191d2b] items-center gap-3`}>
            <button type="button" onClick={() => setMobileSidebarOpen(true)} className="lg:hidden px-3.5 py-1.5 rounded-[10px] bg-[#202638] border border-[#2e364f] text-[#f0e7d5] text-[13px] font-medium cursor-pointer">
              Menu
            </button>
            {sidebarCollapsed && (
              <button
                type="button"
                onClick={() => setSidebarCollapsed(false)}
                title={t.expandSidebar}
                aria-label={t.expandSidebar}
                className="hidden lg:inline-flex w-9 h-9 items-center justify-center rounded-[10px] bg-[#202638] border border-[#2e364f] text-[#c7bfa8] hover:text-[#12151f] hover:bg-[#e09f3e] hover:border-[#e09f3e] transition-colors cursor-pointer"
              >
                <PanelLeftOpen className="w-[18px] h-[18px] stroke-[2]" />
              </button>
            )}
            <span className="font-semibold text-[15px] text-[#f0e7d5]">{t.dbTab}</span>
          </div>
          <DatabasePage
            t={t}
            dbStatus={dbStatus}
            onRefresh={refreshDbStatus}
            onBuildVector={handleBuildVector}
            onBackToChat={() => setActiveView('chat')}
            onExploreInGraph={handleExploreInGraph}
          />
        </div>
      )}

      {activeView === 'bookmarks' && (
        <div className="flex-1 flex flex-col min-w-0 min-h-0 h-full">
          <div className={`${sidebarCollapsed ? 'flex' : 'lg:hidden flex'} px-4 py-3 border-b border-[#2e364f] bg-[#191d2b] items-center gap-3`}>
            <button type="button" onClick={() => setMobileSidebarOpen(true)} className="lg:hidden px-3.5 py-1.5 rounded-[10px] bg-[#202638] border border-[#2e364f] text-[#f0e7d5] text-[13px] font-medium cursor-pointer">
              Menu
            </button>
            {sidebarCollapsed && (
              <button
                type="button"
                onClick={() => setSidebarCollapsed(false)}
                title={t.expandSidebar}
                aria-label={t.expandSidebar}
                className="hidden lg:inline-flex w-9 h-9 items-center justify-center rounded-[10px] bg-[#202638] border border-[#2e364f] text-[#c7bfa8] hover:text-[#12151f] hover:bg-[#e09f3e] hover:border-[#e09f3e] transition-colors cursor-pointer"
              >
                <PanelLeftOpen className="w-[18px] h-[18px] stroke-[2]" />
              </button>
            )}
            <span className="font-semibold text-[15px] text-[#f0e7d5]">{t.bookmarksTab}</span>
          </div>
          <BookmarksView
            t={t}
            bookmarks={bookmarks}
            onOpenSession={(sid) => {
              handleSelectSession(sid);
              setActiveView('chat');
            }}
            onRemoveBookmark={handleToggleBookmark}
          />
        </div>
      )}

      <SettingsModal
        t={t}
        open={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        profile={profile}
        onSave={handleSaveProfile}
      />
    </div>
  );
}
