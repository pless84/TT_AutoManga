import { useState } from 'react';
import { FiUpload, FiRefreshCw, FiImage, FiCheck, FiX, FiAlertCircle, FiArchive } from 'react-icons/fi';
import { useAssetsTips } from '../../i18n/tips/assets';
import type { TranslationKeys } from '../../i18n';
import type { ImageStatus } from './assetTypes';
import { useImageAspectRatio } from './useImageAspectRatio';
import { thumbUrl } from '../../api/thumbs';

export interface PanelSlotProps {
  panelId: string;
  index: number;
  image?: string;
  status: ImageStatus;
  isGenerating: boolean;
  error?: string;
  /** CSS aspect-ratio used for the placeholder when no image is loaded yet. */
  defaultAspectRatio: string;
  onUpload: (panelId: string, file: File) => void;
  onGenerate: (panelId: string) => void;
  onArchive?: (panelId: string) => void;
  t: TranslationKeys;
}

export function PanelSlot({ panelId, index, image, status, isGenerating, error, defaultAspectRatio, onUpload, onGenerate, onArchive, t }: PanelSlotProps) {
  const tip = useAssetsTips();
  const [isUploading, setIsUploading] = useState(false);
  // Snap to the image's real ratio once it loads; fall back to the configured
  // default (matches the current SwarmUI width/height) for empty slots.
  const thumb = thumbUrl(image, 512);
  const { aspectRatio, onLoad } = useImageAspectRatio(thumb, defaultAspectRatio);

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      setIsUploading(true);
      try {
        onUpload(panelId, file);
      } catch {
        // onUpload reports its own errors via the panel status line
      } finally {
        setIsUploading(false);
      }
    }
  };



  return (
    <div className="panel-slot card">
      <div className="slot-header">
        <span className="badge">Panel {index + 1}</span>
        <span className={`status-badge ${isGenerating ? 'pending' : status}`}>
          {isGenerating && <><span className="spinner-dot" /> {t.assets.generating}</>}
          {!isGenerating && status === 'empty' && t.assets.empty}
          {!isGenerating && status === 'ready' && <><FiCheck size={12} /> {t.assets.ready}</>}
          {!isGenerating && status === 'error' && <><FiX size={12} /> {t.assets.error}</>}
        </span>
      </div>

      <div className="slot-preview" style={{ aspectRatio }}>
        {image ? (
          <img src={thumb} alt={`Panel ${index + 1}`} loading="lazy" decoding="async" onLoad={onLoad} />
        ) : (
          <div className="slot-placeholder">
            <FiImage size={32} />
            <span>{t.assets.empty}</span>
          </div>
        )}
      </div>

      {error && (
        <div className="slot-error">
          <FiAlertCircle size={14} /> {error}
        </div>
      )}

      <div className="slot-actions">
        <label className="btn btn-secondary" data-tip={tip.upload}>
          <FiUpload size={14} />
          {t.assets.upload}
          <input
            type="file"
            accept="image/*"
            onChange={handleFileChange}
            disabled={isUploading}
            hidden
          />
        </label>
        <button
          className="btn btn-primary"
          onClick={() => onGenerate(panelId)}
          disabled={isGenerating}
          data-tip={tip.generate}
        >
          {isGenerating ? <span className="loading-spinner" /> : <FiRefreshCw size={14} />}
          {t.assets.generate}
        </button>
        {image && onArchive && (
          <button
            className="btn btn-secondary"
            onClick={() => onArchive(panelId)}
            data-tip={tip.archive}
            aria-label={tip.archive}
          >
            <FiArchive size={14} />
          </button>
        )}
      </div>
    </div>
  );
}
