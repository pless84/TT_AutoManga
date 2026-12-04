import { useState } from 'react';
import type { KeyboardEvent, MouseEvent } from 'react';
import { FiPlus, FiTrash2, FiMove, FiEdit2, FiCheck, FiX, FiFileText, FiUpload } from 'react-icons/fi';
import { 
  DndContext, 
  closestCenter, 
  KeyboardSensor, 
  PointerSensor, 
  useSensor, 
  useSensors,
} from '@dnd-kit/core';
import type { DragEndEvent } from '@dnd-kit/core';
import { 
  arrayMove, 
  SortableContext, 
  sortableKeyboardCoordinates, 
  useSortable,
  verticalListSortingStrategy 
} from '@dnd-kit/sortable';
import { CSS } from '@dnd-kit/utilities';
import { useProjectStore } from '../../store/projectStore';
import { fill, useTranslation } from '../../hooks/useTranslation';
import { useStoryboardTips } from '../../i18n/tips/storyboard';
import type { Panel } from '../../types';
import { useStoryImport } from './useStoryImport';
import { hasWriterPrompt, WriterPromptDialog } from '../writerPrompt/WriterPrompt';
import { api } from '../../api/client';
import { PanelPreviewPane } from './PanelPreviewPane';
import { defaultPreviewPanel } from './panelPreview';

// clicks on these inside a card do their own thing, not select the card
const CARD_CONTROLS = 'button, a, input, textarea, select, label, [contenteditable], .drag-handle';

function SortablePanel({ panel, index, selected, onSelect, onUpdate, onDelete }: {
  panel: Panel; 
  index: number;
  selected: boolean;
  onSelect: (id: string) => void;
  onUpdate: (id: string, updates: Partial<Panel>) => void;
  onDelete: (id: string) => void;
}) {
  const tip = useStoryboardTips();
  const { t } = useTranslation();
  const [isEditing, setIsEditing] = useState(false);
  const [editScene, setEditScene] = useState(panel.scene);
  const [editDialogue, setEditDialogue] = useState(panel.dialogue);
  
  const {
    attributes,
    listeners,
    setNodeRef,
    transform,
    transition,
    isDragging
  } = useSortable({ id: panel.id });

  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
    opacity: isDragging ? 0.5 : 1,
  };

  const handleSave = () => {
    onUpdate(panel.id, { scene: editScene, dialogue: editDialogue });
    setIsEditing(false);
  };

  const handleClick = (e: MouseEvent<HTMLDivElement>) => {
    if ((e.target as HTMLElement).closest(CARD_CONTROLS)) return;
    onSelect(panel.id);
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLDivElement>) => {
    // only the card itself: Enter in a textarea or on a button keeps its meaning
    if (e.target !== e.currentTarget || (e.key !== 'Enter' && e.key !== ' ')) return;
    e.preventDefault();
    onSelect(panel.id);
  };

  return (
    <div
      ref={setNodeRef}
      style={style}
      className={`card panel-card${selected ? ' selected' : ''}`}
      role="option"
      aria-selected={selected}
      aria-label={fill(t.storyboard.selectPanel, { n: index + 1 })}
      tabIndex={0}
      onClick={handleClick}
      onKeyDown={handleKeyDown}
    >
      <div className="panel-header">
        <div className="panel-number">
          <span {...attributes} {...listeners} className="drag-handle" data-tip={tip.drag}>
            <FiMove size={14} />
          </span>
          <span className="badge" data-tip={tip.select}>Panel {index + 1}</span>
        </div>
        <button className="btn btn-ghost" onClick={() => onDelete(panel.id)} data-tip={tip.remove} aria-label={tip.remove}>
          <FiTrash2 size={16} />
        </button>
      </div>
      
      {isEditing ? (
        <div className="panel-edit">
          <textarea
            className="input textarea"
            value={editScene}
            onChange={(e) => setEditScene(e.target.value)}
            data-tip={tip.scene}
            placeholder="Scene description..."
            rows={3}
          />
          <textarea
            className="input textarea"
            value={editDialogue}
            onChange={(e) => setEditDialogue(e.target.value)}
            data-tip={tip.dialogue}
            placeholder="Dialogue..."
            rows={2}
          />
          <div className="flex gap-sm mt-sm">
            <button className="btn btn-primary" onClick={handleSave} data-tip={tip.save}>
              <FiCheck size={14} /> Save
            </button>
            <button className="btn btn-secondary" onClick={() => setIsEditing(false)} data-tip={tip.cancel}>
              <FiX size={14} /> Cancel
            </button>
          </div>
        </div>
      ) : (
        <div className="panel-content">
          <div className="scene-text">
            <strong>Scene:</strong> {panel.scene || 'No description'}
          </div>
          {panel.dialogue && (
            <div className="dialogue-text">
              <strong>Dialogue:</strong> {panel.dialogue}
            </div>
          )}
          {panel.characters.length > 0 && (
            <div className="characters-list">
              {panel.characters.map((char, i) => (
                <span key={i} className="badge">{char}</span>
              ))}
            </div>
          )}
          <button className="btn btn-ghost mt-sm" onClick={() => setIsEditing(true)} data-tip={tip.edit}>
            <FiEdit2 size={14} /> Edit
          </button>
        </div>
      )}
    </div>
  );
}

