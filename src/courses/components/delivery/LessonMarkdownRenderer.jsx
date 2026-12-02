import React, { useState } from 'react';
import { FaCopy, FaCheck } from 'react-icons/fa';
import DiagramViewer, { MermaidDiagram } from './DiagramEngine';
import { ProblemImage } from '../../../components/common/ProblemMarkdownRenderer';

/**
 * YouTubeBlock:
 * Responsive embedded video player for lecture breakdowns.
 */
const YouTubeBlock = ({ videoId }) => {
  const cleanId = (videoId || '')
    .replace(/^https?:\/\/(?:www\.)?(?:youtube\.com\/(?:watch\?v=|embed\/)|youtu\.be\/)/, '')
    .split('&')[0]
    .split('?')[0]
    .trim();

  if (!cleanId) return null;

  return (
    <div className="lesson-youtube-container my-6 rounded-2xl overflow-hidden border border-gray-800 bg-[#0f172a] shadow-xl">
      <div className="flex items-center justify-between px-4 py-3 bg-[#1e293b]/80 border-b border-gray-800 text-xs text-gray-300 font-mono">
        <span className="flex items-center gap-2 font-semibold text-emerald-400">
          <span className="w-2 h-2 rounded-full bg-red-500 animate-pulse"></span>
          VISUAL ALGORITHM VIDEO LECTURE
        </span>
        <a 
          href={`https://www.youtube.com/watch?v=${cleanId}`} 
          target="_blank" 
          rel="noopener noreferrer"
          className="text-blue-400 hover:text-blue-300 flex items-center gap-1 transition-colors"
        >
          Watch on YouTube ↗
        </a>
      </div>
      <div className="relative w-full" style={{ paddingBottom: '56.25%', height: 0 }}>
        <iframe
          className="absolute top-0 left-0 w-full h-full border-0"
          src={`https://www.youtube-nocookie.com/embed/${cleanId}?rel=0&modestbranding=1`}
          title="Algorithm Lecture Walkthrough"
          allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
          allowFullScreen
        />
      </div>
    </div>
  );
};

/**
 * CodeBlockItem:
 * Self-contained fenced code block with syntax container, language pill, and copy button.
 */
const CodeBlockItem = ({ language, code }) => {
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    navigator.clipboard?.writeText(code);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const displayLang = (language || 'code').toUpperCase();

  return (
    <div className="fenced-code-container my-4 rounded-xl overflow-hidden border border-gray-800 bg-[#0b0f19] shadow-lg">
      <div className="fenced-code-header flex items-center justify-between px-4 py-2 bg-[#1e293b]/60 border-b border-gray-800/80 text-xs text-gray-400 font-mono">
        <span className="fenced-lang-tag text-emerald-400 font-semibold">{displayLang}</span>
        <button
          className={`fenced-copy-btn flex items-center gap-1.5 px-2.5 py-1 rounded text-xs transition-colors ${
            copied ? 'text-emerald-400 bg-emerald-500/10' : 'text-gray-400 hover:text-gray-200 hover:bg-white/5'
          }`}
          onClick={handleCopy}
          title="Copy code"
        >
          {copied ? <FaCheck /> : <FaCopy />}
          <span>{copied ? 'Copied!' : 'Copy'}</span>
        </button>
      </div>
      <pre className="fenced-code-pre p-4 text-xs font-mono text-gray-200 overflow-x-auto leading-relaxed">
        <code>{code}</code>
      </pre>
    </div>
  );
};

/**
 * LessonMarkdownRenderer:
 * Renders technical lesson markdown content with high visual polish, supporting:
 * - * item / - item: Bulleted list items (including indentation)
 * - 1. item: Numbered list items
 * - **text**: Bold text
 * - *text*: Italic text
 * - `text`: Inline code
 * - ```mermaid ... ```: SVG interactive state machine and architecture diagrams
 * - ```youtube ... ```: Responsive embedded YouTube video lectures
 * - ```diagram ... ```: INDEX 0 Visual Architecture, Pipeline, and Stack Diagrams
 * - ```lang ... ```: Fenced code block with language badge & copy button
 * - --- / ***: Horizontal divider
 * - # / ## / ###: Section headings
 */
