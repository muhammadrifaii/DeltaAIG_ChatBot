import React, { useState } from 'react';
import { ArrowRight, Database, Globe, Search } from 'lucide-react';

const IMAGES = {
  logo: 'https://deltarune.com/assets/images/logo.png',
  keyArt: 'https://deltarune.com/assets/images/key-art.png',
  ch5Thumb: 'https://deltarune.com/assets/images/ch5-thumb.png',
  heroScreen: 'https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/1671210/ss_3fb0a253a8fa2f08a49f982d8c1e93c283e27f6d.1920x1080.jpg?t=1782314340',
  ss1: 'https://deltarune.com/assets/images/ss-1-en.png',
  ss2: 'https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/1671210/ss_0d6b9f18eb6af166ae23a2c6b3148865eedb362d.1920x1080.jpg?t=1782314340',
  ss3: 'https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/1671210/ss_373f7aa9cd0f38423fadc4de77dece8e488bb7b1.1920x1080.jpg?t=1782314340',
};

const CHAPTER_CODEX = [
  {
    id: 'ch1',
    roman: 'I',
    title: 'Chapter 1 · Card Kingdom',
    antagonist: 'King',
    secret: 'Jevil (Devilsknife / Jevilstail)',
    summaryId: 'Kris dan Susie jatuh ke Dark World di lemari sekolah, bertemu Ralsei, dan menumbangkan King bersama Lancer untuk menyegel Dark Fountain pertama.',
    summaryEn: 'Kris and Susie fall into the school closet Dark World, meet Ralsei, and overthrow King with Lancer to seal the first Dark Fountain.',
    promptId: 'Bagaimana cara mengalahkan Jevil di Chapter 1 dan apa hadiahnya?',
    promptEn: 'How do I defeat Jevil in Chapter 1 and what are his rewards?',
  },
  {
    id: 'ch2',
    roman: 'II',
    title: 'Chapter 2 · Cyber World',
    antagonist: 'Queen',
    secret: 'Spamton NEO (Weird & Normal)',
    summaryId: 'Kris dan Susie memasuki Cyber World di ruang komputer perpustakaan bersama Noelle dan Berdly untuk menghentikan perluasan Dark Fountain.',
    summaryEn: 'Kris and Susie enter Cyber World inside the library computer lab with Noelle and Berdly to stop Queen from expanding Dark Fountains.',
    promptId: 'Apa syarat memicu Weird Route di Chapter 2 dan efeknya?',
    promptEn: 'What triggers the Weird Route in Chapter 2 and what are its consequences?',
  },
  {
    id: 'ch3',
    roman: 'III',
    title: 'Chapter 3 · TV World',
    antagonist: 'Tenna / Roaring Knight',
    secret: 'Sword Route & Mantle',
    summaryId: 'Petualangan bertema siaran televisi larut malam bersama Tenna dengan tantangan panggung, minigame, serta jalur rahasia Sword Route.',
    summaryEn: 'A late-night television broadcast adventure featuring Tenna, stage challenges, minigames, and the hidden Sword Route.',
    promptId: 'Jelaskan tahapan Sword Route dan item penting di Chapter 3.',
    promptEn: 'Explain the Sword Route stages and key items in Chapter 3.',
  },
  {
    id: 'ch4',
    roman: 'IV',
    title: 'Chapter 4 · Prophecy',
    antagonist: 'Roaring Knight / Titan',
    secret: 'Sanctuary & Hammer of Justice',
    summaryId: 'Bab yang mengupas misteri Prophecy, sanctuary di gereja Hometown, serta konfrontasi mendalam terhadap ancaman The Roaring.',
    summaryEn: 'Reveals deeper Prophecy lore, the Hometown church sanctuary, and a direct confrontation with the looming Roaring threat.',
    promptId: 'Apa saja catatan Prophecy yang terungkap di Chapter 4?',
    promptEn: 'What Prophecy lore entries are revealed in Chapter 4?',
  },
  {
    id: 'ch5',
    roman: 'V',
    title: 'Chapter 5 · Festival Day',
    antagonist: 'Flower Kingdom / Asgore Arc',
    secret: 'Festival & Cliffs (Flower Kingdom)',
    summaryId: 'Bab kelima dalam basis data DeltaAIG yang memetakan perayaan Hometown Festival, wilayah Flower Kingdom, serta kelanjutan alur cerita.',
    summaryEn: 'The fifth chapter in the DeltaAIG graph mapping the Hometown Festival, Flower Kingdom region, and continuing storylines.',
    promptId: 'Jelaskan lokasi Cliffs di Deltarune beserta perbedaannya antar region.',
    promptEn: 'Explain the Cliffs locations in Deltarune and how they differ by region.',
  },
];

