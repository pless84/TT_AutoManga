/** Asset tab shapes: a panel slot's state and GET /api/archive/images | /folders rows. */

export type ImageStatus = 'empty' | 'pending' | 'ready' | 'error';

// shapes returned by GET /api/archive/images and /api/archive/folders
export interface ArchiveImageMeta {
  id: string;
  name: string;
  path: string;
  folder_id: string | null;
  created_at: string;
  thumbnail_path?: string | null;
}

export interface ArchiveFolderMeta {
  id: string;
  name: string;
  parent_id: string | null;
  created_at: string;
  sort_order: number;
  group?: string | null;
}
