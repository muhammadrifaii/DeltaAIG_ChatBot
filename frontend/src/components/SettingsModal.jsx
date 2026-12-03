import React, { useEffect, useState } from 'react';
import { X } from 'lucide-react';

export function SettingsModal({ t, open, onClose, profile, onSave }) {
  const [displayName, setDisplayName] = useState(profile?.display_name || 'Player / Researcher');
  const [lang, setLang] = useState(profile?.preferred_lang || 'id');

  useEffect(() => {
    if (open) {
      setDisplayName(profile?.display_name || 'Player / Researcher');
      setLang(profile?.preferred_lang || 'id');
    }
  }, [open, profile]);

  if (!open) return null;

  const handleSubmit = (e) => {
    e.preventDefault();
    onSave({ display_name: displayName, preferred_lang: lang, theme_mode: 'dark' });
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4">
      <form onSubmit={handleSubmit} className="codex-panel max-w-md w-full p-6 space-y-5">
        <div className="flex items-center justify-between">
          <h2 className="font-codex text-[24px] leading-[1.2] text-[#f0e7d5]">
            {t.settingsTitle}
          </h2>
          <button type="button" onClick={onClose} className="p-2 rounded-[8px] hover:bg-[#202638] text-[#c7bfa8] cursor-pointer">
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="space-y-1.5">
          <label className="text-[13px] font-medium text-[#c7bfa8]">{t.settingsProfileName}</label>
          <input
            type="text"
            value={displayName}
            onChange={(e) => setDisplayName(e.target.value)}
            className="w-full px-3.5 py-2.5 rounded-[10px] border border-[#2e364f] bg-[#0d1018] text-[14px] text-[#f0e7d5] focus:outline-none focus:border-[#2ec4b6]"
          />
        </div>

        <div className="space-y-1.5">
          <label className="text-[13px] font-medium text-[#c7bfa8]">{t.settingsLang}</label>
          <div className="grid grid-cols-2 gap-2.5">
            <button
              type="button"
              onClick={() => setLang('id')}
              className={`py-2.5 px-3 rounded-[10px] text-[14px] font-medium border cursor-pointer transition-colors ${
                lang === 'id'
                  ? 'bg-[#e09f3e] text-[#12151f] border-[#e09f3e]'
                  : 'bg-[#0d1018] border-[#2e364f] text-[#c7bfa8] hover:text-[#f0e7d5]'
              }`}
            >
              Bahasa Indonesia
            </button>
            <button
              type="button"
              onClick={() => setLang('en')}
              className={`py-2.5 px-3 rounded-[10px] text-[14px] font-medium border cursor-pointer transition-colors ${
                lang === 'en'
                  ? 'bg-[#e09f3e] text-[#12151f] border-[#e09f3e]'
                  : 'bg-[#0d1018] border-[#2e364f] text-[#c7bfa8] hover:text-[#f0e7d5]'
              }`}
            >
              English
            </button>
          </div>
        </div>

        <div className="flex justify-end gap-2.5 pt-2">
          <button type="button" onClick={onClose} className="btn-codex-ghost cursor-pointer">
            {t.cancel}
          </button>
          <button type="submit" className="btn-gold-primary cursor-pointer">
            {t.save}
          </button>
        </div>
      </form>
    </div>
  );
}