const VERIFIED_LEDGER = [
  { from: 'Kris (Hero)', rel: 'CAN_CAST', to: 'Dual Heal · Red Buster' },
  { from: 'Noelle (Hero:NPC)', rel: 'USES_SPELL', to: 'IceShock · SnowGrave' },
  { from: 'Jevil (Boss)', rel: 'DROPS', to: 'Devilsknife · Jevilstail' },
  { from: 'Weird Route (Route)', rel: 'CHANGES_FINAL_BOSS_TO', to: 'Spamton NEO' },
];

export function LandingPage({ t, lang, setLang, dbStatus, onStartChat, onOpenDb, onSelectSample }) {
  const [heroQuery, setHeroQuery] = useState('');
  const [activeChapterId, setActiveChapterId] = useState('ch1');

  const nodeCount = dbStatus?.connected ? dbStatus.total_nodes : 584;
  const relCount = dbStatus?.connected ? dbStatus.total_relationships : 1912;
  const activeChapter = CHAPTER_CODEX.find((c) => c.id === activeChapterId) || CHAPTER_CODEX[0];

  const handleHeroSubmit = (e) => {
    e.preventDefault();
    const q = heroQuery.trim();
    if (!q) {
      onStartChat();
      return;
    }
    onSelectSample(q);
  };

  return (
    <div className="min-h-screen w-full bg-[#12151f] text-[#c7bfa8] flex flex-col">
      {/* Minimal Architectural Header */}
      <header className="sticky top-0 z-40 border-b border-[#2e364f] bg-[#12151f]/95 backdrop-blur-sm">
        <div className="max-w-[1220px] mx-auto px-4 sm:px-5 md:px-10 h-[68px] flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 min-w-0">
            <img src={IMAGES.logo} alt="Deltarune" className="h-5 sm:h-6 w-auto object-contain shrink-0" />
            <span className="hidden sm:inline font-codex text-[21px] text-[#f0e7d5] tracking-[-0.02em]">
              {t.appName}
            </span>
          </div>

          <nav className="hidden md:flex items-center gap-1">
            <button type="button" className="px-3.5 py-2 rounded-[8px] text-[14px] font-medium text-[#f0e7d5] bg-[#191d2b] border border-[#2e364f] cursor-pointer">
              {t.navHome}
            </button>
            <button
              type="button"
              onClick={onStartChat}
              className="px-3.5 py-2 rounded-[8px] text-[14px] font-medium text-[#c7bfa8] hover:text-[#f0e7d5] hover:bg-[#191d2b] cursor-pointer transition-colors"
            >
              {t.navChat}
            </button>
            <button
              type="button"
              onClick={onOpenDb}
              className="px-3.5 py-2 rounded-[8px] text-[14px] font-medium text-[#c7bfa8] hover:text-[#f0e7d5] hover:bg-[#191d2b] inline-flex items-center gap-2 cursor-pointer transition-colors"
            >
              <Database className="w-4 h-4 text-[#2ec4b6]" />
              <span>{t.navDatabase}</span>
              <span className={`w-2 h-2 rounded-full ${dbStatus?.connected ? 'bg-[#4ade80]' : 'bg-[#f59e0b]'}`} />
            </button>
          </nav>

          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={() => setLang(lang === 'id' ? 'en' : 'id')}
              className="btn-codex-ghost py-2 px-3 text-[13px] cursor-pointer"
              aria-label="Toggle Language"
            >
              <Globe className="w-3.5 h-3.5 text-[#2ec4b6]" />
              <span>{lang === 'id' ? 'ID' : 'EN'}</span>
            </button>
            <button
              type="button"
              onClick={onStartChat}
              className="btn-gold-primary cursor-pointer"
            >
              <span>{t.openChatbot}</span>
              <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      </header>

      {/* First Viewport: Asymmetric Two-Folio Codex Spread */}
      <section className="max-w-[1220px] w-full mx-auto px-5 md:px-10 pt-10 pb-14 md:pt-14 md:pb-20">
        <div className="grid grid-cols-1 lg:grid-cols-[1.08fr_0.92fr] gap-10 lg:gap-12 items-start">
          {/* Left Folio: Display Thesis + Immediate Live Working Query Form */}
          <div className="space-y-6">
            <h1 className="font-codex text-[40px] sm:text-[50px] lg:text-[56px] leading-[1.05] tracking-[-0.025em] text-[#f0e7d5]">
              {t.heroTitle}
            </h1>

            <p className="text-[16px] leading-[1.6] text-[#c7bfa8] max-w-[56ch]">
              {t.heroSub}
            </p>

            {/* Immediate Working Mechanism: Live Neo4j Query Input right in Viewport 1 */}
            <form onSubmit={handleHeroSubmit} className="codex-panel p-2 flex flex-col sm:flex-row items-stretch sm:items-center gap-2">
              <div className="flex-1 flex items-center gap-2.5 px-3 py-2 bg-[#0d1018] rounded-[8px] border border-[#2e364f] focus-within:border-[#2ec4b6]">
                <Search className="w-4 h-4 text-[#8d95ab] shrink-0" />
                <input
                  type="text"
                  value={heroQuery}
                  onChange={(e) => setHeroQuery(e.target.value)}
                  placeholder={lang === 'id' ? 'Tanya bos, puzzle, atau lore...' : 'Ask about bosses, puzzles, or lore...'}
                  className="w-full bg-transparent text-[15px] text-[#f0e7d5] placeholder:text-[#8d95ab] focus:outline-none"
                />
              </div>
              <button type="submit" className="btn-gold-primary py-3 px-5 cursor-pointer shrink-0">
                <span>{t.startChatCta}</span>
                <ArrowRight className="w-4 h-4" />
              </button>
            </form>

            {/* Quick Verified Sample Prompts */}
            <div className="space-y-2.5 pt-1">
              <div className="flex flex-wrap gap-2">
                {t.sampleQuestions.map((q, idx) => (
                  <button
                    key={idx}
                    type="button"
                    onClick={() => onSelectSample(q)}
                    className="px-3.5 py-1.5 rounded-[8px] border border-[#2e364f] bg-[#191d2b] hover:border-[#e09f3e] hover:text-[#f0e7d5] text-[13px] text-[#c7bfa8] transition-colors cursor-pointer text-left"
                  >
                    {q}
                  </button>
                ))}
              </div>

              <div className="pt-2 flex flex-wrap items-center gap-3">
                <button
                  type="button"
                  onClick={onOpenDb}
                  className="btn-codex-ghost cursor-pointer"
                >
                  <Database className="w-4 h-4 text-[#2ec4b6]" />
                  <span>{t.viewDbCta}</span>
                  <span className="font-mono text-[12px] text-[#2ec4b6] tabular-nums">
                    {nodeCount} / {relCount.toLocaleString()}
                  </span>
                </button>
              </div>
            </div>
          </div>

          {/* Right Folio: Framed Official Game Plate + Live Neo4j Relationship Ledger */}
          <div className="codex-panel overflow-hidden">
            <div className="relative bg-[#0d1018]">
              <img
                src={IMAGES.heroScreen}
                alt="Deltarune Official Scene"
                className="w-full aspect-video object-cover"
              />
              <div className="px-4 py-2.5 border-t border-[#2e364f] bg-[#191d2b] flex items-center justify-between text-[12px] tabular-nums">
                <span className="font-mono text-[#2ec4b6]">
                  bolt://localhost:7687 · {dbStatus?.database || 'neo4j'}
                </span>
                <span className={dbStatus?.connected ? 'text-[#4ade80] font-medium' : 'text-[#f59e0b] font-medium'}>
                  {dbStatus?.connected ? t.dbConnected : t.dbDisconnected}
                </span>
              </div>
            </div>

            <div className="p-4 sm:p-5 space-y-2.5">
              <div className="flex items-center justify-between text-[12px] text-[#8d95ab] pb-1 border-b border-[#2e364f]">
                <span>{lang === 'id' ? 'Contoh Relasi Graf Terverifikasi' : 'Verified Graph Relationship Ledger'}</span>
                <span className="font-mono tabular-nums text-[#f0e7d5]">{nodeCount} nodes · {relCount.toLocaleString()} rels</span>
              </div>
              <div className="divide-y divide-[#2e364f]/70 font-mono text-[12px]">
                {VERIFIED_LEDGER.map((row, idx) => (
                  <div key={idx} className="py-2 flex items-center justify-between gap-2 flex-wrap">
                    <span className="text-[#f0e7d5]">{row.from}</span>
                    <span className="px-2 py-0.5 rounded-[6px] bg-[#0d1018] border border-[#2e364f] text-[#2ec4b6]">
                      [:{row.rel}]
                    </span>
                    <span className="text-[#e09f3e]">{row.to}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Band 2: Interactive Chapter Codex I-V Index */}
      <section className="w-full bg-[#191d2b] border-y border-[#2e364f] py-16 md:py-20">
        <div className="max-w-[1220px] mx-auto px-5 md:px-10 space-y-8">
          <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-4 lg:gap-10">
            <h2 className="font-codex text-[32px] md:text-[40px] leading-[1.12] tracking-[-0.02em] text-[#f0e7d5]">
              {lang === 'id' ? 'Cakupan Basis Pengetahuan Chapter 1–5' : 'Chapter 1–5 Codex Coverage'}
            </h2>
            <p className="text-[14px] text-[#8d95ab] max-w-[44ch] shrink-0">
              {lang === 'id'
                ? 'Pilih salah satu babak untuk memeriksa antagonis utama, rahasia rute, serta langsung menanyakan detailnya ke Neo4j.'
                : 'Select any chapter folio to inspect its main antagonist, secret route, and launch a live Neo4j query.'}
            </p>
          </div>

          {/* 5-Chapter Tab Bar */}
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
            {CHAPTER_CODEX.map((ch) => {
              const active = ch.id === activeChapterId;
              return (
                <button
                  key={ch.id}
                  type="button"
                  onClick={() => setActiveChapterId(ch.id)}
                  className={`px-3.5 py-3 rounded-[10px] border text-left transition-colors cursor-pointer ${
                    active
                      ? 'bg-[#202638] border-[#e09f3e] text-[#f0e7d5]'
                      : 'bg-[#12151f] border-[#2e364f] text-[#8d95ab] hover:border-[#434e70] hover:text-[#f0e7d5]'
                  }`}
                >
                  <div className="font-mono text-[11px] text-[#e09f3e]">ACT {ch.roman}</div>
                  <div className="text-[13px] font-medium mt-0.5 truncate">{ch.title.split('·')[1]?.trim()}</div>
                </button>
              );
            })}
          </div>

          {/* Active Chapter Detail Plate */}
          <div className="codex-tablet p-6 md:p-8 grid grid-cols-1 lg:grid-cols-[1.2fr_0.8fr] gap-8 items-center">
            <div className="space-y-4">
              <h3 className="font-codex text-[26px] md:text-[30px] text-[#f0e7d5]">
                {activeChapter.title}
              </h3>
              <p className="text-[16px] leading-[1.6] text-[#c7bfa8] max-w-[62ch]">
                {lang === 'id' ? activeChapter.summaryId : activeChapter.summaryEn}
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 divide-y sm:divide-y-0 sm:divide-x divide-[#2e364f] border-y border-[#2e364f] text-[13px]">
                <div className="py-3 sm:pr-4">
                  <div className="text-[#8d95ab]">Main Antagonist</div>
                  <div className="text-[#f0e7d5] font-medium mt-0.5">{activeChapter.antagonist}</div>
                </div>
                <div className="py-3 sm:pl-4">
                  <div className="text-[#8d95ab]">Secret / Key Route</div>
                  <div className="text-[#2ec4b6] font-medium mt-0.5">{activeChapter.secret}</div>
                </div>
              </div>
              <div className="pt-2">
                <button
                  type="button"
                  onClick={() => onSelectSample(lang === 'id' ? activeChapter.promptId : activeChapter.promptEn)}
                  className="btn-gold-primary cursor-pointer"
                >
                  <span>{lang === 'id' ? 'Tanyakan Babak Ini' : 'Query This Chapter'}</span>
                  <ArrowRight className="w-4 h-4" />
                </button>
              </div>
            </div>

            <div className="flex items-center justify-center bg-[#0d1018] rounded-[10px] border border-[#2e364f] p-5">
              <img
                src={activeChapter.id === 'ch5' ? IMAGES.ch5Thumb : IMAGES.keyArt}
                alt={activeChapter.title}
                className="max-h-[210px] w-auto object-contain rounded-[8px]"
              />
            </div>
          </div>
        </div>
      </section>

      {/* Band 3: Three Asymmetric Codex Feature Plates */}
      <section className="w-full bg-[#12151f] py-16 md:py-24">
        <div className="max-w-[1220px] mx-auto px-5 md:px-10 space-y-16">
          <h2 className="font-codex text-[32px] md:text-[40px] leading-[1.12] tracking-[-0.02em] text-[#f0e7d5]">
            {t.triptychHeading}
          </h2>

          <div className="divide-y divide-[#2e364f] border-y border-[#2e364f]">
            {/* Row 1 */}
            <div className="py-10 grid grid-cols-1 md:grid-cols-[0.95fr_1.05fr] gap-8 items-center">
              <div className="rounded-[10px] overflow-hidden border border-[#2e364f] bg-[#0d1018]">
                <img src={IMAGES.ss1} alt="Deltarune Gameplay & Puzzles" className="w-full aspect-video object-cover" />
              </div>
              <div className="space-y-3">
                <h3 className="font-codex text-[26px] text-[#f0e7d5]">{t.triptych1Title}</h3>
                <p className="text-[16px] leading-[1.6] text-[#c7bfa8] max-w-[60ch]">{t.triptych1Desc}</p>
              </div>
            </div>

            {/* Row 2 */}
            <div className="py-10 grid grid-cols-1 md:grid-cols-[1.05fr_0.95fr] gap-8 items-center">
              <div className="space-y-3 order-2 md:order-1">
                <h3 className="font-codex text-[26px] text-[#f0e7d5]">{t.triptych2Title}</h3>
                <p className="text-[16px] leading-[1.6] text-[#c7bfa8] max-w-[60ch]">{t.triptych2Desc}</p>
                <div className="pt-2 flex flex-wrap gap-2 font-mono text-[12px]">
                  <span className="px-2.5 py-1 rounded-[6px] bg-[#191d2b] border border-[#2e364f] text-[#2ec4b6]">SSE 7-Stage Trace</span>
                  <span className="px-2.5 py-1 rounded-[6px] bg-[#191d2b] border border-[#2e364f] text-[#e09f3e]">MiniLM + Cypher</span>
                </div>
              </div>
              <div className="rounded-[10px] overflow-hidden border border-[#2e364f] bg-[#0d1018] order-1 md:order-2">
                <img src={IMAGES.ss2} alt="Deltarune Seam Shop & RAG Pipeline Trace" className="w-full aspect-video object-contain bg-[#0d1018]" />
              </div>
            </div>

            {/* Row 3 */}
            <div className="py-10 grid grid-cols-1 md:grid-cols-[0.95fr_1.05fr] gap-8 items-center">
              <div className="rounded-[10px] overflow-hidden border border-[#2e364f] bg-[#0d1018]">
                <img src={IMAGES.ss3} alt="Deltarune Cyber City & Knowledge Graph" className="w-full aspect-video object-contain bg-[#0d1018]" />
              </div>
              <div className="space-y-3">
                <h3 className="font-codex text-[26px] text-[#f0e7d5]">{t.triptych3Title}</h3>
                <p className="text-[16px] leading-[1.6] text-[#c7bfa8] max-w-[60ch]">{t.triptych3Desc}</p>
                <div className="pt-2">
                  <button type="button" onClick={onStartChat} className="btn-gold-primary cursor-pointer">
                    <span>{t.openChatbot}</span>
                    <ArrowRight className="w-4 h-4" />
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Colophon Footer */}
      <footer className="w-full bg-[#151926] border-t border-[#2e364f] py-14 px-5 md:px-10 mt-auto">
        <div className="max-w-[1220px] mx-auto grid grid-cols-1 md:grid-cols-4 gap-8 text-[14px]">
          <div className="md:col-span-2 space-y-3">
            <div className="flex items-center gap-3">
              <img src={IMAGES.logo} alt="Deltarune" className="h-5 w-auto" />
              <span className="font-codex text-[20px] text-[#f0e7d5]">{t.appName}</span>
            </div>
            <p className="text-[#8d95ab] max-w-[46ch] leading-[1.6]">{t.footerTagline}</p>
          </div>

          <div>
            <div className="text-[#f0e7d5] font-medium mb-3">{t.footerColNav}</div>
            <ul className="space-y-2 text-[#c7bfa8]">
              <li><button type="button" onClick={onStartChat} className="hover:text-[#e09f3e] cursor-pointer">{t.navChat}</button></li>
              <li><button type="button" onClick={onOpenDb} className="hover:text-[#e09f3e] cursor-pointer">{t.navDatabase}</button></li>
            </ul>
          </div>

          <div>
            <div className="text-[#f0e7d5] font-medium mb-3">{t.footerColTech}</div>
            <ul className="space-y-2 text-[#8d95ab] tabular-nums">
              <li>Neo4j Desktop + Neovis.js ({nodeCount} Nodes)</li>
              <li>FastAPI SSE + Groq LLM</li>
              <li>all-MiniLM-L6-v2 + SQLite</li>
            </ul>
          </div>
        </div>
      </footer>
    </div>
  );
}
