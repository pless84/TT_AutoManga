import { useState, useEffect, useEffectEvent } from 'react';
import type { Panel } from '../../types';
import { api } from '../../api/client';
import type { ArchiveFolderMeta, ArchiveImageMeta } from './assetTypes';

/** The archive view's data: folders and images of /api/archive, the open folder and group, the preview. */
export function useArchive(viewMode: 'generated' | 'archive', panels: Panel[]) {
  const [archiveImages, setArchiveImages] = useState<ArchiveImageMeta[]>([]);
  const [archiveFolders, setArchiveFolders] = useState<ArchiveFolderMeta[]>([]);
  const [folderSortBy, setFolderSortBy] = useState<'order' | 'name' | 'created'>('order');
  const [currentFolder, setCurrentFolder] = useState<string | null>(null);
  const [activeGroup, setActiveGroup] = useState<string | null>(null);
  const [selectedArchiveImage, setSelectedArchiveImage] = useState<string | null>(null);
  const [movingImageId, setMovingImageId] = useState<string | null>(null);

  const loadArchive = async () => {
    try {
      const [images, folders] = await Promise.all([
        api.get<unknown>('/api/archive/images', { query: { folder_id: currentFolder || undefined } }),
        api.get<unknown>('/api/archive/folders', { query: { sort_by: folderSortBy === 'order' ? '' : folderSortBy } }),
      ]);
      setArchiveImages(Array.isArray(images) ? images : []);
      setArchiveFolders(Array.isArray(folders) ? folders : []);
    } catch (err) {
      console.error('Failed to load archive:', err);
      setArchiveImages([]);
      setArchiveFolders([]);
    }
  };

  const archiveImage = async (panelId: string) => {
    const panel = panels.find(p => p.id === panelId);
    if (!panel?.image) return;
    try {
      const data = await api.post<{ success?: boolean }>('/api/archive/images', {
        json: {
          source_data: panel.image,
          name: `Panel ${panels.indexOf(panel) + 1}`,
          folder_id: currentFolder
        },
      });
      if (data.success) {
        loadArchive();
      }
    } catch (err) {
      console.error('Failed to archive image:', err);
    }
  };

  const deleteArchiveImage = async (imageId: string) => {
    if (!confirm('Delete this image from archive?')) return;
    try {
      await api.del(`/api/archive/images/${imageId}`);
      loadArchive();
    } catch (err) {
      console.error('Failed to delete archive image:', err);
    }
  };

  const moveImage = async (imageId: string, folderId: string | null) => {
    try {
      await api.patch(`/api/archive/images/${imageId}`, { json: { folder_id: folderId } });
      setMovingImageId(null);
      loadArchive();
    } catch (err) {
      console.error('Failed to move image:', err);
    }
  };

  const createFolder = async () => {
    const name = prompt('Folder name:');
    if (!name) return;
    try {
      await api.post('/api/archive/folders', {
        json: {
          id: `folder_${Date.now()}`,
          name,
          parent_id: currentFolder,
          created_at: new Date().toISOString(),
          sort_order: 0,
        },
      });
      loadArchive();
    } catch (err) {
      console.error('Failed to create folder:', err);
    }
  };

  const deleteFolder = async (folderId: string) => {
    if (!confirm('Delete this folder and all images in it?')) return;
    try {
      await api.del(`/api/archive/folders/${folderId}`);
      if (currentFolder === folderId) setCurrentFolder(null);
      loadArchive();
    } catch (err) {
      console.error('Failed to delete folder:', err);
    }
  };

  const downloadFolder = async (folderId: string) => {
    const a = document.createElement('a');
    a.href = `/api/archive/folders/${folderId}/download`;
    a.download = '';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
  };

  const selectArchiveImage = (imageId: string) => {
    setSelectedArchiveImage(imageId === selectedArchiveImage ? null : imageId);
  };

  // loadArchive reads folderSortBy, so reload after the state has changed
  const reloadArchive = useEffectEvent(() => { loadArchive(); });
  useEffect(() => {
    if (viewMode === 'archive') {
      reloadArchive();
    }
  }, [viewMode, currentFolder, folderSortBy]);

  useEffect(() => {
    if (!selectedArchiveImage) return;
    const handler = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setSelectedArchiveImage(null);
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [selectedArchiveImage]);

  return {
    archiveImages, archiveFolders, folderSortBy, setFolderSortBy, currentFolder, setCurrentFolder,
    activeGroup, setActiveGroup, selectedArchiveImage, setSelectedArchiveImage, movingImageId, setMovingImageId,
    loadArchive, archiveImage, deleteArchiveImage, moveImage, createFolder, deleteFolder, downloadFolder,
    selectArchiveImage,
  };
}
