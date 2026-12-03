import { tipsHook } from '../../hooks/useTips';

// Tooltip text for the Settings tab, keyed by control. Shown on hover/keyboard
// focus by components/tooltip/TooltipLayer via a data-tip attribute.
// The Chinese text is in zh/settings.ts (loaded with the zh translations).
const en = {
  reset: 'Put every setting back to its default (you are asked to confirm)',
  save: 'Save all changes on this page. Nothing applies until you save.',
  // text AI (LLM)
  endpoint: 'Address of an OpenAI-compatible API. It must end in /v1, e.g. a local LM Studio server or a cloud provider.',
  apiKey: 'Secret key for that API. Stored on the server and shown masked; leave it as is to keep the saved key.',
  showKey: 'Show or hide the key you are typing',
  model: 'Model name as the API knows it. Leave empty to use the server\'s default model.',
  visionModel: 'A model on this API that can see pictures. It tells the characters of a panel apart when new pages are built. Empty turns it off.',
  thinking: 'Let models that support it reason step by step first: often better panels, but slower.',
  temperature: 'Creativity: low (0–0.5) is consistent and literal, high (1+) is more varied and surprising.',
  maxTokens: 'Longest answer the model may write. Raise it if long stories come back cut off.',
  storyboardPreset: 'Load a saved instruction set for splitting stories into panels',
  storyboardPresetSave: 'Save the instructions below as a named preset to switch back to later',
  storyboardPresetDelete: 'Delete the preset that matches the instructions below',
  storyboardSystemPrompt: 'Instructions the AI follows when splitting a story into panels. Empty uses the built-in ones.',
  promptPreset: 'Load a saved instruction set for writing image prompts',
  promptPresetSave: 'Save the instructions below as a named preset to switch back to later',
  promptPresetDelete: 'Delete the preset that matches the instructions below',
  promptSystemPrompt: 'Instructions the AI follows when turning a panel into an image prompt (Prompt Lab). Empty uses the built-in ones.',
  // image generator (SwarmUI)
  swarmAddress: 'Where SwarmUI runs, usually http://127.0.0.1:7801',
  llmTest: 'Send one tiny request with the endpoint, key and model above (saved or not) and show the answer',
  swarmTest: 'Check that SwarmUI answers at this address',
  swarmPreset: 'Load a saved set of model, size, steps, LoRAs and prompt suffix. Changing any of them switches back to Custom.',
  swarmPresetSave: 'Save the current model, size, steps, LoRAs and suffix as a named preset',
  swarmPresetDelete: 'Delete the selected preset (the current values stay)',
  swarmModel: 'SwarmUI model name used for every picture unless a request picks another',
  sampler: 'The method that turns noise into a picture. Euler a and DPM++ 2M are good defaults.',
  steps: 'Refinement passes per picture: more is more detailed but slower. 20–30 is typical.',
  cfg: 'How strictly the picture follows the prompt. 5–8 is typical; too high looks harsh and overcooked.',
  aspect: 'Picture size in pixels. Match your model (SDXL likes about 1024 px) and your panel shape.',
  loraName: 'LoRA name as SwarmUI lists it. A LoRA is a small add-on that teaches a style or character.',
  loraWeight: 'LoRA strength: 0.6–1 is typical, negative values push away from it',
  loraRemove: 'Remove this LoRA',
  loraAdd: 'Add a LoRA used for every picture',
  promptSuffix: 'Added to the end of every image prompt: quality tags, style words or <lora:…> activations',
  // IP-Adapter (character sheets)
  ipadapterPreset: 'IP-Adapter model used when a character sheet guides a solo panel. Default: PLUS (high strength).',
  ipadapterWeightType: '"Prompt is more important" (default) keeps the scene and inking; "standard" copies the sheet harder.',
  ipadapterEnd: 'When the sheet stops guiding, as a share of the steps. Default 70%; lower keeps more of the scene.',
  // LoRA training
  trainingHost: 'The training machine as user@host, reached over ssh with key login',
  trainingToolkitDir: 'Folder of ai-toolkit on the training machine',
  trainingPython: 'Python used to run ai-toolkit there, relative to its folder or absolute',
  trainingBaseModel: 'Full path on the training machine to the SDXL model the LoRA is trained on',
  trainingLoraFolder: 'Subfolder of SwarmUI\'s Models/Lora where finished LoRAs are put',
  trainingResolution: 'Image sizes to train at. Keep 1024 off on an 8 GB GPU: it runs out of memory.',
  trainingSampling: 'Make preview pictures during training. Leave off on an 8 GB GPU: it can crash the job.',
  trainingCacheText: 'Encode the captions once before training instead of at every step. Saves time.',
  // defaults
  language: 'Language of the app',
  detailLevel: 'Starting position of the Storyboard detail slider: 1 = few panels, 5 = many',
  exportQuality: 'Page resolution for every PDF, ZIP and image export. Higher looks sharper but makes bigger, slower files. Print suits paper.',
  autoSave: 'The Composer saves 2 s after you stop editing. While you keep editing without a pause, it still saves at least this often.',
  // content rating
  defaultRating: 'Rating for comics that set none. Mature allows adult content only when every character is a known adult.',
  // access
  currentPassword: 'Your current password, to confirm it is you',
  newPassword: 'At least 8 characters. Changing it signs out every other device.',
  confirmPassword: 'Type the new password again',
  changePassword: 'Set the new password. Every other signed-in device is signed out.',
  signOut: 'Sign this browser out',
  signOutAll: 'Sign out every device and browser that is signed in',
  removeEmail: 'Stop this Google account from signing in. Its open sessions end at once.',
  addEmailField: 'A Google account address allowed to sign in',
  addEmail: 'Allow this Google account to sign in',
  passwordLogin: 'Allow signing in with the password from other machines. Local use always works, so you cannot lock yourself out.',
};

export default en;

/** This file's tips in the current language. */
export const useSettingsTips = tipsHook('settings', en);
