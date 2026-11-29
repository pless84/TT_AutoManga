import { FiImage } from 'react-icons/fi';
import { useProjectStore } from '../../store/projectStore';
import { useTranslation } from '../../hooks/useTranslation';
import type { ImageStatus } from './assetTypes';
import { PanelSlot } from './PanelSlot';

/** The generated view: one slot per storyboard panel. */
export function GeneratedView({ panelStatuses, panelErrors, defaultAspectRatio, onUpload, onGenerate, onArchive }: {
  panelStatuses: Record<string, ImageStatus>; panelErrors: Record<string, string>; defaultAspectRatio: string;
  onUpload: (panelId: string, file: File) => void; onGenerate: (panelId: string) => void;
  onArchive: (panelId: string) => void;
}) {
  const { t } = useTranslation();
  const panels = useProjectStore(s => s.panels);
  const generatingPanels = useProjectStore(s => s.generatingPanels);
  return (
    <>
      {panels.length === 0 ? (
        <div className="empty-state">
          <FiImage size={48} />
          <h3>{t.assets.noPanels}</h3>
          <p>{t.assets.noPanelsDesc}</p>
        </div>
      ) : (
        <div className="assets-grid" data-tour="assets-grid">
          {panels.map((panel, index) => (
            <PanelSlot
              key={panel.id}
              panelId={panel.id}
              index={index}
              image={panel.image}
              status={panelStatuses[panel.id] || (panel.image ? 'ready' : 'empty')}
              isGenerating={generatingPanels.includes(panel.id)}
              defaultAspectRatio={defaultAspectRatio}
              error={panelErrors[panel.id]}
              onUpload={onUpload}
              onGenerate={onGenerate}
              onArchive={onArchive}
              t={t}
            />
          ))}
        </div>
      )}
    </>
  );
}
