// The prompt to paste into a story-writer AI (Story step, "Prompt for a writer AI").
// One copy, in docs/STORY_WRITER_PROMPT.md: the ````text block there.
import doc from '../../../../docs/STORY_WRITER_PROMPT.md?raw';

/** The ````text block of the doc, or '' when there is none. */
export function promptFromDoc(md: string): string {
  const m = md.replace(/\r\n/g, '\n').match(/^````text\n([\s\S]*?)\n````$/m);
  return m ? m[1] : '';
}

export const STORY_WRITER_PROMPT = promptFromDoc(doc);
