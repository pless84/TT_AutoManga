import { useState, useMemo } from 'react';
import { FiRefreshCw, FiZap, FiTag } from 'react-icons/fi';
import { useProjectStore } from '../../store/projectStore';
import { useTranslation } from '../../hooks/useTranslation';
import { useAssetsTips } from '../../i18n/tips/assets';
import { useArchive } from './useArchive';
import { usePanelGeneration } from './usePanelGeneration';
import { ArchiveView } from './ArchiveView';
import { GeneratedView } from './GeneratedView';

export function AssetTab() {
  const tip = useAssetsTips();
  const { panels, settings, promptMode, setPromptMode, generatingPanels } = useProjectStore();
  const { t } = useTranslation();
  const [viewMode, setViewMode] = useState<'generated' | 'archive'>('generated');
  const archive = useArchive(viewMode, panels);
  const { currentFolder, selectedArchiveImage, setSelectedArchiveImage, archiveImage } = archive;
  const { panelStatuses, panelErrors, swarmUIConnected, handleUpload, handleGenerate, handleGenerateAll } =
    usePanelGeneration(viewMode, currentFolder);

  // Default placeholder ratio follows the configured SwarmUI output dimensions,
  // so an empty slot matches whatever the next "Generate" will produce.
  const defaultAspectRatio = useMemo(() => {
    const w = settings.swarmui.currentWidth;
    const h = settings.swarmui.currentHeight;
    return w && h ? `${w} / ${h}` : '2 / 3';
  }, [settings.swarmui.currentWidth, settings.swarmui.currentHeight]);

  return (
    <div className="asset-tab">
      <div className="asset-header flex items-center justify-between mb-lg">
        <div className="flex items-center gap-md">
          <div className="mode-toggle" data-tour="assets-mode">
            <button
              className={`mode-btn ${promptMode === 'turbo' ? 'active' : ''}`}
              onClick={() => setPromptMode('turbo')}
              data-tip={tip.natural}
            >
              <FiZap size={16} /> {t.prompt.turbo}
            </button>
            <button
              className={`mode-btn ${promptMode === 'tags' ? 'active' : ''}`}
              onClick={() => setPromptMode('tags')}
              data-tip={tip.tags}
            >
              <FiTag size={16} /> {t.prompt.sdxl}
            </button>
          </div>
          <div className="view-toggle" data-tour="assets-view" style={{ marginLeft: '16px', display: 'flex', gap: '4px', padding: '4px', background: 'var(--bg-tertiary)', borderRadius: '8px' }}>
            <button
              className={`view-btn ${viewMode === 'generated' ? 'active' : ''}`}
              onClick={() => setViewMode('generated')}
              data-tip={tip.viewGenerated}
              style={{ padding: '6px 12px', borderRadius: '6px', border: 'none', background: viewMode === 'generated' ? 'var(--accent-primary)' : 'transparent', color: viewMode === 'generated' ? 'var(--accent-contrast)' : 'var(--text-secondary)', cursor: 'pointer', fontSize: '13px' }}
            >
              Generated
            </button>
            <button
              className={`view-btn ${viewMode === 'archive' ? 'active' : ''}`}
              onClick={() => setViewMode('archive')}
              data-tip={tip.viewArchive}
              style={{ padding: '6px 12px', borderRadius: '6px', border: 'none', background: viewMode === 'archive' ? 'var(--accent-primary)' : 'transparent', color: viewMode === 'archive' ? 'var(--accent-contrast)' : 'var(--text-secondary)', cursor: 'pointer', fontSize: '13px' }}
            >
              Archive
            </button>
          </div>
        </div>
        <div className="flex items-center gap-md">
          {viewMode === 'generated' && panels.some(p => !p.image) && (
            <button
              className="btn btn-primary"
              onClick={handleGenerateAll}
              data-tour="assets-generate-all"
              data-tip={tip.generateAll}
              disabled={generatingPanels.length > 0}
              style={{ whiteSpace: 'nowrap' }}
            >
              {generatingPanels.length > 0 ? <span className="loading-spinner" /> : <FiRefreshCw size={14} />}
              {t.assets.generateAll || 'Generate All'}
            </button>
          )}
          <span className={`connection-status ${swarmUIConnected ? 'connected' : 'disconnected'}`} data-tour="assets-status" data-tip={tip.status}>
            <span className="status-dot" />
            SwarmUI: {swarmUIConnected === null ? t.assets.checking : swarmUIConnected ? t.assets.connected : t.assets.disconnected}
          </span>
        </div>
      </div>

      {viewMode === 'archive' ? (
        <ArchiveView archive={archive} />
      ) : (
        <GeneratedView panelStatuses={panelStatuses} panelErrors={panelErrors} defaultAspectRatio={defaultAspectRatio}
          onUpload={handleUpload} onGenerate={handleGenerate} onArchive={archiveImage} />
      )}

      <style>{`
        .connection-status {
          display: flex;
          align-items: center;
          gap: var(--space-sm);
          font-size: 13px;
          color: var(--text-secondary);
        }
        .status-dot {
          width: 8px;
          height: 8px;
          border-radius: 50%;
          background: var(--error);
        }
        .connection-status.connected .status-dot {
          background: var(--success);
        }
        .assets-grid {
          display: flex;
          flex-wrap: wrap;
          gap: var(--space-lg);
          align-items: flex-start;
        }
        .panel-slot {
          padding: var(--space-md);
          /* Card shrinks to its preview's ratio-driven width so all previews
             share one height while widths vary per image. */
          width: fit-content;
          min-width: 200px;
        }
        .slot-header {
          display: flex;
          justify-content: space-between;
          align-items: center;
          margin-bottom: var(--space-md);
        }
        .status-badge {
          display: flex;
          align-items: center;
          gap: 4px;
          font-size: 11px;
          padding: 2px 8px;
          border-radius: var(--radius-sm);
          background: var(--bg-tertiary);
          color: var(--text-secondary);
        }
        .status-badge.ready {
          background: rgba(76, 175, 80, 0.1);
          color: var(--success);
        }
        .status-badge.pending {
          background: rgba(33, 150, 243, 0.1);
          color: var(--info);
        }
        .status-badge.error {
          background: rgba(244, 67, 54, 0.1);
          color: var(--error);
        }
        .slot-preview {
          /* Fixed height + ratio-driven width = uniform-height gallery with
             varying widths. aspect-ratio is applied inline per-image. */
          height: 320px;
          width: auto;
          background: var(--bg-tertiary);
          border-radius: var(--radius-md);
          overflow: hidden;
          margin-bottom: var(--space-md);
          display: flex;
          align-items: center;
          justify-content: center;
        }
        .slot-preview img {
          width: 100%;
          height: 100%;
          object-fit: cover;
        }
        .slot-placeholder {
          display: flex;
          flex-direction: column;
          align-items: center;
          gap: var(--space-sm);
          color: var(--text-muted);
        }
        .slot-error {
          display: flex;
          align-items: center;
          gap: var(--space-xs);
          font-size: 12px;
          color: var(--error);
          margin-bottom: var(--space-sm);
        }
        .slot-actions {
          display: flex;
          gap: var(--space-sm);
        }
        .slot-actions .btn {
          flex: 1;
          font-size: 13px;
        }
        /* Archive grid: same uniform-height / varying-width approach. */
        .archive-grid {
          display: flex;
          flex-wrap: wrap;
          gap: 12px;
          align-items: flex-start;
        }
        .archive-item {
          padding: 8px;
          cursor: pointer;
          width: fit-content;
          min-width: 160px;
        }
        .archive-item.selected {
          border-color: var(--accent-primary);
          border-width: 2px;
        }
        .archive-item-preview {
          height: 240px;
          width: auto;
          background: var(--bg-tertiary);
          border-radius: 4px;
          overflow: hidden;
        }
        .archive-item-preview img {
          width: 100%;
          height: 100%;
          object-fit: cover;
          display: block;
        }
        .archive-item-info {
          margin-top: 8px;
        }
        .archive-item-name {
          font-size: 12px;
          color: var(--text-secondary);
          display: block;
          overflow: hidden;
          text-overflow: ellipsis;
          white-space: nowrap;
        }
        .archive-item-delete {
          margin-top: 4px;
          padding: 4px 8px;
          font-size: 11px;
          color: #ef4444;
          width: 100%;
        }
        .archive-item-move-wrapper {
          position: relative;
          margin-top: 4px;
        }
        .archive-item-move-btn {
          padding: 4px 8px;
          font-size: 11px;
          width: 100%;
          display: flex;
          align-items: center;
          justify-content: center;
          gap: 4px;
        }
        .archive-move-menu {
          position: absolute;
          bottom: 100%;
          left: 0;
          right: 0;
          max-height: 200px;
          overflow-y: auto;
          background: var(--bg-secondary);
          border: 1px solid var(--border-default);
          border-radius: 6px;
          padding: 4px;
          z-index: 100;
          box-shadow: var(--shadow-elevated);
          margin-bottom: 4px;
        }
        .archive-move-option {
          display: block;
          width: 100%;
          padding: 6px 8px;
          background: none;
          border: none;
          text-align: left;
          cursor: pointer;
          border-radius: 4px;
          font-size: 12px;
        }
        .archive-move-empty {
          padding: 6px 8px;
          font-size: 11px;
          color: var(--text-muted);
        }
        .spinner-dot {
          width: 10px;
          height: 10px;
          border-radius: 50%;
          border: 2px solid currentColor;
          border-top-color: transparent;
          animation: spin 0.8s linear infinite;
          display: inline-block;
        }
        @keyframes spin {
          to { transform: rotate(360deg); }
        }
        .mode-toggle {
          display: flex;
          background: var(--bg-tertiary);
          border-radius: var(--radius-md);
          padding: 4px;
        }
        .mode-btn {
          display: flex;
          align-items: center;
          gap: var(--space-xs);
          padding: var(--space-sm) var(--space-md);
          border: none;
          background: transparent;
          border-radius: var(--radius-sm);
          cursor: pointer;
          font-size: 14px;
          color: var(--text-secondary);
          transition: all var(--transition-default);
        }
        .mode-btn.active {
          background: var(--bg-primary);
          color: var(--text-primary);
          box-shadow: var(--shadow-subtle);
        }
        .image-lightbox {
          position: fixed;
          inset: 0;
          background: rgba(0, 0, 0, 0.85);
          display: flex;
          align-items: center;
          justify-content: center;
          z-index: 1000;
          cursor: zoom-out;
        }
        .image-lightbox img {
          max-width: 90vw;
          max-height: 90vh;
          object-fit: contain;
          border-radius: 8px;
          box-shadow: 0 20px 60px rgba(0, 0, 0, 0.5);
          cursor: default;
        }
        .image-lightbox-close {
          position: fixed;
          top: 16px;
          right: 20px;
          background: rgba(255, 255, 255, 0.1);
          border: none;
          color: white;
          font-size: 24px;
          cursor: pointer;
          padding: 8px 12px;
          border-radius: 6px;
          line-height: 1;
          z-index: 1001;
        }
        .image-lightbox-close:hover {
          background: rgba(255, 255, 255, 0.2);
        }
      `}</style>
      {selectedArchiveImage && (
        <div className="image-lightbox" onClick={() => setSelectedArchiveImage(null)}>
          <button className="image-lightbox-close" onClick={() => setSelectedArchiveImage(null)} data-tip={tip.closePreview} aria-label={tip.closePreview}>×</button>
          <img
            src={`/api/archive/images/${selectedArchiveImage}/serve`}
            alt="preview"
            onClick={e => e.stopPropagation()}
          />
        </div>
      )}
    </div>
  );
}
