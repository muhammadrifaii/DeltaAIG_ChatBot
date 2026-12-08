import React, { useEffect, useRef, useState } from 'react';
import {
  ArrowUp,
  Bookmark,
  Check,
  Copy,
  Menu,
  Network,
  PanelLeftOpen,
  RefreshCw,
  ThumbsDown,
  ThumbsUp,
  X,
} from 'lucide-react';
import { MarkdownContent } from '../utils/markdown';
import { PipelineTrace } from './PipelineTrace';

export function ChatPanel({
  t,
  messages,
  isStreaming,
  streamingTrace,
  streamingContent,
  onSendMessage,
  onRegenerate,
  onToggleBookmark,
  onSetFeedback,
  onFocusReferenceNode,
  kgOpen,
  onToggleKg,
  onOpenMobileSidebar,
  sidebarCollapsed,
  onExpandSidebar,
  dbConnected,
}) {
  const [input, setInput] = useState('');
  const [copiedId, setCopiedId] = useState(null);
  const [activeRef, setActiveRef] = useState(null);
  const endRef = useRef(null);
  const textareaRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, streamingContent, streamingTrace]);

  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, 160)}px`;
    }
  }, [input]);

  const handleSend = () => {
    const trimmed = input.trim();
    if (!trimmed || isStreaming) return;
    setInput('');
    onSendMessage(trimmed);
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const handleCopy = async (id, text) => {
    try {
      await navigator.clipboard.writeText(text || '');
      setCopiedId(id);
      setTimeout(() => setCopiedId(null), 1800);
    } catch {
      // Ignore
    }
  };

  const findPrecedingQuestion = (idx) => {
    for (let i = idx - 1; i >= 0; i--) {
      if (messages[i]?.role === 'user') return messages[i].content;
    }
    return '';
  };

  return (
    <div className="flex-1 flex flex-col min-w-0 min-h-0 h-full bg-[#12151f]">
      {/* Top Bar */}
      <header className="px-4 md:px-6 py-3.5 min-h-[64px] border-b border-[#2e364f] flex items-center justify-between gap-3 bg-[#191d2b]">
        <div className="flex items-center gap-3 min-w-0">
          <button
            type="button"
            onClick={onOpenMobileSidebar}
            className="lg:hidden p-2 rounded-[10px] bg-[#202638] border border-[#2e364f] text-[#f0e7d5] cursor-pointer"
          >
            <Menu className="w-5 h-5" />
          </button>
          {sidebarCollapsed && (
            <button
              type="button"
              onClick={onExpandSidebar}
              title={t.expandSidebar}
              aria-label={t.expandSidebar}
              className="hidden lg:inline-flex w-9 h-9 items-center justify-center rounded-[10px] bg-[#202638] border border-[#2e364f] text-[#c7bfa8] hover:text-[#12151f] hover:bg-[#e09f3e] hover:border-[#e09f3e] transition-colors duration-150 cursor-pointer shrink-0"
            >
              <PanelLeftOpen className="w-[18px] h-[18px] stroke-[2]" />
            </button>
          )}
          <span className="font-codex text-[20px] text-[#f0e7d5] truncate">{t.appName}</span>
          <span
            className={`inline-flex items-center gap-1.5 text-[12px] font-medium px-2.5 py-1 rounded-[8px] bg-[#0d1018] border border-[#2e364f] ${
              dbConnected ? 'text-[#4ade80]' : 'text-[#f59e0b]'
            }`}
          >
            <span className={`w-2 h-2 rounded-full ${dbConnected ? 'bg-[#4ade80]' : 'bg-[#f59e0b]'}`} />
            Neo4j {dbConnected ? t.dbConnected : t.dbDisconnected}
          </span>
        </div>

        <button
          type="button"
          onClick={onToggleKg}
          className={`rounded-[10px] px-3.5 py-2 text-[13px] font-medium inline-flex items-center gap-2 cursor-pointer transition-colors border ${
            kgOpen
              ? 'bg-[#e09f3e] border-[#e09f3e] text-[#12151f]'
              : 'bg-[#202638] border-[#2e364f] text-[#f0e7d5] hover:border-[#e09f3e]'
          }`}
        >
          <Network className="w-4 h-4" />
          <span>{kgOpen ? t.kgToggleClose : t.kgToggleOpen}</span>
        </button>
      </header>

      {/* Scrollable Messages Area */}
      <div className="flex-1 min-h-0 scroll-area px-4 md:px-8 py-6">
        <div className="max-w-[780px] mx-auto space-y-6">
          {messages.length === 0 && !isStreaming && (
            <div className="py-12 space-y-6">
              <h1 className="font-codex text-[34px] sm:text-[42px] leading-[1.1] tracking-[-0.02em] text-[#f0e7d5]">
                {t.welcomeTitle}
              </h1>
              <p className="text-[16px] leading-[1.6] text-[#c7bfa8] max-w-[60ch]">
                {t.welcomeSub}
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2">
                {t.sampleQuestions.map((q, idx) => (
                  <button
                    key={idx}
                    type="button"
                    onClick={() => onSendMessage(q)}
                    className="codex-panel p-4 hover:border-[#e09f3e] transition-colors text-[14px] text-[#f0e7d5] cursor-pointer text-left"
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((msg, idx) => {
            if (msg.role === 'user') {
              return (
                <div key={msg.id} className="flex justify-end">
                  <div className="rounded-[12px] bg-[#242c44] border border-[#3a4566] text-[#f0e7d5] px-5 py-3.5 text-[15px] leading-[1.55] max-w-[85%] whitespace-pre-wrap">
                    {msg.content}
                  </div>
                </div>
              );
            }

            return (
              <div key={msg.id} className="space-y-3">
                {msg.pipeline_trace && msg.pipeline_trace.length > 0 && (
                  <PipelineTrace trace={msg.pipeline_trace} isStreaming={false} t={t} />
                )}

                <div className="codex-tablet p-5 md:p-6">
                  <MarkdownContent content={msg.content} />

                  {/* Action Bar */}
                  <div className="mt-4 pt-3 border-t border-[#2e364f] flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() => handleCopy(msg.id, msg.content)}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-[8px] border border-[#2e364f] bg-[#191d2b] text-[12px] font-medium text-[#c7bfa8] hover:border-[#e09f3e] hover:text-[#f0e7d5] cursor-pointer transition-colors"
                    >
                      {copiedId === msg.id ? <Check className="w-3.5 h-3.5 text-[#4ade80]" /> : <Copy className="w-3.5 h-3.5" />}
                      <span>{copiedId === msg.id ? t.copied : t.copyAnswer}</span>
                    </button>

                    <button
                      type="button"
                      disabled={isStreaming}
                      onClick={() => onRegenerate(msg.id, findPrecedingQuestion(idx))}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-[8px] border border-[#2e364f] bg-[#191d2b] text-[12px] font-medium text-[#c7bfa8] hover:border-[#e09f3e] hover:text-[#f0e7d5] cursor-pointer transition-colors disabled:opacity-50"
                    >
                      <RefreshCw className="w-3.5 h-3.5" />
                      <span>{t.regenerate}</span>
                    </button>

                    <button
                      type="button"
                      onClick={() => onSetFeedback(msg.id, msg.feedback === 'like' ? null : 'like')}
                      className={`inline-flex items-center justify-center p-2 rounded-[8px] border bg-[#191d2b] cursor-pointer transition-colors ${
                        msg.feedback === 'like'
                          ? 'border-[#4ade80] text-[#4ade80]'
                          : 'border-[#2e364f] text-[#c7bfa8] hover:border-[#4ade80] hover:text-[#f0e7d5]'
                      }`}
                      title={t.like}
                    >
                      <ThumbsUp className="w-3.5 h-3.5" />
                    </button>

                    <button
                      type="button"
                      onClick={() => onSetFeedback(msg.id, msg.feedback === 'dislike' ? null : 'dislike')}
                      className={`inline-flex items-center justify-center p-2 rounded-[8px] border bg-[#191d2b] cursor-pointer transition-colors ${
                        msg.feedback === 'dislike'
                          ? 'border-[#f43f5e] text-[#f43f5e]'
                          : 'border-[#2e364f] text-[#c7bfa8] hover:border-[#f43f5e] hover:text-[#f0e7d5]'
                      }`}
                      title={t.dislike}
                    >
                      <ThumbsDown className="w-3.5 h-3.5" />
                    </button>

                    <button
                      type="button"
                      onClick={() => onToggleBookmark(msg.id)}
                      className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-[8px] border bg-[#191d2b] text-[12px] font-medium cursor-pointer transition-colors ${
                        msg.is_bookmarked
                          ? 'border-[#e09f3e] text-[#e09f3e]'
                          : 'border-[#2e364f] text-[#c7bfa8] hover:border-[#e09f3e] hover:text-[#f0e7d5]'
                      }`}
                    >
                      <Bookmark className={`w-3.5 h-3.5 ${msg.is_bookmarked ? 'fill-current' : ''}`} />
                      <span>{msg.is_bookmarked ? t.bookmarked : t.bookmark}</span>
                    </button>
                  </div>
                </div>

                {/* Source Reference Cards */}
                {msg.references && msg.references.length > 0 && (
                  <div className="space-y-2">
                    <div className="text-[12px] font-medium text-[#c7bfa8] flex items-center justify-between">
                      <span>{t.referencesTitle} ({msg.references.length})</span>
                      <span className="text-[11px] text-[#8d95ab]">{t.clickRefHint}</span>
                    </div>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                      {msg.references.map((ref, rIdx) => (
                        <button
                          key={ref.id || rIdx}
                          type="button"
                          onClick={() => {
                            setActiveRef(ref);
                            onFocusReferenceNode(ref.node_id, msg.graph_snapshot, msg.references);
                          }}
                          className="text-left p-3.5 rounded-[10px] border border-[#2e364f] bg-[#191d2b] hover:border-[#2ec4b6] transition-colors cursor-pointer"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="px-2 py-0.5 rounded-[6px] text-[11px] font-medium bg-[#0d1018] text-[#e09f3e] border border-[#2e364f]">
                              {ref.node_label}
                            </span>
                            {ref.score !== null && ref.score !== undefined && (
                              <span className="text-[11px] font-mono tabular-nums text-[#2ec4b6]">
                                {Number(ref.score).toFixed(2)}
                              </span>
                            )}
                          </div>
                          <div className="mt-1.5 font-medium text-[14px] text-[#f0e7d5] truncate">
                            {ref.source_name}
                          </div>
                          <div className="mt-0.5 text-[12px] text-[#c7bfa8] line-clamp-2">
                            {ref.relevant_info}
                          </div>
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                {/* Follow-up Question Chips */}
                {msg.follow_ups && msg.follow_ups.length > 0 && (
                  <div className="space-y-1.5 pt-1">
                    <div className="text-[12px] font-medium text-[#8d95ab]">{t.followUpsTitle}</div>
                    <div className="flex flex-wrap gap-2">
                      {msg.follow_ups.map((fq, fIdx) => (
                        <button
                          key={fIdx}
                          type="button"
                          disabled={isStreaming}
                          onClick={() => onSendMessage(fq)}
                          className="px-3.5 py-1.5 rounded-[8px] border border-[#2e364f] bg-[#191d2b] hover:border-[#e09f3e] text-[13px] text-[#f0e7d5] cursor-pointer transition-colors disabled:opacity-50"
                        >
                          {fq}
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            );
          })}

          {isStreaming && (
            <div className="space-y-3">
              <PipelineTrace trace={streamingTrace} isStreaming={true} t={t} />
              <div className="codex-tablet p-5 md:p-6">
                {streamingContent ? (
                  <MarkdownContent content={streamingContent} />
                ) : (
                  <div className="flex items-center gap-2.5 text-[14px] text-[#c7bfa8]">
                    <span className="w-2.5 h-2.5 rounded-full bg-[#2ec4b6] animate-pulse" />
                    <span>{t.aiTyping}</span>
                  </div>
                )}
              </div>
            </div>
          )}

          <div ref={endRef} />
        </div>
      </div>

      {/* Composer */}
      <div className="px-4 md:px-8 py-4 border-t border-[#2e364f] bg-[#191d2b]">
        <div className="max-w-[780px] mx-auto">
          <div className="rounded-[12px] border border-[#2e364f] bg-[#0d1018] p-2 flex items-end gap-2 focus-within:border-[#2ec4b6] transition-colors">
            <textarea
              ref={textareaRef}
              rows={1}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder={t.inputPlaceholder}
              className="flex-1 resize-none bg-transparent px-3 py-2 text-[15px] text-[#f0e7d5] placeholder:text-[#8d95ab] focus:outline-none max-h-40"
            />
            <button
              type="button"
              onClick={handleSend}
              disabled={!input.trim() || isStreaming}
              className="w-10 h-10 rounded-[10px] bg-[#e09f3e] hover:bg-[#f0b354] text-[#12151f] flex items-center justify-center shrink-0 disabled:opacity-40 cursor-pointer transition-colors"
              title={t.send}
            >
              <ArrowUp className="w-5 h-5" />
            </button>
          </div>
        </div>
      </div>

      {/* Reference Detail Modal */}
      {activeRef && (
        <div className="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4">
          <div className="codex-panel max-w-lg w-full p-6 space-y-4">
            <div className="flex items-start justify-between gap-2">
              <div>
                <span className="px-2.5 py-0.5 rounded-[6px] text-[11px] font-medium bg-[#0d1018] text-[#e09f3e] border border-[#2e364f]">
                  {activeRef.node_label}
                </span>
                <h3 className="font-codex text-[24px] text-[#f0e7d5] mt-2">
                  {activeRef.source_name}
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setActiveRef(null)}
                className="p-2 rounded-[8px] hover:bg-[#202638] text-[#c7bfa8] cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="text-[13px] text-[#8d95ab]">
              Node ID: <code className="text-[12px] text-[#2ec4b6]">{activeRef.node_id}</code>
            </div>
            <div className="text-[14px] text-[#c7bfa8]">
              <strong className="text-[#f0e7d5]">Relation:</strong> {activeRef.relation_to_question}
            </div>
            <div className="p-4 rounded-[10px] bg-[#0d1018] border border-[#2e364f] text-[14px] text-[#f0e7d5] whitespace-pre-wrap">
              {activeRef.relevant_info}
            </div>
            <div className="flex justify-end gap-2.5">
              <button
                type="button"
                onClick={() => {
                  const ref = activeRef;
                  setActiveRef(null);
                  const prompt = (t.askEntityPrompt || 'Explain {name} ({label}) in Deltarune.')
                    .replace('{name}', ref.source_name)
                    .replace('{label}', ref.node_label);
                  onSendMessage(prompt);
                }}
                className="btn-codex-ghost py-2 px-4 text-[13px] cursor-pointer"
              >
                {t.kgAskAboutNode}
              </button>
              <button type="button" onClick={() => setActiveRef(null)} className="btn-gold-primary py-2 px-5 cursor-pointer">
                OK
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
