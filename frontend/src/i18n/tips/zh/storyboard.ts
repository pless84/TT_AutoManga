// Chinese tooltip text for ../storyboard.ts; `typeof en` makes it carry every key.
import type en from '../storyboard';

const zh: typeof en = {
  story: '粘贴一章或几段文字，或把 .md/.txt 文件拖到这里，AI 会把它拆成分镜。',
  detail: '向左分镜更少更概括，向右更多更细致。漫画脚本（PAGE / PANEL / VISUAL）会逐格读入，不受此设置影响。',
  generate: '用 设置 → API 中的 AI 模型拆分文本，会替换当前分镜。',
  writerPrompt: '显示一段给 ChatGPT、Claude 等 AI 的提示词，让它把故事写成分镜容易读懂的漫画脚本',
  copyWriterPrompt: '把提示词复制到剪贴板',
  importFile: '把 .md 或 .txt 文件载入文本框（支持 UTF-8、UTF-16、GBK），也可以直接拖到文本框里。',
  addPanel: '在末尾添加一个空白分镜，自己填写',
  drag: '拖动调整分镜顺序',
  remove: '删除这个分镜',
  edit: '编辑画面和台词',
  scene: '画面内容：地点、人物、动作',
  dialogue: '一行一个气泡。写成“名字：台词”标明说话的人。',
  save: '保存修改',
  cancel: '放弃修改',
  select: '点击后在预览中查看这个分镜所在的页面',
  openInComposer: '在编辑器中打开这一页，调整画框和气泡',
  rebuildPage: '按当前台词重新给这一页排气泡。画框、图片和音效字保持不变，气泡会被替换。',
  togglePreview: '显示或隐藏页面预览',
  retry: '重新加载页面',
};

export default zh;
