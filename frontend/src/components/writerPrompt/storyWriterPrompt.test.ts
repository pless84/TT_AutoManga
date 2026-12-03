import { describe, expect, it } from 'vitest';
import { promptFromDoc, STORY_WRITER_PROMPT } from './storyWriterPrompt';

describe('story-writer prompt', () => {
  it('is the text block of docs/STORY_WRITER_PROMPT.md', () => {
    expect(STORY_WRITER_PROMPT).toMatch(/^Write a comic script for/);
    expect(STORY_WRITER_PROMPT).toContain('CAST\n- NAME (age): Woman|Man');
    expect(STORY_WRITER_PROMPT).toMatch(/11\. Describe each character's look the same way every time they appear\.$/);
    expect(STORY_WRITER_PROMPT).not.toContain('````');
  });
  it('is empty without a text block', () => {
    expect(promptFromDoc('# no prompt here')).toBe('');
    expect(promptFromDoc('intro\r\n````text\r\nHello\r\n````\r\n')).toBe('Hello');
  });
});
