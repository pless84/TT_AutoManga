// Swapping the people in a pasted story for characters from the library
// (Story step of the Create wizard).

const CJK = /[぀-ヿ㐀-鿿豈-﫿가-힯]/;

/** Capitalised words that are not names (sentence starters, pronouns, ...). */
const NOT_NAMES = new Set([
  'a', 'an', 'the', 'and', 'but', 'or', 'so', 'yet', 'if', 'then', 'when', 'while', 'as', 'at', 'by',
  'for', 'from', 'in', 'into', 'of', 'on', 'to', 'with', 'without', 'after', 'before', 'until', 'because',
  'i', 'me', 'my', 'we', 'our', 'you', 'your', 'he', 'him', 'his', 'she', 'her', 'it', 'its', 'they',
  'them', 'their', 'this', 'that', 'these', 'those', 'there', 'here', 'what', 'who', 'why', 'how',
  'where', 'which', 'yes', 'no', 'not', 'oh', 'ok', 'okay', 'hey', 'well', 'now', 'just', 'all',
  'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve',
  'twenty', 'hundred', 'first', 'second', 'third', 'last', 'next', 'some', 'every', 'each', 'once', 'later', 'meanwhile', 'suddenly', 'finally',
  'chapter', 'part', 'page', 'panel', 'scene', 'episode', 'act', 'prologue', 'epilogue', 'end', 'note',
  'caption', 'narration', 'narrator', 'sfx', 'title', 'mr', 'mrs', 'ms', 'dr', 'sir', 'lady', 'lord',
  'monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday',
  'january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october',
  'november', 'december', 'god', 'ext', 'int',
  // script and camera directions: "Panel 2 (Medium):", "Close-Up", "frame left"
  'wide', 'medium', 'close', 'closeup', 'extreme', 'splash', 'establishing', 'shot', 'shots', 'angle',
  'pov', 'insert', 'cut', 'pan', 'zoom', 'overhead', 'aerial', 'full', 'long', 'tight', 'low', 'high',
  'exterior', 'interior', 'inside', 'outside', 'left', 'right', 'center', 'centre', 'top', 'bottom',
  'foreground', 'background', 'frame', 'camera', 'beat', 'silent', 'reaction', 'montage', 'flashback',
  'transition', 'continued', 'cont', 'fade', 'still', 'day', 'night', 'morning', 'evening', 'dawn', 'dusk',
  'am', 'pm', 'acts', 'pages', 'panels', 'scenes',
  // header fields above a story: "Runtime: 8 pages", "Genre: drama"
  'runtime', 'genre', 'tone', 'rating', 'setting', 'settings', 'logline', 'synopsis', 'summary', 'length',
  'format', 'theme', 'themes', 'characters', 'cast', 'location', 'locations', 'time', 'date', 'author',
  'writer', 'status', 'notes', 'style', 'mood', 'audience', 'accessible', 'accessibility', 'words',
  'draft', 'version', 'language', 'pov', 'tags', 'warnings', 'content', 'premise', 'subtitle',
  // a writer's script: "VISUAL: ...", "SFX: ...", "TEXT: ...", "ISSUE: #1"
  'visual', 'visuals', 'description', 'action', 'fx', 'sound', 'text', 'screen', 'sign',
  'message', 'box', 'issue', 'artist', 'letterer', 'series',
  // devices that "speak" in a script: "PHONE: where are you?"
  'phone', 'radio', 'tv', 'intercom', 'speaker', 'loudspeaker', 'pa', 'voicemail', 'laptop', 'computer',
  'notification', 'email', 'monitor',
]);

const escape = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

/** "a customer", "the Subaru", "her Subaru": what follows these is a thing or a role */
const DETERMINER = 'a|an|the|her|his|my|your|their|our|its|this|that|these|those|another|every|each|some|any';

/** "Marcus's" → "Marcus", "He's" / "I've" → "He" / "I": the word without
 *  its possessive or contraction ending. */
