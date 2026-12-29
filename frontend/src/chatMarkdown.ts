import MarkdownIt from "markdown-it";
import katex from "katex";

// No model-supplied HTML, remote images, local links or trusted TeX commands.
const md = new MarkdownIt({html:false, breaks:true, maxNesting:30});
const safeLink = md.validateLink.bind(md);
md.validateLink = url => /^https?:\/\//i.test(url) && safeLink(url);
md.disable("image");
md.renderer.rules.link_open = (tokens, i, options, _env, renderer) => {
  tokens[i].attrSet("target", "_blank");
  tokens[i].attrSet("rel", "noopener noreferrer nofollow");
  return renderer.renderToken(tokens,i,options);
};
md.renderer.rules.table_open = () => '<div class="chat-table"><table>';
md.renderer.rules.table_close = () => '</table></div>';

function math(source:string, displayMode:boolean) {
  const tex = source.trim();
  const fallback = '<code class="math-source" title="公式语法不完整，显示原文">' +
    md.utils.escapeHtml(source) + '</code>';
  if (!tex || tex.length > 4096) return fallback;
  try {
    const html = katex.renderToString(tex, {
      displayMode, trust:false, throwOnError:true, strict:"ignore",
      maxSize:12, maxExpand:500, output:"htmlAndMathml",
    });
    return '<span class="' + (displayMode ? "chat-display" : "chat-inline") + '">' + html + '</span>';
  } catch {
    return fallback;
  }
}

// Tokenize before Markdown escapes or emphasis consume backslashes, * and _.
// Backtick spans and fenced code are consumed by Markdown's own rules.
const pairs = new Map([["$$","$$"],["$","$"],["\\(","\\)"],["\\[","\\]"]]);
md.inline.ruler.before("escape", "tex", (state, silent) => {
  const {src,pos,posMax} = state;
  const open = src[pos] === "$" && src[pos+1] !== "$" ? "$" : src.slice(pos,pos+2);
  const close = pairs.get(open);
  if (!close) return false;
  const start = pos + open.length;
  const block = open === "$$" || open === "\\[";
  let end = start;
  while ((end = src.indexOf(close,end)) !== -1 && end + close.length <= posMax) {
    let i = end;
    while (i > start && src[i-1] === "\\") i--;
    if ((end-i)%2 === 0) break;
    end += close.length;
  }
  if (end < start || end + close.length > posMax) return false;
  const content = src.slice(start,end);
  if (!content.trim() || (!block && content.includes("\n"))) return false;
  // Don't pair currency amounts such as "$10 到 $20" or consume the start of $$.
  if (open === "$" && (/\d|\$/.test(src[end+1] || "") ||
      (/^\d/.test(content) && /[\u4e00-\u9fff\s]/.test(content) && !/[=+*/^_\\<>-]/.test(content)))) return false;
  if (!silent) {
    const token = state.push("tex","",0);
    token.content = content;
    token.block = block;
  }
  state.pos = end + close.length;
  return true;
});
md.renderer.rules.tex = (tokens,i) => math(tokens[i].content,tokens[i].block);

// Isolate multiline equations before Markdown interprets lines as lists or headings.
md.block.ruler.before("fence","tex_display",(state,first,last,silent) => {
  const line = (i:number) => state.src.slice(state.bMarks[i]+state.tShift[i],state.eMarks[i]).trimEnd();
  const open = line(first);
  if (open !== "$$" && open !== "\\[") return false;
  const close = pairs.get(open);
  let end = first+1;
  while (end < last && line(end) !== close) end++;
  if (end === last || end === first+1) return false;
  if (silent) return true;
  const token = state.push("tex","",0);
  token.block = true;
  token.content = state.getLines(first+1,end,state.blkIndent,false);
  state.line = end+1;
  return true;
},{alt:["paragraph"]});
const fence = md.renderer.rules.fence!;
md.renderer.rules.fence = (tokens,i,options,env,renderer) =>
  tokens[i].info.trim() === "math" ? math(tokens[i].content,true) : fence(tokens,i,options,env,renderer);

export function renderChat(text:string) {
  try {
    return md.render(text);
  } catch {
    return md.utils.escapeHtml(text).replace(/\n/g,"<br>");
  }
}
