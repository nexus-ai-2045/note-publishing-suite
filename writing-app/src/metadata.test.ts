import { describe, it, expect } from "vitest";
import {
  blocksForSave,
  parseBlocks,
  serializeBlocks,
  serializeDocument,
  bindBaseline,
  isFaithful,
  keepSpaces,
  restoreSpaces,
  nodeMarkdown,
  selectionMetadata,
} from "./metadata";
import type { JSONContent } from "@tiptap/core";
describe("lossless Markdown", () => {
  it.each([
    "---\ntitle: demo\n---\n\n<!-- source: abc -->\n\n# Heading\n\nBody\n",
    "first\r\n\r\nsecond\r\n\r\n",
    'first\n\n<figure>\n<img src="a">\n<figcaption>caption</figcaption>\n</figure>\n\nlast',
    "first\n\n| a | b |\n| - | - |\n| 1 | 2 |\n\nlast\n",
    "x\n\n```ts\nlet x=1\n```\n\ny",
    "no newline",
  ])("preserves bytes: %s", (source) => {
    const doc = parseBlocks(source);
    expect(serializeBlocks(doc, doc.blocks)).toBe(source);
  });
  it("keeps internal metadata outside visible editor nodes", () => {
    const doc = parseBlocks(
      "---\ntitle: x\n---\n\n<!-- paragraph-id: source-1 -->\nBody\n",
    );
    expect(
      doc.pieces.some(
        (p) => p.raw.includes("title:") || p.raw.includes("paragraph-id:"),
      ),
    ).toBe(false);
    expect(serializeDocument(doc, [])).toContain("title: x");
  });
  it("keeps duplicate paragraphs distinct", () => {
    const doc = parseBlocks("same\n\nsame\n");
    expect(doc.blocks).toHaveLength(2);
    expect(doc.blocks[0].id).not.toBe(doc.blocks[1].id);
  });
  it("reuses matched server IDs once", () => {
    const doc = parseBlocks("same\n\nsame", [{ id: "saved", text: "same" }]);
    expect(doc.blocks[0].id).toBe("saved");
    expect(doc.blocks[1].id).not.toBe("saved");
  });
  it("edits only one node and retains metadata and unknown position", () => {
    const source =
      "---\ntitle: x\n---\n\nfirst\n\n<figure>\ncaption\n</figure>\n\nlast\n";
    const doc = parseBlocks(source);
    const nodes: JSONContent[] = doc.pieces.map((p) =>
      p.kind === "opaque"
        ? { type: "opaque", attrs: { blockId: p.id, raw: p.raw } }
        : {
            type: "paragraph",
            attrs: { blockId: p.id },
            content: [{ type: "text", text: p.raw.trim() }],
          },
    );
    bindBaseline(doc, nodes);
    expect(serializeDocument(doc, nodes)).toBe(source);
    nodes.find(
      (n) => n.type === "paragraph" && n.content?.[0]?.text === "first",
    )!.content![0].text = "updated";
    expect(serializeDocument(doc, nodes)).toBe(
      source.replace("first", "updated"),
    );
  });
  it("detects heading attribute changes", () => {
    const doc = parseBlocks("# title\n");
    const nodes: JSONContent[] = [
      {
        type: "heading",
        attrs: { blockId: doc.pieces[0].id, level: 1 },
        content: [{ type: "text", text: "title" }],
      },
    ];
    bindBaseline(doc, nodes);
    nodes[0].attrs!.level = 2;
    expect(serializeDocument(doc, nodes)).toBe("## title\n");
  });
  it("selection has a stable block anchor only within one block", () => {
    const blocks = [
      { id: "a", from: 0, to: 7 },
      { id: "b", from: 7, to: 13 },
    ];
    expect(selectionMetadata(blocks, 1, 5, "text").block_id).toBe("a");
    expect(selectionMetadata(blocks, 1, 10, "text").block_id).toBeUndefined();
  });
});

it.each(["first", "first\r\n"])(
  "new paragraph remains separate after a source without blank separator: %s",
  (source) => {
    const doc = parseBlocks(source);
    const initial: JSONContent = {
      type: "paragraph",
      attrs: { blockId: doc.pieces[0].id },
      content: [{ type: "text", text: "first" }],
    };
    bindBaseline(doc, [initial]);
    const appended: JSONContent = {
      type: "paragraph",
      attrs: { blockId: "new-paragraph" },
      content: [{ type: "text", text: "second" }],
    };
    const serialized = serializeDocument(doc, [initial, appended]);
    expect(parseBlocks(serialized).blocks.map((b) => b.text.trim())).toEqual([
      "first",
      "second",
    ]);
  },
);

