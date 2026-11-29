import { tipsHook } from '../../hooks/useTips';

// Tooltip text shared across the app (page header, sidebar), keyed by control.
// Shown on hover/keyboard focus by components/tooltip/TooltipLayer via a
// data-tip attribute. The Chinese text is in zh/common.ts (loaded with the zh translations).
const en = {
  tour: 'Show a quick guided tour of this tab',
};

export default en;

/** This file's tips in the current language. */
export const useCommonTips = tipsHook('common', en);
