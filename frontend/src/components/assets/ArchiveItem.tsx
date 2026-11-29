import { useAssetsTips } from '../../i18n/tips/assets';
import type { TranslationKeys } from '../../i18n';
import type { ArchiveFolderMeta, ArchiveImageMeta } from './assetTypes';
import { useImageAspectRatio } from './useImageAspectRatio';
import { thumbUrl } from '../../api/thumbs';

export interface ArchiveItemProps {
  img: ArchiveImageMeta;
  isSelected: boolean;
  isMoveMenuOpen: boolean;
  folders: ArchiveFolderMeta[];
  onSelect: (id: string) => void;
  onDelete: (id: string) => void;
  onToggleMoveMenu: (id: string) => void;
  onMove: (imageId: string, folderId: string | null) => void;
  t: TranslationKeys;
}

/**
 * One archive thumbnail. Extracted into its own component so each image can
 * measure its natural aspect ratio via useImageAspectRatio without re-renders
 * cascading across the whole list.
 */
export function ArchiveItem({ img, isSelected, isMoveMenuOpen, folders, onSelect, onDelete, onToggleMoveMenu, onMove, t }: ArchiveItemProps) {
  const tip = useAssetsTips();
  const src = thumbUrl(`/api/archive/images/${img.id}/serve`, 512);
  const { aspectRatio, onLoad } = useImageAspectRatio(src, '2 / 3');
  return (
    <div
      className={`archive-item card ${isSelected ? 'selected' : ''}`}
      onClick={() => onSelect(img.id)}
      data-tip={tip.openImage}
    >
      <div className="archive-item-preview" style={{ aspectRatio }}>
        <img src={src} alt={img.name} loading="lazy" decoding="async" onLoad={onLoad} />
      </div>
      <div className="archive-item-info">
        <span className="archive-item-name">{img.name}</span>
      </div>
      <button
        className="btn btn-ghost archive-item-delete"
        onClick={(e) => { e.stopPropagation(); onDelete(img.id); }}
        data-tip={tip.deleteImage}
      >
        Delete
      </button>
      <div className="archive-item-move-wrapper">
        <button
          className="btn btn-ghost archive-item-move-btn"
          onClick={(e) => { e.stopPropagation(); onToggleMoveMenu(img.id); }}
          data-tip={tip.moveImage}
        >
          {t.assets.moveToFolder}
        </button>
        {isMoveMenuOpen && (
          <div className="archive-move-menu" onClick={e => e.stopPropagation()}>
            <button
              className="archive-move-option"
              style={{ color: img.folder_id === null ? 'var(--accent-primary)' : 'inherit', fontWeight: img.folder_id === null ? 600 : 400 }}
              onClick={() => onMove(img.id, null)}
            >
              {t.assets.moveToAllImages}
            </button>
            {folders.map(folder => (
              <button
                key={folder.id}
                className="archive-move-option"
                style={{ color: img.folder_id === folder.id ? 'var(--accent-primary)' : 'inherit', fontWeight: img.folder_id === folder.id ? 600 : 400 }}
                onClick={() => onMove(img.id, folder.id)}
              >
                {folder.name}
              </button>
            ))}
            {folders.length === 0 && (
              <div className="archive-move-empty">No folders yet</div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
