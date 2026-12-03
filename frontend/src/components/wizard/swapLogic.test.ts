import { describe, expect, it } from 'vitest';
import { storyNames, swapNames } from './swapLogic';

describe('storyNames', () => {
  it('finds recurring names and speakers, not sentence starters', () => {
    const story = `The rain fell on the bridge. Anna waited for Ben.
Later, Ben arrived late. The lanterns swayed and Anna smiled.
BEN: Sorry!
Kai: Who are you?`;
    const names = storyNames(story);
    expect(names).toEqual(expect.arrayContaining(['Anna', 'Ben', 'Kai']));
    expect(names).not.toContain('The');
    expect(names).not.toContain('Later');
  });
  it('reads CJK speakers', () => {
    expect(storyNames('小雪：快跑！\n李白：等等我。\n小雪：来不及了')).toEqual(['小雪', '李白']);
  });
  it('skips shot labels, directions, pronoun contractions; merges possessives', () => {
    const story = `ACT ONE: THE SLOW BURN
Page 1 — Establishing Shots
Panel 1 (Wide): Exterior of a gym. Still dark outside.
Panel 2 (Medium): Inside. Marcus, 48, sits on a bike. He's tired. Marcus's towel slips.
Panel 3 (Close-Up): Elena glances Left, then Right. She's smiling. I've seen Elena here.
Panel 4 (Wide): Frame Left, Marcus waves. Elena's bike is Right of his.`;
    expect(storyNames(story)).toEqual(['Marcus', 'Elena']);
  });
  it('keeps a one-character CJK speaker', () => {
    expect(storyNames('雪：快跑！\n雪：等等')).toEqual(['雪']);
  });
  it('skips sentence starters after curly closing quotes', () => {
    const story = `“Good.” See, Jack never listened. “Sorry,” Hellen said. “Only if you ask.”
“Is it late?” Jack asked. “Good.” See the bridge? Hellen nodded at Jack.
“Sorry.” Only Tiberius laughed. ‘Fine.’ Is that all, Tiberius? Hellen waved.`;
    const names = storyNames(story);
    expect(names).toEqual(expect.arrayContaining(['Jack', 'Hellen', 'Tiberius']));
    for (const w of ['Good', 'See', 'Sorry', 'Only', 'Is']) expect(names).not.toContain(w);
  });
  it('skips words the story also uses in lowercase', () => {
    const story = `The door was only half open. Jack was sorry, and the code was unknown.
Then Jack saw the Unknown sign; Hellen read Only Staff and the Sorry note.
Again Hellen saw an Unknown face, Only Staff, Sorry Folks, and Jack.`;
    const names = storyNames(story);
    expect(names).toEqual(expect.arrayContaining(['Jack', 'Hellen']));
    for (const w of ['Unknown', 'Only', 'Sorry']) expect(names).not.toContain(w);
  });
  it('keeps a name that is also a word when it is mostly capitalised', () => {
    const story = `Then Will ran. Anna called Will twice, and Will turned. I will wait, said Anna.`;
    expect(storyNames(story)).toEqual(expect.arrayContaining(['Will', 'Anna']));
  });
  it('skips header fields like "Runtime:" and "Genre:"', () => {
    const story = `Title: The Rain Bridge
Runtime: 8 pages
Genre: drama
Accessible: yes
Jack: Wait for me!
Hellen: Never.`;
    expect(storyNames(story)).toEqual(['Jack', 'Hellen']);
  });
  it('skips Title Case headings and number words', () => {
    const story = `# The Space Between Us — Complete Script
Part One · Five chapters, from \`The_Space_Between_Us.cbz\` and \`The_Space_Between_Us.pdf\`
## Chapter Five: The Space Between Us
Jack met Hellen. Later Jack waved at Hellen and Five friends cheered for Jack.`;
    expect(storyNames(story)).toEqual(['Jack', 'Hellen']);
  });
  it('reads a writer\'s script: VISUAL/CAPTION/SFX are not people, T-shirt is not a name, (O.S.) speakers are', () => {
    const story = `PAGE 1 (2 Panels)\\
PANEL 1\\
VISUAL: wide, Jade in a white T-shirt waits by the lift. Empty sky above her.\\
CAPTION: The ski village, last night of the holiday.\\
SFX: WHUMP\\
JADE: You came.\\
PANEL 2\\
VISUAL: close-up, Jade smiles towards Maya off-panel, her T-shirt soaked by the snow.\\
JADE: Next holiday, I'm coming back.\\
MAYA (O.S.): I'll keep your favourite slope ready.`;
    expect(storyNames(story)).toEqual(['Jade', 'Maya']);
  });
  it('skips devices, unnamed roles and things after "the" / "her"', () => {
    const story = `PANEL 1\\
VISUAL: wide, Jade parks her old Subaru outside the cafe. The Subaru steams in the cold.\\
PHONE: where are you?\\
JADE: On my way.\\
PANEL 2\\
VISUAL: medium, Maya serves a customer while Jade waits by the Subaru.\\
CUSTOMER: Two lattes, please.\\
CUSTOMER (O.S.): And a muffin.\\
MAYA: Coming up.`;
    expect(storyNames(story)).toEqual(['Jade', 'Maya']);
  });
  it('keeps a name the story once uses as a word ("a jade pendant")', () => {
    const story = `Jade lost a jade pendant on the bridge. Later Jade searched, and Maya helped Jade. Then Jade smiled.
MAYA: Here it is.`;
    expect(storyNames(story)).toEqual(expect.arrayContaining(['Jade', 'Maya']));
  });
  it('ignores a capitalised word seen only once', () => {
    expect(storyNames('Once upon a time, Mira walked home.')).toEqual([]);
  });
});

describe('swapNames', () => {
  it('replaces whole words only, keeping capitals', () => {
    expect(swapNames('Anna met Annabel. ANNA: hi! anna\'s hat', { Anna: 'Jade' }))
      .toBe('Jade met Annabel. JADE: hi! Jade\'s hat');
  });
  it('swaps two people at once', () => {
    expect(swapNames('Anna hugs Ben.', { Anna: 'Ben', Ben: 'Anna' })).toBe('Ben hugs Anna.');
  });
  it('replaces CJK names anywhere', () => {
    expect(swapNames('小雪：快跑！小雪跑了', { 小雪: '玉儿' })).toBe('玉儿：快跑！玉儿跑了');
  });
  it('leaves the text alone without swaps', () => {
    expect(swapNames('Anna', { Anna: '', Ben: 'Kai' })).toBe('Anna');
  });
});