describe("saved provenance", () => {
  it("retains immutable table metadata when another paragraph changes", () => {
    const table = {
      id: "table",
      text: "| A | B |",
      source_refs: ["source:s1"],
      provenance_kind: "external-fact",
      correspondence_status: "proposed",
    };
    const saved = blocksForSave(
      [
        { type: "opaque", attrs: { blockId: "table", raw: table.text } },
        {
          type: "paragraph",
          attrs: { blockId: "p" },
          content: [{ type: "text", text: "Edited" }],
        },
      ],
      [table, { id: "p", text: "Original" }],
    );
    expect(saved[0]).toMatchObject(table);
    expect(saved[1].correspondence_status).toBe("needs_review");
  });
  it("unions retained ID and every merged ancestor reference", () => {
    const saved = blocksForSave(
      [
        {
          type: "paragraph",
          attrs: { blockId: "first", lineage: ["first", "second"] },
          content: [{ type: "text", text: "One Two" }],
        },
      ],
      [
        {
          id: "first",
          text: "One",
          source_refs: ["message:m1", "source:shared"],
        },
        {
          id: "second",
          text: "Two",
          source_refs: ["message:m2", "source:shared"],
        },
      ],
    );
    expect(saved[0].source_refs).toEqual([
      "message:m1",
      "source:shared",
      "message:m2",
    ]);
    expect(saved[0].correspondence_status).toBe("needs_review");
  });
});

