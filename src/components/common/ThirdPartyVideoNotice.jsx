import React from 'react';
import { FaInfoCircle, FaExternalLinkAlt } from 'react-icons/fa';

/**
 * Shared attribution & free-access notice rendered directly before embedded
 * third-party / YouTube videos across lectures and practice solutions.
 */
const ThirdPartyVideoNotice = ({
  watchUrl,
  compact = false,
  className = '',
}) => {
  return (
    <div
      role="note"
      aria-label="Third-party video attribution and free-access notice"
      className={className}
      style={{
        display: 'flex',
        flexWrap: 'wrap',
        alignItems: 'center',
        justifyContent: 'space-between',
        gap: '0.75rem',
        padding: compact ? '0.625rem 0.9rem' : '0.75rem 1rem',
        background: 'rgba(15, 23, 42, 0.92)',
        borderBottom: '1px solid rgba(148, 163, 184, 0.22)',
        borderRadius: compact ? '10px 10px 0 0' : '12px 12px 0 0',
        color: '#cbd5e1',
        fontSize: compact ? '0.78rem' : '0.82rem',
        lineHeight: 1.45,
      }}
    >
      <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.55rem', flex: '1 1 280px' }}>
        <FaInfoCircle
          aria-hidden="true"
          style={{ color: '#38bdf8', marginTop: '0.18rem', flexShrink: 0, fontSize: '0.95rem' }}
        />
        <span>
          <strong style={{ color: '#f8fafc', fontWeight: 600 }}>External Video Notice:</strong>{' '}
          SEED-IT does not own or claim any rights to third-party YouTube videos, and{' '}
          <strong style={{ color: '#34d399', fontWeight: 600 }}>does not charge any payment or fee</strong>{' '}
          for this content. Embedded lectures remain the property of their respective creators and are shared solely for free educational reference.
        </span>
      </div>

      {watchUrl && (
        <a
          href={watchUrl}
          target="_blank"
          rel="noopener noreferrer"
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: '0.35rem',
            padding: '0.35rem 0.65rem',
            borderRadius: '6px',
            background: 'rgba(56, 189, 248, 0.14)',
            border: '1px solid rgba(56, 189, 248, 0.3)',
            color: '#7dd3fc',
            fontSize: '0.76rem',
            fontWeight: 600,
            textDecoration: 'none',
            whiteSpace: 'nowrap',
          }}
        >
          <span>Watch on YouTube</span>
          <FaExternalLinkAlt aria-hidden="true" style={{ fontSize: '0.68rem' }} />
        </a>
      )}
    </div>
  );
};

export default ThirdPartyVideoNotice;
