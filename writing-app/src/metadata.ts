import MarkdownIt from "markdown-it";
import type { JSONContent } from "@tiptap/core";
import type { Block } from "./api";
const md = new MarkdownIt({ html: true, breaks: false });
// URLの日本語を符号へ書き換えず、原稿の字のまま保つ
md.normalizeLink = (url: string) => url;
// [語] がリンクになるかを、原稿の末尾などにある定義に照らして決める。parseBlocks が今の原稿の物へ替える
let env: { references?: Record<string, unknown> } = {};
// 原稿の改行を、行末に空白2つを置く改行と区別して画面へ渡す
md.renderer.rules.softbreak = () => "<br data-soft>";
export type Piece = {
  id: string;
  raw: string;
  prefix: string;
  kind: string;
  html: string;
  shape: string;
  baseline?: string;
};
export type MarkdownDocument = {
  pieces: Piece[];
  tail: string;
  eol: string;
  frontmatter: string;
  blocks: Block[];
  unknown: string[];
};
let sequence = 0;
export const newId = () => `local-${Date.now().toString(36)}-${++sequence}`;
export function parseBlocks(
  source: string,
  existing: Block[] = [],
): MarkdownDocument {
  const lines = source.match(/[^\n]*\n|[^\n]+$/g) || [];
  const offsets = [0];
  for (const l of lines) offsets.push(offsets.at(-1)! + l.length);
  const eol = source.includes("\r\n") ? "\r\n" : "\n";
  let start = 0;
  let frontmatter = "";
  if (lines[0]?.trim() === "---") {
    const end = lines.findIndex((l, i) => i > 0 && l.trim() === "---");
    if (end >= 0) {
      start = end + 1;
      frontmatter = source.slice(0, offsets[start]);
    }
  }
  const remainder = source.slice(offsets[start]);
  env = {};
  const tokens = md.parse(remainder, env);
  const pieces: Piece[] = [];
  let cursor = 0;
  const used = new Set<string>();
  for (let i = 0; i < tokens.length; i++) {
    const t = tokens[i];
    if (t.level !== 0 || !t.map || t.nesting === -1) continue;
    let last = i;
    if (t.nesting === 1) {
      for (let j = i + 1; j < tokens.length; j++) {
        if (tokens[j].level === 0 && tokens[j].nesting === -1) {
          last = j;
          break;
        }
      }
    }
    const from = offsets[start + t.map[0]] - offsets[start];
    const to = offsets[start + t.map[1]] - offsets[start];
    const raw = remainder.slice(from, to);
    if (
      t.type === "html_block" &&
      /^\s*<!--/.test(raw) &&
      !raw.replace(/<!--[\s\S]*?-->/g, "").trim()
    ) {
      i = last;
      continue;
    }
    const normalized = raw.trim();
    const matched = existing.find(
      (b) =>
        !used.has(b.id) &&
        (b.text.trim() === normalized ||
          normalized.replace(/^#{1,6}\s+/, "") === b.text.trim()),
    );
    const id = matched?.id || newId();
    used.add(id);
    const safe =
      [
        "paragraph_open",
        "heading_open",
        "bullet_list_open",
        "ordered_list_open",
        "blockquote_open",
      ].includes(t.type) &&
      !/(^|\n)\s*(<|\|)|!\[|\n\s*[-=]{3,}\s*(\n|$)/.test(raw) &&
      !tokens
        .slice(i, last + 1)
        .some((x) =>
          x.children?.some((c: any) =>
            ["image", "code_inline", "html_inline"].includes(c.type),
          ),
        );
    pieces.push({
      id,
      raw,
      prefix: remainder.slice(cursor, from),
      kind: safe ? "supported" : "opaque",
      html: safe
        ? md.renderer.render(tokens.slice(i, last + 1), md.options, env)
        : "",
      shape: safe ? shape(tokens.slice(i, last + 1)) : "",
    });
    cursor = to;
    i = last;
  }
  return {
    pieces,
    tail: remainder.slice(cursor),
    eol,
    frontmatter,
    blocks: pieces
      .filter((p) => p.kind === "supported")
      .map((p) => ({ id: p.id, text: p.raw, kind: "paragraph" })),
    unknown: pieces
      .filter((p) => p.kind === "opaque" && p.raw !== frontmatter)
      .map((p) => p.raw),
  };
}
const signature = (node: JSONContent): string =>
  JSON.stringify({
    ...node,
    attrs: node.attrs
      ? Object.fromEntries(
          Object.entries(node.attrs).filter(
            ([k]) => !["blockId", "lineage"].includes(k),
          ),
        )
      : undefined,
    content: node.content?.map((n) => JSON.parse(signature(n))),
  });
export function bindBaseline(doc: MarkdownDocument, nodes: JSONContent[]) {
  nodes.forEach((n) => {
    const p = doc.pieces.find((p) => p.id === n.attrs?.blockId);
    if (p) p.baseline = signature(n);
  });
}
type Mark = { type: string; attrs?: Record<string, any> };
const sameMark = (a: Mark, b: Mark) =>
  a.type === b.type && JSON.stringify(a.attrs) === JSON.stringify(b.attrs);
function wrap(mark: Mark, s: string): string {
  if (mark.type === "bold") return `**${s}**`;
  if (mark.type === "italic") return `*${s}*`;
  if (mark.type !== "link") return s;
  const title = mark.attrs?.title
    ? ` "${String(mark.attrs.title).replace(/(["\\])/g, "\\$1")}"`
    : "";
  let href = String(mark.attrs?.href || "");
  if (!/^[^()]*(\([^()]*\)[^()]*)*$/.test(href))
    href = href.replace(/\)/g, "%29");
  if (/\s/.test(href)) href = `<${href}>`;
  return `[${s}](${href}${title})`;
}
/** 同じ装飾が続く範囲を1組の記号で包む。 */
function inlines(nodes: JSONContent[], escape: boolean): string {
  let out = "";
  for (let i = 0; i < nodes.length;) {
    const n = nodes[i];
    const marks = (n.marks || []) as Mark[];
    if (!marks.length) {
      if (n.type === "hardBreak") out += n.attrs?.soft ? "\n" : "  \n";
      else if (escape) out += (n.text || "").replace(/([\\`*_[\]<>])/g, "\\$1");
      else out += n.text || "";
      i++;
      continue;
    }
    const run = (mark: Mark) => {
      let end = i;
      while (nodes[end]?.marks?.some((m) => sameMark(m as Mark, mark))) end++;
      return end;
    };
    const mark = marks.reduce((a, b) => (run(b) > run(a) ? b : a));
    const end = run(mark);
    const inner = nodes.slice(i, end).map((x) => ({
      ...x,
      marks: x.marks!.filter((m) => !sameMark(m as Mark, mark)),
    }));
    out += wrap(mark, inlines(inner, escape));
    i = end;
  }
  return out;
}
/** 表示の中身だけを並べる。同じ装飾の範囲をどう区切って書いたかは問わない。 */
function shape(tokens: any[]): string {
  const out: [string, string][] = [];
  const put = (text: string, marks: string) => {
    const last = out.at(-1);
    if (last && last[1] === marks) last[0] += text;
    else out.push([text, marks]);
  };
  for (const t of tokens) {
    if (t.type !== "inline") {
      put(
        t.type +
          (t.hidden ? " tight" : "") +
          t.tag +
          JSON.stringify(t.attrs) +
          t.content,
        "block",
      );
      continue;
    }
    const open: string[] = [];
    for (const c of t.children) {
      if (c.nesting === 1) open.push(c.tag + JSON.stringify(c.attrs));
      else if (c.nesting === -1) open.pop();
      else if (c.type !== "text" || c.content)
        put(
          c.type === "text" ? c.content : `<${c.type}>${c.content}`,
          [...new Set(open)].sort().join(),
        );
    }
  }
  return JSON.stringify(out);
}
const shapeOf = (markdown: string) => shape(md.parse(markdown, env));
/** 記号の打ち消しは、外すと意味が変わる段落だけに付ける。URLの _ などを書き換えない。 */
function inline(n: JSONContent): string {
  const nodes = n.content || [];
  const escaped = inlines(nodes, true);
  const plain = inlines(nodes, false);
  const text = shapeOf(plain) === shapeOf(escaped) ? plain : escaped;
  const isParagraph =
    md.parse(text, env).filter((t) => t.level === 0).length === 2 &&
    md.parse(text, env)[0].type === "paragraph_open";
  // 2行目からの頭の記号が、箇条書きや見出しに化けないようにする
  return isParagraph
    ? text
    : text
        .replace(/(\n {0,3})([-+#=~|])/g, "$1\\$2")
        .replace(/(\n {0,3}\d+)([.)])/g, "$1\\$2");
}
/** 見出しは1行にしか書けないので、中の改行は空白にする。 */
const heading = (n: JSONContent): JSONContent => ({
  ...n,
  content: n.content?.map((c) =>
    c.type === "hardBreak" ? { type: "text", text: " ", marks: c.marks } : c,
  ),
});
/** 画面の部品は続いた空白を1つに縮めるので、読み込む間だけ別の字に替える。 */
export const keepSpaces = (html: string) =>
  html.replace(/ {2,}(?=[^<>]*<)/g, (s) => "\uE000".repeat(s.length));
export const restoreSpaces = <T>(node: T): T =>
  JSON.parse(JSON.stringify(node).replaceAll("\uE000", " "));
export function nodeMarkdown(n: JSONContent): string {
  if (n.type === "heading")
    return "#".repeat(n.attrs?.level || 1) + " " + inline(heading(n));
  if (n.type === "paragraph") return inline(n);
  if (n.type === "blockquote")
    return (n.content || [])
      .map(nodeMarkdown)
      .join("\n\n")
      .split("\n")
      .map((l) => (l ? "> " + l : ">"))
      .join("\n");
  if (n.type === "bulletList" || n.type === "orderedList") {
    const items = n.content || [];
    const loose =
      n.attrs?.loose ||
      items.some((item) =>
        item.content?.some(
          (c, i, all) => c.type === "paragraph" && all[i - 1]?.type === c.type,
        ),
      );
    const gap = loose ? "\n\n" : "\n";
    return items
      .map((item, i) => {
        const marker =
          n.type === "bulletList" ? "- " : `${(n.attrs?.start ?? 1) + i}. `;
        return (
          marker +
          (item.content || [])
            .map(nodeMarkdown)
            .join(gap)
            .replace(/\n(?!\n)/g, "\n" + " ".repeat(marker.length))
        );
      })
      .join(gap);
  }
  return inline(n);
}
/** 画面の内容を書き戻しても、元の原稿と同じ表示になるか。ならない物（引用の中の表など）は編集させない。 */
export const isFaithful = (piece: Piece, node: JSONContent) =>
  shapeOf(nodeMarkdown(node)) === piece.shape;
export function serializeDocument(
  doc: MarkdownDocument,
  nodes: JSONContent[],
): string {
  const seen = new Set<string>();
  let out = doc.frontmatter;
  let previous = -1;
  for (const n of nodes) {
    const id = n.attrs?.blockId;
    const p = !seen.has(id) ? doc.pieces.find((p) => p.id === id) : undefined;
    seen.add(id);
    const position = p ? doc.pieces.indexOf(p) : -1;
    const blank =
      !out || out.endsWith(doc.eol + doc.eol)
        ? ""
        : out.endsWith(doc.eol)
          ? doc.eol
          : doc.eol + doc.eol;
    // 元の並びのままなら元の間隔、動かした・足した・間を消した所は空行で分ける
    const separation =
      p && position === previous + 1
        ? p.prefix
        : blank + (p?.prefix || "").replace(/^(\r?\n)+/, "");
    previous = p ? position : NaN;
    if (p && (p.kind === "opaque" || p.baseline === signature(n))) {
      out += separation + p.raw;
      continue;
    }
    const body = nodeMarkdown(n).replace(/\n/g, doc.eol);
    // 全角空白や改行しない空白は本文に残る。行末の区切りだけを戻す。
    const ending = p ? (p.raw.match(/[ \t\r\n]*$/)?.[0] ?? "") : doc.eol + doc.eol;
    out += separation + body + ending;
  }
  return out + doc.tail;
}
export function serializeBlocks(
  doc: MarkdownDocument,
  edited: Block[],
): string {
  return (
    doc.frontmatter +
    doc.pieces
      .map((p) => {
        const b = edited.find((b) => b.id === p.id);
        return p.prefix + (b && b.text !== p.raw ? b.text : p.raw);
      })
      .join("") +
    doc.tail
  );
}
export function selectionMetadata(
  nodes: { id: string; from: number; to: number }[],
  from: number,
  to: number,
  quote: string,
) {
  const matches = nodes.filter((n) => from < n.to && to > n.from);
  return {
    quote,
    block_id: matches.length === 1 ? matches[0].id : undefined,
    block_ids: matches.map((n) => n.id),
  };
}

/** Preserve every node's provenance, including immutable Markdown and merged ancestors. */
export function blocksForSave(
  nodes: JSONContent[],
  existing: Block[],
): Block[] {
  return nodes.map((n) => {
    const id = n.attrs?.blockId || newId();
    const old = existing.find((b) => b.id === id);
    const lineage: string[] = Array.isArray(n.attrs?.lineage)
      ? n.attrs.lineage
      : n.attrs?.lineage
        ? [n.attrs.lineage]
        : [];
    const ancestors = existing.filter(
      (b) => b.id === id || lineage.includes(b.id),
    );
    const text =
      n.type === "opaque"
        ? String(n.attrs?.raw ?? old?.text ?? "")
        : nodeMarkdown(n);
    return {
      ...old,
      id,
      text,
      kind: n.type,
      source_refs: [...new Set(ancestors.flatMap((b) => b.source_refs || []))],
      correspondence_status:
        old?.text.trim() === text.trim() && ancestors.length <= 1
          ? old?.correspondence_status
          : "needs_review",
      ...(lineage.length ? { lineage } : {}),
    };
  });
}
