declare module "markdown-it" {
  export default class MarkdownIt {
    constructor(options?: any);
    options: any;
    renderer: any;
    normalizeLink: (url: string) => string;
    parse(source: string, env: any): any[];
    render(source: string): string;
  }
}
