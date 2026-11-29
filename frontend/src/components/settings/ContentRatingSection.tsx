import { useTranslation } from '../../hooks/useTranslation';
import { useSettingsTips } from '../../i18n/tips/settings';
import type { ContentRating } from '../../types';

/** Settings → Content rating: the default rating (settings.content.defaultRating). */
export function ContentRatingSection({ defaultRating, setDefaultRating }: { defaultRating: ContentRating; setDefaultRating: (v: ContentRating) => void }) {
  const { t } = useTranslation();
  const tip = useSettingsTips();

  return (
    <div className="settings-section card">
      <h4>{t.settings.contentTitle}</h4>
      <p className="text-sm text-secondary mb-md">{t.settings.contentHint}</p>
      <div className="form-row">
        <div className="form-group">
          <label htmlFor="content-default-rating">{t.settings.defaultRating}</label>
          <select data-tip={tip.defaultRating}
            id="content-default-rating"
            className="input select"
            value={defaultRating}
            onChange={(e) => {
              const v = e.target.value === 'mature' ? 'mature' : 'sfw';
              if (v === 'mature' && !confirm(t.settings.matureConfirm)) return;
              setDefaultRating(v);
            }}
          >
            <option value="sfw">{t.settings.ratingSfw}</option>
            <option value="mature">{t.settings.ratingMature}</option>
          </select>
        </div>
      </div>
      <p className="text-sm text-secondary mt-sm">{t.settings.contentRules}</p>
    </div>
  );
}
