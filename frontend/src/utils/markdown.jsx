import React from 'react';

function renderInlineSegment(text, keyPrefix = '') {
  const parts = [];
  const regex = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g;
  let last = 0;
  let match;
  let key = 0;

  while ((match = regex.exec(text)) !== null) {
    if (match.index > last) {
      parts.push(text.slice(last, match.index));
    }
    const token = match[0];
    if (token.startsWith('**') && token.endsWith('**')) {
      parts.push(
        <strong key={`${keyPrefix}b${key++}`} className="font-semibold text-[#f0e7d5]">
          {token.slice(2, -2)}
        </strong>
      );
    } else if (token.startsWith('`') && token.endsWith('`')) {
      parts.push(
        <code
          key={`${keyPrefix}c${key++}`}
          className="px-1.5 py-0.5 rounded-[6px] bg-[#0d1018] border border-[#2e364f] text-[#2ec4b6] text-[13px] font-mono"
        >
          {token.slice(1, -1)}
        </code>
      );
    } else if (token.startsWith('*') && token.endsWith('*')) {
      parts.push(
        <em key={`${keyPrefix}i${key++}`} className="text-[#f0e7d5]/90">
          {token.slice(1, -1)}
        </em>
      );
    }
    last = match.index + token.length;
  }
  if (last < text.length) {
    parts.push(text.slice(last));
  }
  return parts;
}

function renderInline(text) {
  const cleaned = String(text || '')
    .replace(/&lt;br\s*\/?&gt;/gi, '<br>')
    .replace(/<\/?(?:p|div)>/gi, '<br>');
  const segments = cleaned.split(/<br\s*\/?>/gi);
  if (segments.length === 1) {
    return renderInlineSegment(segments[0], 's0-');
  }
  const out = [];
  segments.forEach((seg, idx) => {
    const trimmedSeg = seg.trim();
    if (idx > 0) {
      out.push(<br key={`br-${idx}`} />);
    }
    if (trimmedSeg) {
      out.push(...renderInlineSegment(trimmedSeg, `s${idx}-`));
    }
  });
  return out;
}

export function MarkdownContent({ content }) {
  if (!content) return null;
  const lines = String(content).replace(/\r/g, '').split('\n');
  const elements = [];
  let i = 0;
  let key = 0;

  while (i < lines.length) {
    const line = lines[i];
    const trimmed = line.trim();

    if (!trimmed) {
      i++;
      continue;
    }

    if (trimmed.startsWith('```')) {
      const codeLines = [];
      i++;
      while (i < lines.length && !lines[i].trim().startsWith('```')) {
        codeLines.push(lines[i]);
        i++;
      }
      i++;
      elements.push(
        <pre key={key++} className="my-3 p-4 rounded-[10px] bg-[#0d1018] border border-[#2e364f] text-[#c7bfa8] text-[13px] overflow-x-auto font-mono">
          <code>{codeLines.join('\n')}</code>
        </pre>
      );
      continue;
    }

    if (trimmed.includes('|') && i + 1 < lines.length && /^\s*\|?[-:| ]{3,}\|?\s*$/.test(lines[i + 1])) {
      const parseCells = (s) => s.trim().replace(/^\||\|$/g, '').split('|').map((c) => c.trim());
      const headers = parseCells(lines[i]);
      i += 2;
      const rows = [];
      while (i < lines.length && lines[i].includes('|') && lines[i].trim()) {
        rows.push(parseCells(lines[i]));
        i++;
      }
      elements.push(
        <div key={key++} className="my-3 overflow-x-auto rounded-[10px] border border-[#2e364f]">
          <table className="w-full text-left text-[14px] border-collapse tabular-nums">
            <thead className="bg-[#191d2b]">
              <tr>
                {headers.map((h, idx) => (
                  <th key={idx} className="px-3.5 py-2.5 font-medium text-[#f0e7d5] border-b border-[#2e364f]">
                    {renderInline(h)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="bg-[#12151f]">
              {rows.map((r, rIdx) => (
                <tr key={rIdx} className="border-b border-[#2e364f]/60 last:border-none">
                  {r.map((c, cIdx) => (
                    <td key={cIdx} className="px-3.5 py-2 text-[#c7bfa8]">
                      {renderInline(c)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
      continue;
    }

    const hMatch = trimmed.match(/^(#{1,4})\s+(.*)$/);
    if (hMatch) {
      const level = hMatch[1].length;
      const text = hMatch[2];
      elements.push(
        level <= 2 ? (
          <h3 key={key++} className="font-codex text-[21px] leading-[1.25] text-[#f0e7d5] mt-4 mb-2">
            {renderInline(text)}
          </h3>
        ) : (
          <h4 key={key++} className="text-[16px] font-semibold text-[#f0e7d5] mt-3 mb-1.5">
            {renderInline(text)}
          </h4>
        )
      );
      i++;
      continue;
    }

    if (/^([-*]|\d+\.)\s+/.test(trimmed)) {
      const isOrdered = /^\d+\./.test(trimmed);
      const items = [];
      while (i < lines.length) {
        const cur = lines[i].trim();
        if (isOrdered && /^\d+\.\s+/.test(cur)) {
          items.push(cur.replace(/^\d+\.\s+/, ''));
          i++;
        } else if (!isOrdered && /^[-*]\s+/.test(cur)) {
          items.push(cur.replace(/^[-*]\s+/, ''));
          i++;
        } else {
          break;
        }
      }
      const ListTag = isOrdered ? 'ol' : 'ul';
      elements.push(
        <ListTag key={key++} className={`my-2 pl-5 space-y-1.5 text-[15px] leading-[1.6] text-[#c7bfa8] max-w-[68ch] ${isOrdered ? 'list-decimal' : 'list-disc'}`}>
          {items.map((item, idx) => (
            <li key={idx}>{renderInline(item)}</li>
          ))}
        </ListTag>
      );
      continue;
    }

    elements.push(
      <p key={key++} className="my-2 text-[15px] leading-[1.6] text-[#c7bfa8] max-w-[68ch]">
        {renderInline(trimmed)}
      </p>
    );
    i++;
  }

  return <div className="space-y-1">{elements}</div>;
}