describe("edited blocks keep what the author wrote", () => {
  const text = (value: string, ...marks: any[]): JSONContent => ({
    type: "text",
    text: value,
    ...(marks.length ? { marks } : {}),
  });
  const p = (...content: JSONContent[]): JSONContent => ({
    type: "paragraph",
    content,
  });
  const item = (...content: JSONContent[]): JSONContent => ({
    type: "listItem",
    content,
  });
  const bold = { type: "bold" };
  const italic = { type: "italic" };
  const link = (href: string, title?: string) => ({
    type: "link",
    attrs: { href, title: title ?? null },
  });
  const cases: [string, JSONContent][] = [
    [
      "https://note.com/nexus_ai/n/abc_def_x",
      p(text("https://note.com/nexus_ai/n/abc_def_x")),
    ],
    ["5 * 3 と snake_case", p(text("5 * 3 と snake_case"))],
    ["\\*強調でない\\*", p(text("*強調でない*"))],
    [
      "1行目\n2行目",
      p(
        text("1行目"),
        { type: "hardBreak", attrs: { soft: true } },
        text("2行目"),
      ),
    ],
    ["1行目  \n2行目", p(text("1行目"), { type: "hardBreak" }, text("2行目"))],
    [
      "**太字の *斜体* も**",
      p(text("太字の ", bold), text("斜体", bold, italic), text(" も", bold)),
    ],
    [
      '[**題**つき](https://example.com "題")',
      p(
        text("題", link("https://example.com", "題"), bold),
        text("つき", link("https://example.com", "題")),
      ),
    ],
    [
      "[検索](https://example.com/?q=相互情報量_(a))",
      p(text("検索", link("https://example.com/?q=相互情報量_(a)"))),
    ],
    [
      "1. 一\n   1. 子\n2. 二",
      {
        type: "orderedList",
        attrs: { start: 1 },
        content: [
          item(p(text("一")), {
            type: "orderedList",
            attrs: { start: 1 },
            content: [item(p(text("子")))],
          }),
          item(p(text("二"))),
        ],
      },
    ],
    [
      "- a\n\n- b",
      {
        type: "bulletList",
        attrs: { loose: true },
        content: [item(p(text("a"))), item(p(text("b")))],
      },
    ],
    [
      "> 一\n>\n> 二",
      { type: "blockquote", content: [p(text("一")), p(text("二"))] },
    ],
  ];
  it.each(cases)("%s", (source, node) => {
    expect(nodeMarkdown(node)).toBe(source);
    expect(isFaithful(parseBlocks(source).pieces[0], node)).toBe(true);
  });
  it("keeps a multi-line paragraph as one heading", () => {
    const br = { type: "hardBreak", attrs: { soft: true } };
    expect(
      nodeMarkdown({
        ...p(text("一行目"), br, text("二行目")),
        type: "heading",
        attrs: { level: 2 },
      }),
    ).toBe("## 一行目 二行目");
  });
  it.each(["- 点", "---", "1. 一", "# 見出し", "> 引用", "==="])(
    "does not turn a later line into another block: %s",
    (line) => {
      const out = nodeMarkdown(
        p(
          text("一行目"),
          { type: "hardBreak", attrs: { soft: true } },
          text(line),
        ),
      );
      const doc = parseBlocks(out);
      expect(doc.pieces).toHaveLength(1);
      expect(doc.pieces[0].html).toMatch(/^<p>.*<\/p>\n$/s);
    },
  );
  it("allows links inside bold and adjacent links however they were split", () => {
    const a = link("https://example.com");
    const cases: [string, JSONContent][] = [
      [
        "**前は**[**投稿**](https://example.com)**で** す",
        p(
          text("前は", bold),
          text("投稿", bold, a),
          text("で", bold),
          text(" す"),
        ),
      ],
      ["[a](https://example.com)[b](https://example.com)", p(text("ab", a))],
    ];
    for (const [source, node] of cases)
      expect(isFaithful(parseBlocks(source).pieces[0], node)).toBe(true);
  });
  it("keeps brackets literal when the draft defines a link of that name", () => {
    parseBlocks("\\[foo\\]\n\n[foo]: https://example.com");
    expect(nodeMarkdown(p(text("[foo]")))).toBe("\\[foo\\]");
  });
  it("keeps consecutive spaces only in text", () => {
    const html = keepSpaces('<p title="a  b">文。  次</p>');
    expect(html).toBe('<p title="a  b">文。\uE000\uE000次</p>');
    expect(restoreSpaces({ text: "文。\uE000\uE000次" })).toEqual({
      text: "文。  次",
    });
  });
  // 画面の部品が表せない書き方。部品へ渡すと右の形まで減る
  it.each<[string, JSONContent]>([
    [
      "> | a | b |\n> | - | - |\n> | 1 | 2 |",
      { type: "blockquote", content: [p(text("ab12"))] },
    ],
    [
      "- ```\n  code\n  ```",
      { type: "bulletList", content: [item(p(text("code")))] },
    ],
    ["~~消す~~ 文", p(text("消す 文"))],
  ])(
    "does not allow editing when content would be lost: %s",
    (source, node) => {
      expect(isFaithful(parseBlocks(source).pieces[0], node)).toBe(false);
    },
  );
  it.each([
    ["\u3000", "\n"],
    ["\u3000", "\r\n"],
    ["\u00a0", "\n"],
    ["\u00a0", "\r\n"],
    ["\u3000", "  \n"],
    ["\u3000", ""],
  ])("keeps a trailing character once when appending after %j before %j", (space, suffix) => {
    const doc = parseBlocks("本文" + space + suffix);
    const node = { ...p(text("本文" + space)), attrs: { blockId: doc.pieces[0].id } };
    expect(isFaithful(doc.pieces[0], node)).toBe(true);
    bindBaseline(doc, [node]);
    const edited = { ...node, content: [text("本文" + space + "追記")] };
    expect(serializeDocument(doc, [edited])).toBe("本文" + space + "追記" + suffix);
  });
  it("keeps the blank line after an edited list", () => {
    const doc = parseBlocks("- a\n\n次の段落\n");
    const nodes: JSONContent[] = [
      {
        type: "bulletList",
        attrs: { blockId: doc.pieces[0].id },
        content: [item(p(text("a")))],
      },
      { ...p(text("次の段落")), attrs: { blockId: doc.pieces[1].id } },
    ];
    bindBaseline(doc, nodes);
    nodes[0].content![0].content![0].content![0].text = "b";
    expect(serializeDocument(doc, nodes)).toBe("- b\n\n次の段落\n");
  });
  it("separates blocks that were moved next to each other", () => {
    const doc = parseBlocks("一\n\n二\n\n三");
    const nodes = ["一", "二", "三"].map((t, i) => ({
      ...p(text(t)),
      attrs: { blockId: doc.pieces[i].id },
    }));
    bindBaseline(doc, nodes);
    expect(serializeDocument(doc, [nodes[2], nodes[0]])).toBe("三\n\n一\n");
    expect(serializeDocument(doc, [nodes[0], nodes[2]])).toBe("一\n\n三");
  });
});