export function StoryboardTab() {
  const { panels, setPanels, updatePanel, removePanel, settings } = useProjectStore();
  const projectId = useProjectStore(s => s.currentProject?.id ?? null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const selectedPanel = panels.find(p => p.id === selectedId) ?? defaultPreviewPanel(panels);
  const selectedIndex = selectedPanel ? panels.indexOf(selectedPanel) : -1;
  const { t } = useTranslation();
  const tip = useStoryboardTips();
  const [novelText, setNovelText] = useState('');
  const [detailLevel, setDetailLevel] = useState(settings.defaults.detailLevel);
  const [isGenerating, setIsGenerating] = useState(false);
  const storyImport = useStoryImport(novelText, setNovelText);
  const [showWriterPrompt, setShowWriterPrompt] = useState(false);

  const sensors = useSensors(
    useSensor(PointerSensor),
    useSensor(KeyboardSensor, {
      coordinateGetter: sortableKeyboardCoordinates,
    })
  );

  const handleGenerate = async () => {
    if (!novelText.trim()) return;
    
    setIsGenerating(true);
    try {
      const data = await api.post<{ error?: string; panels?: unknown[] }>('/api/storyboard/generate', {
        json: {
          text: novelText,
          detail_level: detailLevel,
          endpoint: settings.api.endpoint,
          api_key: settings.api.api_key,
          model: settings.api.model,
          temperature: settings.api.temperature,
          thinking: settings.api.thinking,
        },
      });
      console.log('API Response:', data);
      
      if (data.error) {
        alert('Error: ' + data.error);
      }
      
      if (data.panels && data.panels.length > 0) {
        const llmPanels = (data.panels ?? []) as Array<{ scene?: string; characters?: string[]; dialogue?: string; shot?: string }>;
        const newPanels = llmPanels.map((p, idx: number) => ({
          id: `panel_${Date.now()}_${idx}`,
          order: idx,
          scene: p.scene || '',
          characters: p.characters || [],
          dialogue: p.dialogue || '',
          ...(p.shot ? { shot: p.shot } : {}),     // a writer's script read panel for panel
          prompt: {},
        }));
        setPanels(newPanels);
      } else {
        alert('No panels returned. Check console for details.');
      }
    } catch (error) {
      console.error('Generation failed:', error);
      alert('Request failed: ' + error);
    } finally {
      setIsGenerating(false);
    }
  };

  const handleDragEnd = (event: DragEndEvent) => {
    const { active, over } = event;
    if (over && active.id !== over.id) {
      const oldIndex = panels.findIndex((p) => p.id === active.id);
      const newIndex = panels.findIndex((p) => p.id === over.id);
      setPanels(arrayMove(panels, oldIndex, newIndex).map((p, i) => ({ ...p, order: i })));
    }
  };

  const handleAddPanel = () => {
    const newPanel: Panel = {
      id: `panel_${Date.now()}`,
      order: panels.length,
      scene: '',
      characters: [],
      dialogue: '',
      prompt: {},
    };
    setPanels([...panels, newPanel]);
  };

  const handleUpdatePanel = (id: string, updates: Partial<Panel>) => {
    updatePanel(id, updates);
  };

  return (
    <div className="storyboard-tab">
      <div className="input-section" data-tour="storyboard-input">
        <textarea
          className={`input textarea novel-input${storyImport.dragOver ? ' drag-over' : ''}`}
          value={novelText}
          onChange={(e) => setNovelText(e.target.value)}
          {...storyImport.dropProps}
          data-tip={tip.story}
          placeholder={t.storyboard.inputPlaceholder}
          rows={8}
        />
        <div className="flex items-center justify-between mt-md">
          <div className="precision-control" data-tour="storyboard-detail" data-tip={tip.detail}>
            <div className="flex items-center gap-md">
              <span className="text-sm text-secondary">{t.storyboard.detailLevel}:</span>
              <input
                type="range"
                className="slider"
                min={1}
                max={5}
                value={detailLevel}
                onChange={(e) => setDetailLevel(Number(e.target.value))}
              />
              <div className="precision-labels">
                <span>{t.storyboard.abstract}</span>
                <span>{t.storyboard.detailed}</span>
              </div>
            </div>
            <div className="panel-count-hint text-sm text-muted">
              {detailLevel === 1 ? '~1-2' : detailLevel === 2 ? '~3-4' : detailLevel === 3 ? '~5-6' : detailLevel === 4 ? '~7-8' : '~10+'} panels
            </div>
          </div>
          <div className="flex items-center gap-sm">
            {hasWriterPrompt && (
              <button
                className="btn btn-ghost btn-icon"
                onClick={() => setShowWriterPrompt(true)}
                data-tip={tip.writerPrompt}
                aria-label={t.writerPrompt.title}
              >
                <FiFileText size={16} />
              </button>
            )}
            {storyImport.fileInput}
            <button
              className="btn btn-secondary"
              onClick={storyImport.open}
              disabled={isGenerating}
              data-tour="storyboard-import"
              data-tip={tip.importFile}
              style={{ whiteSpace: 'nowrap' }}
            >
              <FiUpload size={16} /> {t.storyboard.importFile}
            </button>
            <button 
              className="btn btn-primary" 
              data-tour="storyboard-generate"
              data-tip={tip.generate}
              onClick={handleGenerate}
              disabled={isGenerating || !novelText.trim()}
            >
              {isGenerating ? <span className="loading-spinner" /> : t.storyboard.generate}
            </button>
          </div>
        </div>
      </div>

      {showWriterPrompt && (
        <WriterPromptDialog hint={t.storyboard.writerPromptHint} copyTip={tip.copyWriterPrompt}
          onClose={() => setShowWriterPrompt(false)} />
      )}

      <div className={`storyboard-workspace mt-lg${selectedPanel ? ' has-preview' : ''}`}>
      {selectedPanel && (
        <PanelPreviewPane panel={selectedPanel} panelIndex={selectedIndex} projectId={projectId} />
      )}
      <div className="panels-section" data-tour="storyboard-panels">
        <div className="flex items-center justify-between mb-md">
          <h3>Storyboard Panels ({panels.length})</h3>
          <button className="btn btn-secondary" onClick={handleAddPanel} data-tip={tip.addPanel}>
            <FiPlus size={16} /> {t.storyboard.addPanel}
          </button>
        </div>

        {panels.length === 0 ? (
          <div className="empty-state">
            <FiFileText size={48} />
            <h3>{t.storyboard.noPanels}</h3>
            <p>{t.storyboard.noPanelsDesc}</p>
          </div>
        ) : (
          <DndContext
            sensors={sensors}
            collisionDetection={closestCenter}
            onDragEnd={handleDragEnd}
          >
            <SortableContext items={panels.map(p => p.id)} strategy={verticalListSortingStrategy}>
              <div className="panels-grid" role="listbox" aria-label={t.storyboard.panels}>
                {panels.map((panel, index) => (
                  <SortablePanel
                    key={panel.id}
                    panel={panel}
                    index={index}
                    selected={panel.id === selectedPanel?.id}
                    onSelect={setSelectedId}
                    onUpdate={handleUpdatePanel}
                    onDelete={removePanel}
                  />
                ))}
              </div>
            </SortableContext>
          </DndContext>
        )}
      </div>
      </div>

      <style>{`
        .novel-input {
          width: 100%;
          min-height: 200px;
        }
        .novel-input.drag-over {
          outline: 2px dashed var(--accent-primary);
          outline-offset: 2px;
        }
        .precision-control {
          display: flex;
          align-items: center;
          gap: var(--space-md);
        }
        .precision-control .slider {
          width: 200px;
        }
        .precision-labels {
          display: flex;
          justify-content: space-between;
          width: 200px;
          font-size: 11px;
          color: var(--text-muted);
        }
        .panel-card {
          margin-bottom: var(--space-md);
        }
        .panel-header {
          display: flex;
          justify-content: space-between;
          align-items: center;
          margin-bottom: var(--space-md);
        }
        .panel-number {
          display: flex;
          align-items: center;
          gap: var(--space-sm);
        }
        .drag-handle {
          cursor: grab;
          color: var(--text-muted);
          padding: var(--space-xs);
        }
        .drag-handle:active {
          cursor: grabbing;
        }
        .scene-text {
          margin-bottom: var(--space-sm);
          color: var(--text-primary);
        }
        .dialogue-text {
          font-style: italic;
          color: var(--text-secondary);
          margin-bottom: var(--space-sm);
        }
        .characters-list {
          display: flex;
          flex-wrap: wrap;
          gap: var(--space-xs);
          margin-bottom: var(--space-sm);
        }
        .panel-edit textarea {
          margin-bottom: var(--space-sm);
          width: 100%;
        }
        .panels-grid {
          display: flex;
          flex-direction: column;
          gap: var(--space-md);
        }
        .panel-card {
          cursor: pointer;
          border-width: 1px;
        }
        .panel-card:focus-visible {
          outline: 2px solid var(--accent-primary);
          outline-offset: 2px;
        }
        .panel-card.selected {
          border-color: var(--accent-primary);
          box-shadow: 0 0 0 1px var(--accent-primary), var(--shadow-elevated);
        }
        .panel-card textarea {
          cursor: text;
        }
        .storyboard-workspace {
          display: flex;
          flex-direction: column;
          gap: var(--space-md);
        }
        .sb-preview {
          padding: var(--space-md);
        }
        .sb-preview:hover {
          box-shadow: none;
        }
        .sb-preview-header {
          display: flex;
          align-items: center;
          gap: var(--space-sm);
        }
        .sb-preview-header h4 {
          margin: 0;
          flex: 1;
          font-size: 14px;
        }
        .sb-preview-toggle {
          padding: var(--space-xs);
        }
        .sb-preview-body {
          display: flex;
          flex-direction: column;
          gap: var(--space-sm);
          margin-top: var(--space-md);
        }
        .sb-preview.collapsed .sb-preview-body {
          display: none;
        }
        .sb-preview-meta {
          display: flex;
          align-items: baseline;
          justify-content: space-between;
          gap: var(--space-sm);
          color: var(--text-primary);
        }
        .sb-preview-pagename {
          overflow: hidden;
          text-overflow: ellipsis;
          white-space: nowrap;
        }
        .sb-preview-page {
          position: relative;
          width: 100%;
          max-width: 420px;
          margin: 0 auto;
          background: var(--bg-tertiary);
          border: 1px solid var(--border-default);
          border-radius: var(--radius-sm);
          overflow: hidden;
        }
        .sb-preview-page img {
          display: block;
          width: 100%;
          height: 100%;
          object-fit: contain;
        }
        .sb-preview-frame {
          position: absolute;
          box-sizing: border-box;
          border: 3px solid var(--info);
          box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.8), 0 0 0 9999px rgba(0, 0, 0, 0.18);
          pointer-events: none;
        }
        .sb-preview-art {
          display: block;
          width: 100%;
          max-width: 420px;
          max-height: 60vh;
          margin: 0 auto;
          object-fit: contain;
          border-radius: var(--radius-sm);
          background: var(--bg-tertiary);
        }
        .sb-preview-actions {
          display: flex;
          flex-wrap: wrap;
          gap: var(--space-sm);
        }
        .sb-spin {
          animation: spin 1s linear infinite;
        }
        @media (prefers-reduced-motion: reduce) {
          .sb-spin { animation: none; }
        }
        .sb-preview-rebuild-error {
          margin: 0;
          font-size: 12px;
          color: var(--error);
        }
        .sb-preview-warnings {
          margin: 0;
          padding-left: 1.2em;
          font-size: 12px;
          color: var(--text-muted);
        }
        .sb-preview-note {
          margin: 0;
          font-size: 12px;
          color: var(--text-muted);
        }
        .sb-preview-status {
          margin: 0;
          text-align: center;
        }
        .sb-preview-empty {
          display: flex;
          flex-direction: column;
          align-items: center;
          gap: var(--space-sm);
          padding: var(--space-lg) var(--space-md);
          text-align: center;
          color: var(--text-muted);
        }
        .sb-preview-empty strong {
          color: var(--text-secondary);
        }
        .sb-preview-empty p {
          margin: 0;
          font-size: 13px;
        }
        .sb-preview-error {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: var(--space-sm);
          color: var(--error);
        }
        @media (min-width: 1200px) {
          .storyboard-workspace.has-preview {
            display: grid;
            grid-template-columns: minmax(0, 1fr) minmax(320px, 420px);
            align-items: start;
            gap: var(--space-lg);
          }
          .storyboard-workspace.has-preview .sb-preview {
            grid-column: 2;
            grid-row: 1;
            position: sticky;
            top: var(--space-md);
            max-height: calc(100vh - 2 * var(--space-md));
            overflow-y: auto;
          }
          .storyboard-workspace.has-preview .panels-section {
            grid-column: 1;
            grid-row: 1;
          }
          .sb-preview-toggle {
            display: none;
          }
          .sb-preview.collapsed .sb-preview-body {
            display: flex;
          }
        }
      `}</style>
    </div>
  );
}
