import { Suspense, useEffect, useState } from 'react';
import { FiHelpCircle } from 'react-icons/fi';
import { Sidebar } from './components/layout/Sidebar';
import { TABS } from './tabs';
import { Tour } from './components/tour/Tour';
import { hasTour, isSeen } from './components/tour/tourLogic';
import { TooltipLayer } from './components/tooltip/TooltipLayer';
import { useCommonTips } from './i18n/tips/common';
import { useProjectStore } from './store/projectStore';
import { useTranslation } from './hooks/useTranslation';
import { api } from './api/client';
import type { AppSettings } from './types';
import './styles/globals.css';

function App() {
  const activeTab = useProjectStore(s => s.activeTab);
  const setSettings = useProjectStore(s => s.setSettings);
  const { t } = useTranslation();
  const tip = useCommonTips();
  // the tab whose tour is open; a tab's tour starts by itself on its first visit
  const [tourTab, setTourTab] = useState<string | null>(null);

  useEffect(() => {
    if (!hasTour(activeTab) || isSeen(activeTab)) return;
    // let the tab render (and fetch its lists) before pointing at things
    const id = window.setTimeout(() => setTourTab(activeTab), 700);
    return () => window.clearTimeout(id);
  }, [activeTab]);

  // the server's lettering fonts (data/fonts), so the Composer draws text the way the export does
  useEffect(() => {
    api.get<{ fonts: { family: string; url: string }[] }>('/api/fonts')
      .then(data => {
        const css = data.fonts.map(f => `@font-face { font-family: "${f.family}"; src: url("${f.url}"); }`).join('\n');
        if (!css) return;
        const style = document.createElement('style');
        style.dataset.userFonts = '';
        style.textContent = css;
        document.head.appendChild(style);
      })
      .catch(console.error);
  }, []);

  useEffect(() => {
    api.get<{ api: AppSettings['api']; swarmui: AppSettings['swarmui']; defaults: AppSettings['defaults']; language?: string }>('/api/settings/')
      .then(data => {
        setSettings({
          api: data.api,
          swarmui: data.swarmui,
          defaults: data.defaults,
          language: data.language || 'en',
        });
      })
      .catch(console.error);
  }, [setSettings]);

  const Tab = TABS[activeTab] ?? TABS.storyboard;

  const title = t.tabs[activeTab];
  const descriptions: Record<string, string> = {
    wizard: t.wizard.description,
    storyboard: t.storyboard.description,
    prompt: t.prompt.description,
    assets: t.assets.description,
    composer: t.composer.description,
    showcase: t.showcase.description,
    settings: t.settings.description,
    characters: t.characters.description,
    comics: t.comics.description,
  };
  const description = descriptions[activeTab] || t.storyboard.description;

  return (
    <div className="app-container">
      <Sidebar />
      <main className="main-content">
        <header className="content-header">
          <div className="content-header-row">
            <div>
              <h1>{title}</h1>
              <p>{description}</p>
            </div>
            {hasTour(activeTab) && (
              <button type="button" className="btn btn-ghost tour-help" data-tip={tip.tour}
                onClick={() => setTourTab(activeTab)}>
                <FiHelpCircle size={16} /> {t.tour.button}
              </button>
            )}
          </div>
        </header>
        <div className="content-body animate-fadeIn" key={activeTab}>
          <Suspense fallback={<div className="tab-loading" aria-busy="true"><span className="loading-spinner" /></div>}>
            <Tab />
          </Suspense>
        </div>
      </main>
      <TooltipLayer />
      {tourTab === activeTab && hasTour(activeTab) && (
        <Tour key={activeTab} tab={activeTab} onClose={() => setTourTab(null)} />
      )}
    </div>
  );
}

export default App;
