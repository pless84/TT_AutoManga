import { useState, useEffect } from 'react';
import { useProjectStore } from '../../store/projectStore';
import { useTranslation } from '../../hooks/useTranslation';
import type { Panel } from '../../types';
import { tagsText } from '../prompt/promptTags';
import { api, ApiError, errorMessage } from '../../api/client';
import type { ImageStatus } from './assetTypes';

/** The generated view's data: per-panel status and error, the SwarmUI probe, upload and generate. */
export function usePanelGeneration(viewMode: 'generated' | 'archive', currentFolder: string | null) {
  const { panels, updatePanelImage, settings, currentProject, promptMode, generatingPanels, startGenerating, stopGenerating } = useProjectStore();
  const { t } = useTranslation();
  const [panelStatuses, setPanelStatuses] = useState<Record<string, ImageStatus>>({});
  const [panelErrors, setPanelErrors] = useState<Record<string, string>>({});
  const [swarmUIConnected, setSwarmUIConnected] = useState<boolean | null>(null);

  useEffect(() => {
    checkSwarmUIConnection();
  }, [viewMode, currentFolder]);

  const checkSwarmUIConnection = async () => {
    try {
      const data = await api.get<{ connected: boolean }>('/api/assets/swarmui/test');
      setSwarmUIConnected(data.connected);
    } catch {
      setSwarmUIConnected(false);
    }
  };

  const getPromptForPanel = (panel: Panel): string => {
    const tags = tagsText(panel.prompt.tags);
    if (promptMode === 'tags' && tags) return tags;
    return panel.prompt.turbo || panel.scene;
  };

  // Upload to the asset store (not a data URL in the project). With a saved
  // project the server also binds the image to the panel.
  const handleUpload = async (panelId: string, file: File) => {
    const form = new FormData();
    form.append('file', file);
    try {
      let url: string | undefined;
      if (currentProject?.id) {
        const data = await api.post<{ image?: string } | null>(
          `/api/assets/upload/${encodeURIComponent(currentProject.id)}/${encodeURIComponent(panelId)}`, { form });
        if (!data?.image) throw new Error('no image url in response');
        url = data.image;
      } else {
        form.append('kind', 'upload');
        const data = await api.post<{ url?: string } | null>('/api/assets/file', { form });
        if (!data?.url) throw new Error('no url in response');
        url = data.url;
      }
      updatePanelImage(panelId, url!);
      setPanelStatuses(prev => ({ ...prev, [panelId]: 'ready' }));
      setPanelErrors(prev => ({ ...prev, [panelId]: '' }));
    } catch (err) {
      console.error('panel upload failed:', err);
      setPanelStatuses(prev => ({ ...prev, [panelId]: 'error' }));
      setPanelErrors(prev => ({
        ...prev,
        [panelId]: `${t.assets.uploadFailed}${err instanceof Error ? ` (${err.message})` : ''}`,
      }));
    }
  };

  const handleGenerate = async (panelId: string) => {
    const panel = panels.find(p => p.id === panelId);
    if (!panel) return;
    if (generatingPanels.includes(panelId)) return;

    startGenerating(panelId);
    setPanelErrors(prev => ({ ...prev, [panelId]: '' }));

    try {
      const prompt = getPromptForPanel(panel);
      const negPrompt = panel.prompt.negativePrompt || 'low quality, blurry, distorted';
      const seed = panel.prompt.seed;
      console.log('[Generate] negative_prompt:', negPrompt, '| seed:', seed, '| panel.prompt:', panel.prompt);
      
      const removeBG = panel.prompt.removeBG || false;
      // an error status (e.g. 400 for a mature prompt that mentions a minor) lands in the catch
      const data = await api.post<{ success?: boolean; image?: string; notice?: string; error?: string }>('/api/assets/swarmui/generate', {
        json: {
          prompt,
          negative_prompt: negPrompt,
          seed,
          panel_id: panelId,
          project_id: currentProject?.id || 'default',
          swarmui_address: settings.swarmui.address,
          remove_background: removeBG,
        },
      });

      if (data.success && data.image) {
        updatePanelImage(panelId, data.image);
        setPanelStatuses(prev => ({ ...prev, [panelId]: 'ready' }));
        // a mature request forced SFW (a minor, or a character with no age)
        if (data.notice) console.info(`[Generate] ${panelId}: ${data.notice}`);
      } else {
        setPanelStatuses(prev => ({ ...prev, [panelId]: 'error' }));
        // detail: a refused request (HTTP 400, e.g. a mature prompt that mentions a minor)
        setPanelErrors(prev => ({ ...prev, [panelId]: data.error || 'Generation failed' }));
      }
    } catch (error) {
      console.error('Generation failed:', error);
      setPanelStatuses(prev => ({ ...prev, [panelId]: 'error' }));
      setPanelErrors(prev => ({ ...prev, [panelId]: error instanceof ApiError ? errorMessage(error) : String(error) }));
    } finally {
      stopGenerating(panelId);
    }
  };

  const handleGenerateAll = async () => {
    const ungenerated = panels.filter(p => !p.image && !generatingPanels.includes(p.id));
    for (const panel of ungenerated) {
      await handleGenerate(panel.id);
    }
  };

  return { panelStatuses, panelErrors, swarmUIConnected, handleUpload, handleGenerate, handleGenerateAll };
}