const CLITIC = /['’](?:s|ve|ll|d|re|m|t)$/i;
const bare = (word: string) => word.replace(CLITIC, '');

/** "Name: line", also with a script's tags: "MAYA (O.S.): line" */
const SPEAKER = /^[\s>*_-]*([^\s:：*_"“”()[\]]{1,24})[*_]*(?:\s*\([^)\n]{0,24}\))?\s*[:：]/;
/** a capitalised word; a capital and a hyphen ("T-shirt", "X-ray") is not one */
const WORD = /\p{Lu}(?:\p{Ll}[\p{Ll}\p{M}'’-]*)?\p{Ll}/gu;
/** a word written in lowercase: "only", "sorry" */
const LOWER_WORD = /(?<![\p{L}\p{M}'’-])\p{Ll}[\p{Ll}\p{M}'’-]*/gu;
/** what may sit between a sentence's end and the next word: quotes (straight
 *  or curly, opening or closing), brackets, emphasis marks, spaces */
const OPENERS = /["“”'‘’«»()[\]*_\s]+$/;

/** A heading ("# Part One", "## Page 10 — No Scoreboard") or a Title Case
 *  line of at most 12 words without a sentence break ("The Space Between
 *  Us — Complete Script"): its capitals say nothing about names. */
function isHeading(line: string): boolean {
  if (/^\s*#/.test(line)) return true;
  const words = line.match(/\p{L}[\p{L}\p{M}'’-]*/gu) || [];
  // short, and no sentence inside: prose full of names is not a title
  if (words.length < 3 || words.length > 12 || /[.!?…]["”’)]*\s/.test(line)) return false;
  const caps = words.filter(w => /^\p{Lu}/u.test(w)).length;
  return caps / words.length >= 0.6;
}

/**
 * The people a story seems to be about, most frequent first: speakers of
 * "Name: line" / "Name：台词" lines, plus capitalised words that recur and
 * appear at least once mid-sentence (so "The" or "Later" don't count).
 * A word the story also writes in lowercase ("only", "sorry") counts only
 * when it is capitalised mid-sentence more than twice as often (so "Will"
 * the person survives "I will").
 */
export function storyNames(text: string, max = 12): string[] {
  const counts = new Map<string, { name: string; n: number; score: number }>();
  const add = (word: string, score: number) => {
    const name = bare(word);
    const k = name.toLowerCase();
    if ((name.length < 2 && !CJK.test(name)) || NOT_NAMES.has(k) || /^\d/.test(name)) return;
    const e = counts.get(k) || { name, n: 0, score: 0 };
    e.n++;
    e.score += score;
    counts.set(k, e);
  };

  const midSentence = new Map<string, number>();
  const speakers = new Set<string>();
  const lower = new Map<string, number>();
  for (const m of text.matchAll(LOWER_WORD)) {
    const k = bare(m[0]);
    lower.set(k, (lower.get(k) || 0) + 1);
  }
  // `code` spans (file names like `The_Space_Between_Us.cbz`) are not prose
  for (const line of text.replace(/`[^`\n]*`/g, ' ').split(/\r?\n/)) {
    const sp = line.match(SPEAKER);
    if (sp) {
      add(sp[1], 3);
      speakers.add(bare(sp[1]).toLowerCase());
    }
    const heading = isHeading(line);
    for (const m of line.matchAll(WORD)) {
      const before = line.slice(0, m.index).replace(OPENERS, '');
      if (!heading && before && !/[.!?…:：—–-]$/.test(before)) {
        const k = bare(m[0]).toLowerCase();
        midSentence.set(k, (midSentence.get(k) || 0) + 1);
      }
      if (!(sp && m.index! <= line.indexOf(sp[1]))) add(m[0], 1);
    }
  }
  // a word seen more often right after "a" / "the" / "her" ... than as a name mid-sentence is a thing or a role
  // ("the Subaru", "a customer" ... "CUSTOMER: Two lattes"), not a person; "a jade pendant" once doesn't undo Jade
  const plain = text.replace(/`[^`\n]*`/g, ' ');
  const thingLike = (name: string) => {
    const re = new RegExp(`(?<![\\p{L}\\p{N}_])(?:${DETERMINER})\\s+(${escape(name)})(?![\\p{L}\\p{N}_])`, 'giu');
    const hits = [...plain.matchAll(re)];
    const capitalised = hits.filter(m => /^\p{Lu}/u.test(m[1])).length;
    const asName = (midSentence.get(name.toLowerCase()) || 0) - capitalised;
    return hits.length > Math.max(0, asName);
  };
  const nameLike = (k: string) => {
    const mid = midSentence.get(k) || 0;
    const low = lower.get(k) || 0;
    return mid > 0 && (low === 0 || mid > 2 * low);
  };

  return [...counts.values()]
    .filter(e => {
      const k = e.name.toLowerCase();
      if (thingLike(e.name)) return false;
      if (speakers.has(k)) return e.score >= 3;
      return e.n >= 2 && nameLike(k);
    })
    .sort((a, b) => b.score - a.score)
    .slice(0, max)
    .map(e => e.name);
}


/**
 * Replaces every name in `swaps` (from → to) at once, so swapping two people
 * works. Whole words only (CJK names: anywhere), case-insensitive; a name
 * written in capitals ("ANNA:") gets its replacement in capitals.
 */
export function swapNames(text: string, swaps: Record<string, string>): string {
  const pairs = Object.entries(swaps)
    .map(([from, to]) => [from.trim(), to.trim()] as const)
    .filter(([from, to]) => from && to && from.toLowerCase() !== to.toLowerCase());
  if (!pairs.length) return text;
  const lookup = new Map(pairs.map(([from, to]) => [from.toLowerCase(), to]));
  const alts = pairs
    .map(([from]) => from)
    .sort((a, b) => b.length - a.length)
    .map(from => CJK.test(from) ? escape(from) : `(?<![\\p{L}\\p{N}_])${escape(from)}(?![\\p{L}\\p{N}_])`);
  return text.replace(new RegExp(alts.join('|'), 'giu'), match => {
    const to = lookup.get(match.toLowerCase()) ?? match;
    const upper = match.length > 1 && match === match.toUpperCase() && match !== match.toLowerCase();
    return upper ? to.toUpperCase() : to;
  });
}
