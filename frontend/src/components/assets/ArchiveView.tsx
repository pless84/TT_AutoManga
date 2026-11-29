import { FiImage, FiDownload, FiEdit2, FiLayers } from 'react-icons/fi';
import { useTranslation } from '../../hooks/useTranslation';
import { useAssetsTips } from '../../i18n/tips/assets';
import { api } from '../../api/client';
import { ArchiveItem } from './ArchiveItem';
import type { useArchive } from './useArchive';

/** The archive view: groups and folders on the left, the open folder's images on the right. */
export function ArchiveView({ archive }: { archive: ReturnType<typeof useArchive> }) {
  const tip = useAssetsTips();
  const { t } = useTranslation();
  const {
    archiveImages, archiveFolders, folderSortBy, setFolderSortBy, currentFolder, setCurrentFolder,
    activeGroup, setActiveGroup, selectedArchiveImage, movingImageId, setMovingImageId,
    loadArchive, deleteArchiveImage, moveImage, createFolder, deleteFolder, downloadFolder, selectArchiveImage,
  } = archive;
  return (
    <div className="archive-view" style={{ display: 'flex', gap: '16px', height: 'calc(100vh - 200px)' }}>
      <div className="archive-sidebar" style={{ width: '320px', flexShrink: 0, display: 'flex', flexDirection: 'column', gap: '0' }}>
        <div className="folder-header flex justify-between items-center mb-sm">
          <span style={{ fontSize: '12px', color: 'var(--text-secondary)', textTransform: 'uppercase' }}>Groups</span>
          <div style={{ display: 'flex', gap: '4px' }}>
            <select
              value={folderSortBy}
              onChange={(e) => { const v = e.target.value as 'order' | 'name' | 'created'; setFolderSortBy(v); }}
              data-tip={tip.sortFolders}
              style={{ fontSize: '10px', padding: '2px 4px', borderRadius: '4px', background: 'var(--bg-tertiary)', color: 'var(--text-primary)', border: '1px solid var(--border-default)' }}
            >
              <option value="order">Default</option>
              <option value="name">Name</option>
              <option value="created">Date</option>
            </select>
            <button className="btn btn-ghost" style={{ padding: '2px 6px', fontSize: '11px' }} onClick={createFolder} data-tip={tip.newFolder}>+ New</button>
          </div>
        </div>
        <div style={{ flex: 1, overflow: 'auto' }}>
          <div
            className={`group-item ${activeGroup === null ? 'active' : ''}`}
            style={{ padding: '6px 10px', borderRadius: '6px', cursor: 'pointer', background: activeGroup === null ? 'var(--accent-primary)' : 'transparent', color: activeGroup === null ? 'var(--accent-contrast)' : 'inherit', fontSize: '12px', fontWeight: 600 }}
            onClick={() => { setActiveGroup(null); setCurrentFolder(null); }}
            data-tip={tip.allFolders}
          >
            All Folders
          </div>
          {(() => {
            const groups: Record<string, typeof archiveFolders> = {};
            archiveFolders.forEach(f => {
              const g = f.group || '__ungrouped__';
              if (!groups[g]) groups[g] = [];
              groups[g].push(f);
            });
            return Object.entries(groups).sort(([a], [b]) => {
              if (a === '__ungrouped__') return 1;
              if (b === '__ungrouped__') return -1;
              if (folderSortBy === 'name') return a.localeCompare(b);
              if (folderSortBy === 'created') return 0;
              return 0;
            }).map(([groupName, folders]) => (
              <div key={groupName} style={{ marginBottom: '4px' }}>
                <div
                  className={`group-item ${activeGroup === groupName ? 'active' : ''}`}
                  style={{ padding: '6px 10px', borderRadius: '6px', cursor: 'pointer', background: activeGroup === groupName ? '#5b8def' : 'var(--bg-tertiary)', color: activeGroup === groupName ? 'white' : 'var(--text-secondary)', fontSize: '11px', fontWeight: 500, marginBottom: '2px' }}
                  onClick={() => { setActiveGroup(groupName); setCurrentFolder(null); }}
                  data-tip={tip.group}
                >
                  {groupName === '__ungrouped__' ? 'Ungrouped' : groupName} ({folders.length})
                </div>
                {activeGroup === groupName && folders.map(folder => (
                  <div
                    key={folder.id}
                    style={{
                      padding: '0',
                      borderRadius: '6px',
                      cursor: 'pointer',
                      background: currentFolder === folder.id ? 'var(--accent-primary)' : 'transparent',
                      color: currentFolder === folder.id ? 'var(--accent-contrast)' : 'inherit',
                      minWidth: 0,
                      marginLeft: '12px',
                      marginBottom: '2px',
                    }}
                    onClick={() => setCurrentFolder(folder.id)}
                    data-tip={tip.folder}
                  >
                    <div className="flex justify-between items-center" style={{ padding: '6px 10px', width: '100%' }}>
                      <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', flex: 1, fontSize: '12px' }}>{folder.name}</span>
                      <div style={{ display: 'flex', gap: '1px', alignItems: 'center', flexShrink: 0, marginLeft: '8px' }} onClick={e => e.stopPropagation()}>
                        <button style={{ background: 'none', border: 'none', color: 'inherit', cursor: 'pointer', opacity: 0.6, padding: '3px', borderRadius: '3px', display: 'flex', alignItems: 'center' }} onClick={() => { const newName = prompt('Rename folder:', folder.name); if (newName) { api.patch(`/api/archive/folders/${folder.id}`, { json: { name: newName } }).catch(() => {}).then(() => loadArchive()); } }} data-tip={tip.renameFolder} aria-label={tip.renameFolder}><FiEdit2 size={11} /></button>
                        <button style={{ background: 'none', border: 'none', color: 'inherit', cursor: 'pointer', opacity: 0.6, padding: '3px', borderRadius: '3px', display: 'flex', alignItems: 'center' }} onClick={() => { const g = prompt('Group name:', folder.group || ''); api.patch(`/api/archive/folders/${folder.id}`, { json: { group: g || null } }).catch(() => {}).then(() => loadArchive()); }} data-tip={tip.groupFolder} aria-label={tip.groupFolder}><FiLayers size={11} /></button>
                        <button style={{ background: 'none', border: 'none', color: 'inherit', cursor: 'pointer', opacity: 0.6, padding: '3px', borderRadius: '3px', display: 'flex', alignItems: 'center' }} onClick={() => downloadFolder(folder.id)} data-tip={tip.downloadFolder} aria-label={tip.downloadFolder}><FiDownload size={11} /></button>
                        <button style={{ background: 'none', border: 'none', color: 'inherit', cursor: 'pointer', opacity: 0.6, padding: '3px', borderRadius: '3px', display: 'flex', alignItems: 'center' }} onClick={() => deleteFolder(folder.id)} data-tip={tip.deleteFolder} aria-label={tip.deleteFolder}>×</button>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            ));
          })()}
        </div>
      </div>
      <div className="archive-content" style={{ flex: 1, overflow: 'auto' }}>
        {archiveImages.length === 0 ? (
          <div className="empty-state">
            <FiImage size={48} />
            <h3>No archived images</h3>
            <p>Generated images can be archived for later use</p>
          </div>
        ) : (
          <div className="archive-grid">
            {archiveImages.map(img => (
              <ArchiveItem
                key={img.id}
                img={img}
                isSelected={selectedArchiveImage === img.id}
                isMoveMenuOpen={movingImageId === img.id}
                folders={archiveFolders}
                onSelect={selectArchiveImage}
                onDelete={deleteArchiveImage}
                onToggleMoveMenu={(id) => setMovingImageId(movingImageId === id ? null : id)}
                onMove={moveImage}
                t={t}
              />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
