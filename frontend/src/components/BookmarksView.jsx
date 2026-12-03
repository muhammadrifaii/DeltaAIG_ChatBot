import React from 'react';
import { Bookmark, ExternalLink } from 'lucide-react';
import { MarkdownContent } from '../utils/markdown';

export function BookmarksView({ t, bookmarks, onOpenSession, onRemoveBookmark }) {
  return (
    <div className="flex-1 min-h-0 scroll-area bg-[#12151f] p-6 md:p-10">
      <div className="max-w-[920px] mx-auto space-y-6">
        <h1 className="font-codex text-[32px] md:text-[40px] leading-[1.1] tracking-[-0.02em] text-[#f0e7d5]">
          {t.bookmarksTitle}
        </h1>

        {bookmarks.length === 0 ? (
          <div className="codex-panel p-8 text-center text-[#8d95ab]">{t.bookmarksEmpty}</div>
        ) : (
          <div className="space-y-4">
            {bookmarks.map((bm) => (
              <div key={bm.id} className="codex-tablet p-6 space-y-3">
                <div className="flex items-center justify-between gap-3 border-b border-[#2e364f] pb-3">
                  <div>
                    <div className="text-[14px] font-semibold text-[#f0e7d5]">{bm.session_title}</div>
                    <div className="text-[12px] text-[#8d95ab] tabular-nums">
                      {new Date(bm.created_at).toLocaleString()}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => onOpenSession(bm.session_id)}
                      className="btn-codex-ghost py-1.5 px-3 text-[12px] cursor-pointer"
                    >
                      <ExternalLink className="w-3.5 h-3.5" />
                      <span>Open</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => onRemoveBookmark(bm.id)}
                      className="p-2 rounded-[8px] hover:bg-[#191d2b] text-[#e09f3e] cursor-pointer"
                      title={t.bookmark}
                    >
                      <Bookmark className="w-4 h-4 fill-current" />
                    </button>
                  </div>
                </div>
                <MarkdownContent content={bm.content} />
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
