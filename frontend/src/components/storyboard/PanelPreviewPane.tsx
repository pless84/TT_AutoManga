import { useCallback, useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { FiChevronDown, FiChevronUp, FiExternalLink, FiImage, FiLayout } from 'react-icons/fi';
import { api } from '../../api/client';
import { thumbUrl } from '../../api/thumbs';
import { fill, useTranslation } from '../../hooks/useTranslation';
import { useStoryboardTips } from '../../i18n/tips/storyboard';
import { useComposerStore } from '../../store/composerStore';
import { useProjectStore } from '../../store/projectStore';
import type { ComposerPage, Panel, Project } from '../../types';
import { findPanelOnPages, normalizeImageUrl } from './panelPreview';

interface LoadedPages {
  projectId: string;
  pages: ComposerPage[];
  updatedAt: string;
}

/** Switch to the Composer showing `pageId` of project `projectId`. When the
    Composer already has that project and page, the page is just selected;
    otherwise the project is opened there (composerProjectId, the same request
    the Showcase and Wizard use) and the page is selected once it has loaded. */
function openPageInComposer(projectId: string, pageId: string) {
  const { setComposerProjectId, setActiveTab } = useProjectStore.getState();
  const composer = useComposerStore.getState();
  if (composer.projectId === projectId && composer.pages.some(p => p.id === pageId)) {
    composer.setCurrentPage(pageId);
    setActiveTab('composer');
    return;
  }
  const stopComposer = useComposerStore.subscribe(s => {
    if (s.projectId === projectId && s.pages.some(p => p.id === pageId)) {
      stop();
      if (s.currentPageId !== pageId) s.setCurrentPage(pageId);
    }
  });
  // the Composer clears the request once the load finished or was declined
  const stopProject = useProjectStore.subscribe(s => {
    if (s.composerProjectId !== projectId) stop();
  });
  function stop() {
    stopComposer();
    stopProject();
  }
  setComposerProjectId(projectId);
  setActiveTab('composer');
}

/** The finished page the selected Storyboard panel sits on, rendered by the
    server, with the panel's frame outlined. */
export function PanelPreviewPane({ panel, panelIndex, projectId }: {
  panel: Panel;
  panelIndex: number;
  projectId: string | null;
}) {
  const { t } = useTranslation();
  const s = t.storyboard;
  const tip = useStoryboardTips();
  const [loaded, setLoaded] = useState<LoadedPages | null>(null);
  const [error, setError] = useState<{ projectId: string; message: string } | null>(null);
  const [collapsed, setCollapsed] = useState(false);
  const seqRef = useRef(0);
  // panel pictures a reload was already tried for, so a miss doesn't refetch forever
  const missRef = useRef<{ projectId: string | null; images: Set<string> }>({ projectId: null, images: new Set() });

  const load = useCallback(async (pid: string) => {
    const seq = ++seqRef.current;
    try {
      const data = await api.get<{ project?: Project }>(`/api/projects/load/${encodeURIComponent(pid)}`);
      if (seq !== seqRef.current) return;
      if (!data.project) throw new Error('project not found');
      setLoaded({ projectId: pid, pages: data.project.composerPages ?? [], updatedAt: data.project.updatedAt || '' });
      setError(null);
    } catch (err) {
      if (seq !== seqRef.current) return;
      setError({ projectId: pid, message: err instanceof Error ? err.message : String(err) });
    }
  }, []);

  // when the tab opens or the project changes, and whenever the window regains focus
  useEffect(() => {
    if (!projectId) return;
    load(projectId);
    const onFocus = () => load(projectId);
    window.addEventListener('focus', onFocus);
    return () => window.removeEventListener('focus', onFocus);
  }, [projectId, load]);

  const pages = loaded && loaded.projectId === projectId ? loaded : null;
  const hit = pages ? findPanelOnPages(panel, pages.pages) : null;

  // a panel not on the loaded pages may be on a page built since: look once more
  useEffect(() => {
    if (!projectId || !pages || hit || !panel.image) return;
    if (missRef.current.projectId !== projectId) missRef.current = { projectId, images: new Set() };
    const key = normalizeImageUrl(panel.image);
    if (missRef.current.images.has(key)) return;
    missRef.current.images.add(key);
    load(projectId);
  }, [projectId, pages, hit, panel.image, load]);

  const loadError = error && error.projectId === projectId ? error.message : '';
  const panelLabel = fill(s.previewPanel, { n: panelIndex + 1 });

  let body: ReactNode;
  if (!projectId) {
    body = (
      <div className="sb-preview-empty">
        <FiLayout size={28} />
        <strong>{s.previewNoProject}</strong>
        <p>{s.previewNoProjectDesc}</p>
      </div>
    );
  } else if (!panel.image) {
    body = (
      <div className="sb-preview-empty">
        <FiImage size={28} />
        <strong>{s.previewNoArt}</strong>
      </div>
    );
  } else if (hit && pages) {
    const { page, index, element } = hit;
    const total = pages.pages.length;
    const width = page.width || 600;
    const height = page.height || 900;
    // ~800 px wide: sharp in a ~400 px pane on a high-density screen
    const scale = Math.min(2, Math.max(0.2, Math.round((800 / width) * 100) / 100));
    const src = `/api/agent/projects/${encodeURIComponent(projectId)}/pages/${encodeURIComponent(page.id)}`
      + `/preview.png?scale=${scale}&format=jpeg&v=${encodeURIComponent(pages.updatedAt)}`;
    const clamp = (v: number) => Math.min(100, Math.max(0, v || 0));
    const left = clamp(element.x);
    const top = clamp(element.y);
    body = (
      <>
        <div className="sb-preview-meta">
          <span className="text-sm">{fill(s.previewPageOf, { n: index + 1, total })}</span>
          {page.name && <span className="text-sm text-muted sb-preview-pagename">{page.name}</span>}
        </div>
        <div className="sb-preview-page" style={{ aspectRatio: `${width} / ${height}` }}>
          <img
            src={src}
            alt={fill(s.previewAlt, { n: index + 1, total, name: page.name || page.id, panel: panelIndex + 1 })}
            decoding="async"
          />
          <div
            className="sb-preview-frame"
            aria-hidden="true"
            style={{
              left: `${left}%`,
              top: `${top}%`,
              width: `${Math.min(100 - left, Math.max(0, element.width || 0))}%`,
              height: `${Math.min(100 - top, Math.max(0, element.height || 0))}%`,
            }}
          />
        </div>
        <button
          className="btn btn-secondary sb-preview-open"
          onClick={() => openPageInComposer(projectId, page.id)}
          data-tip={tip.openInComposer}
        >
          <FiExternalLink size={14} /> {s.openInComposer}
        </button>
        <p className="sb-preview-note">{s.previewBalloonNote}</p>
      </>
    );
  } else if (pages || loadError) {
    body = (
      <>
        <img className="sb-preview-art" src={thumbUrl(panel.image, 512)}
          alt={fill(s.previewPanelAlt, { n: panelIndex + 1 })} decoding="async" />
        {pages && <p className="sb-preview-status text-sm text-muted">{s.previewNotOnPage}</p>}
      </>
    );
  } else {
    body = <p className="sb-preview-status text-sm text-muted">{s.previewLoading}</p>;
  }

  return (
    <aside className={`card sb-preview${collapsed ? ' collapsed' : ''}`} aria-label={s.previewTitle}>
      <div className="sb-preview-header">
        <h4>{s.previewTitle}</h4>
        <span className="badge">{panelLabel}</span>
        <button
          className="btn btn-ghost sb-preview-toggle"
          onClick={() => setCollapsed(c => !c)}
          aria-expanded={!collapsed}
          aria-label={collapsed ? s.previewShow : s.previewHide}
          data-tip={tip.togglePreview}
        >
          {collapsed ? <FiChevronDown size={16} /> : <FiChevronUp size={16} />}
        </button>
      </div>
      <div className="sb-preview-body">
        {loadError && projectId && (
          <div className="sb-preview-error text-sm" role="alert">
            <span>{fill(s.previewLoadError, { error: loadError })}</span>
            <button className="btn btn-ghost" onClick={() => load(projectId)} data-tip={tip.retry}>
              {s.previewRetry}
            </button>
          </div>
        )}
        {body}
      </div>
    </aside>
  );
}