const LessonMarkdownRenderer = ({ content }) => {
  if (!content || typeof content !== 'string') return null;

  // Render inline spans (bold, italic, inline code, links)
  const renderInline = (text) => {
    if (!text) return null;

    const elements = [];
    let remaining = text;
    let keyIdx = 0;

    while (remaining.length > 0) {
      // 1. Inline code: `code`
      const codeMatch = remaining.match(/^`([^`]+)`/);
      if (codeMatch) {
        elements.push(
          <code key={`code-${keyIdx++}`} className="lesson-inline-code">
            {codeMatch[1]}
          </code>
        );
        remaining = remaining.substring(codeMatch[0].length);
        continue;
      }

      // 2. Bold text: **text**
      const boldMatch = remaining.match(/^\*\*([^*]+)\*\*/);
      if (boldMatch) {
        elements.push(
          <strong key={`bold-${keyIdx++}`} className="lesson-strong-text">
            {boldMatch[1]}
          </strong>
        );
        remaining = remaining.substring(boldMatch[0].length);
        continue;
      }

      // 3. Italic text: *text* (single asterisk, not followed by asterisk)
      const italicMatch = remaining.match(/^\*([^*]+)\*/);
      if (italicMatch) {
        elements.push(
          <em key={`italic-${keyIdx++}`} className="lesson-italic-text">
            {italicMatch[1]}
          </em>
        );
        remaining = remaining.substring(italicMatch[0].length);
        continue;
      }

      // 4. Markdown images: ![alt](url)
      const imgMatch = remaining.match(/^!\[(.*?)\]\((.*?)\)/);
      if (imgMatch) {
        elements.push(
          <ProblemImage key={`img-${keyIdx++}`} src={imgMatch[2]} alt={imgMatch[1] || 'Lesson Illustration'} />
        );
        remaining = remaining.substring(imgMatch[0].length);
        continue;
      }

      // 5. Markdown links: [text](url)
      const linkMatch = remaining.match(/^\[(.*?)\]\((.*?)\)/);
      if (linkMatch) {
        elements.push(
          <a
            key={`link-${keyIdx++}`}
            href={linkMatch[2]}
            target="_blank"
            rel="noopener noreferrer"
            className="lesson-text-link"
          >
            {linkMatch[1]}
          </a>
        );
        remaining = remaining.substring(linkMatch[0].length);
        continue;
      }

      // 6. Simple mathematical exponents: x^2 or x^{n+1}
      const supBraceMatch = remaining.match(/^\^\{([^}]+)\}/);
      if (supBraceMatch) {
        elements.push(<sup key={`sup-${keyIdx++}`} className="lesson-sup">{supBraceMatch[1]}</sup>);
        remaining = remaining.substring(supBraceMatch[0].length);
        continue;
      }
      const supSimpleMatch = remaining.match(/^\^([0-9a-zA-Z]+)(?![0-9a-zA-Z]*\))/);
      if (supSimpleMatch) {
        elements.push(<sup key={`sup-${keyIdx++}`} className="lesson-sup">{supSimpleMatch[1]}</sup>);
        remaining = remaining.substring(supSimpleMatch[0].length);
        continue;
      }

      // 7. Plain text segment up to next markdown symbol
      const nextSpecial = remaining.search(/[`*\\[!^]/);
      if (nextSpecial === -1) {
        elements.push(remaining);
        break;
      } else if (nextSpecial === 0) {
        if (remaining.startsWith('\\')) {
          elements.push(<br key={`br-${keyIdx++}`} />);
          remaining = remaining.substring(1);
        } else {
          elements.push(remaining[0]);
          remaining = remaining.substring(1);
        }
      } else {
        elements.push(remaining.substring(0, nextSpecial));
        remaining = remaining.substring(nextSpecial);
      }
    }

    return elements;
  };

  // Block-level parsing
  // Split content by fenced code blocks (``` ... ```)
  const rawParts = content.split(/(```[\s\S]*?```)/g);

  return (
    <div className="lesson-markdown-body">
      {rawParts.map((part, partIdx) => {
        if (!part) return null;

        // Fenced code block
        if (part.startsWith('```') && part.endsWith('```')) {
          const inner = part.slice(3, -3);
          const firstNewline = inner.indexOf('\n');
          const lang = firstNewline !== -1 ? inner.slice(0, firstNewline).trim().toLowerCase() : '';
          const codeText = firstNewline !== -1 ? inner.slice(firstNewline + 1) : inner;

          if (lang === 'mermaid') {
            return (
              <MermaidDiagram
                key={`mermaid-block-${partIdx}`}
                code={codeText.trim()}
              />
            );
          }

          if (lang === 'youtube' || lang === 'video') {
            return (
              <YouTubeBlock
                key={`youtube-block-${partIdx}`}
                videoId={codeText.trim()}
              />
            );
          }

          if (lang === 'diagram' || lang === 'architecture' || lang === 'pipeline' || lang === 'stack') {
            try {
              const parsed = JSON.parse(codeText.trim());
              return (
                <DiagramViewer
                  key={`diagram-block-${partIdx}`}
                  diagram={parsed}
                />
              );
            } catch (_) {
              // If not valid JSON, treat as code block
            }
          }

          return (
            <CodeBlockItem
              key={`code-block-${partIdx}`}
              language={lang || 'code'}
              code={codeText.trim()}
            />
          );
        }

        // Non-code blocks: split by lines and group into headings, tables, blockquotes, lists, hr, and paragraphs
        const lines = part.split(/\r?\n/);
        const renderedBlocks = [];
        let currentListItems = [];
        let listType = null; // 'ul' | 'ol'
        let currentParagraph = [];
        let currentQuoteLines = [];

        const splitTableRow = (rowLine) => {
          const stripped = rowLine.trim().replace(/^\|/, '').replace(/\|$/, '');
          return stripped.split(/(?<!\\)\|/).map(c => c.replace(/\\\|/g, '|').trim());
        };

        const flushQuote = () => {
          const cleanLines = currentQuoteLines.filter(l => l.trim().length > 0);
          if (cleanLines.length > 0) {
            renderedBlocks.push(
              <blockquote key={`bq-${partIdx}-${renderedBlocks.length}`} className="lesson-blockquote">
                {cleanLines.map((ql, qIdx) => (
                  <p key={qIdx} className="lesson-blockquote-line">{renderInline(ql)}</p>
                ))}
              </blockquote>
            );
          }
          currentQuoteLines = [];
        };

        const flushList = () => {
          if (currentListItems.length > 0) {
            const listKey = `list-${partIdx}-${renderedBlocks.length}`;
            const ListTag = listType === 'ol' ? 'ol' : 'ul';
            const listCls = listType === 'ol' ? 'lesson-ordered-list' : 'lesson-bullet-list';
            renderedBlocks.push(
              <ListTag key={listKey} className={listCls}>
                {currentListItems.map((item, idx) => {
                  const text = typeof item === 'string' ? item : item.text;
                  const indent = typeof item === 'object' ? (item.indentLevel || 0) : 0;
                  const subCls = item.isSubBullet ? 'nested-sub-bullet' : (indent > 0 ? `nested-item nested-lvl-${Math.min(2, indent)}` : '');
                  return (
                    <li key={idx} className={subCls}>
                      {renderInline(text)}
                    </li>
                  );
                })}
              </ListTag>
            );
            currentListItems = [];
            listType = null;
          }
        };

        const flushParagraph = () => {
          if (currentParagraph.length > 0) {
            const paraText = currentParagraph.join(' ').trim();
            if (paraText) {
              renderedBlocks.push(
                <p key={`p-${partIdx}-${renderedBlocks.length}`} className="lesson-paragraph">
                  {renderInline(paraText)}
                </p>
              );
            }
            currentParagraph = [];
          }
        };

        for (let i = 0; i < lines.length; i++) {
          const line = lines[i];
          const trimmed = line.trim();

          // Empty line: flush active paragraph / list / quote
          if (!trimmed) {
            flushQuote();
            flushList();
            flushParagraph();
            continue;
          }

          // Blockquote lines: > text
          const quoteMatch = trimmed.match(/^>\s?(.*)$/);
          if (quoteMatch) {
            flushList();
            flushParagraph();
            currentQuoteLines.push(quoteMatch[1].trim());
            continue;
          }
          flushQuote();

          // Standalone Markdown image line: ![alt](url)
          const imgLineMatch = trimmed.match(/^!\[(.*?)\]\((.*?)\)$/);
          if (imgLineMatch) {
            flushList();
            flushParagraph();
            renderedBlocks.push(
              <div key={`img-blk-${partIdx}-${renderedBlocks.length}`} className="lesson-image-block">
                <ProblemImage src={imgLineMatch[2]} alt={imgLineMatch[1] || 'Diagram'} />
              </div>
            );
            continue;
          }

          // Markdown Table block: header row + separator row (| --- | --- |) + body rows
          if (
            trimmed.startsWith('|') &&
            i + 1 < lines.length &&
            /^\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)+\|?$/.test(lines[i + 1].trim())
          ) {
            flushList();
            flushParagraph();
            const headers = splitTableRow(trimmed);
            i += 2; // skip separator row
            const bodyRows = [];
            while (i < lines.length && lines[i].trim().startsWith('|')) {
              bodyRows.push(splitTableRow(lines[i]));
              i++;
            }
            i--; // step back so outer loop increments properly

            renderedBlocks.push(
              <div key={`tbl-${partIdx}-${renderedBlocks.length}`} className="lesson-table-wrapper">
                <table className="lesson-table">
                  <thead>
                    <tr>
                      {headers.map((h, hIdx) => (
                        <th key={hIdx}>{renderInline(h)}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {bodyRows.map((row, rIdx) => (
                      <tr key={rIdx}>
                        {headers.map((_, cIdx) => (
                          <td key={cIdx}>{renderInline(row[cIdx] || '')}</td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            );
            continue;
          }

          // Horizontal divider: --- or ***
          if (/^(-{3,}|\*{3,}|_{3,})$/.test(trimmed)) {
            flushList();
            flushParagraph();
            renderedBlocks.push(
              <hr key={`hr-${partIdx}-${renderedBlocks.length}`} className="lesson-divider" />
            );
            continue;
          }

          // Headings: #, ##, ###, ####
          const headingMatch = trimmed.match(/^(#{1,4})\s+(.+)$/);
          if (headingMatch) {
            flushList();
            flushParagraph();
            const level = headingMatch[1].length;
            const headingText = headingMatch[2];
            const hKey = `h-${partIdx}-${renderedBlocks.length}`;
            if (level === 1) {
              renderedBlocks.push(<h2 key={hKey} className="lesson-h1">{renderInline(headingText)}</h2>);
            } else if (level === 2) {
              renderedBlocks.push(<h3 key={hKey} className="lesson-h2">{renderInline(headingText)}</h3>);
            } else if (level === 3) {
              renderedBlocks.push(<h4 key={hKey} className="lesson-h3">{renderInline(headingText)}</h4>);
            } else {
              renderedBlocks.push(<h5 key={hKey} className="lesson-h4">{renderInline(headingText)}</h5>);
            }
            continue;
          }

          // Bullet list items: * item, - item (check indentation for nested)
          const bulletMatch = line.match(/^(\s*)([-*•])\s+(.+)$/);
          if (bulletMatch) {
            flushParagraph();
            const indentLevel = Math.floor(bulletMatch[1].length / 2);
            if (listType === 'ol' && indentLevel >= 1) {
              currentListItems.push({ text: bulletMatch[3], indentLevel, isSubBullet: true });
            } else {
              if (listType !== 'ul') {
                flushList();
                listType = 'ul';
              }
              currentListItems.push({ text: bulletMatch[3], indentLevel, isSubBullet: false });
            }
            continue;
          }

          // Numbered list items: 1. item
          const numMatch = line.match(/^(\s*)(\d+)\.\s+(.+)$/);
          if (numMatch) {
            flushParagraph();
            const indentLevel = Math.floor(numMatch[1].length / 2);
            if (listType !== 'ol') {
              flushList();
              listType = 'ol';
            }
            currentListItems.push({ text: numMatch[3], indentLevel, isSubBullet: false });
            continue;
          }

          // Regular paragraph line
          flushList();
          currentParagraph.push(trimmed);
        }

        flushQuote();
        flushList();
        flushParagraph();

        return (
          <div key={`frag-${partIdx}`} className="lesson-text-fragment">
            {renderedBlocks}
          </div>
        );
      })}
    </div>
  );
};

export default LessonMarkdownRenderer;
