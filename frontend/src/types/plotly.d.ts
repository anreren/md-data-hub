declare module 'plotly.js-dist-min' {
  namespace Plotly {
    type Data = Record<string, unknown>;
    type Layout = Record<string, unknown>;
    interface Config {
      responsive?: boolean;
      displaylogo?: boolean;
      staticPlot?: boolean;
      displayModeBar?: boolean;
      modeBarButtonsToRemove?: string[];
    }
    interface ToImgopts {
      format: 'png' | 'svg' | 'jpeg' | 'webp';
      width?: number;
      height?: number;
      scale?: number;
    }
    function newPlot(root: HTMLElement, data: Data[], layout?: Partial<Layout>, config?: Config): Promise<HTMLElement>;
    function react(root: HTMLElement, data: Data[], layout?: Partial<Layout>, config?: Config): Promise<HTMLElement>;
    function purge(root: HTMLElement): void;
    function toImage(root: HTMLElement, opts: ToImgopts): Promise<string>;
  }
  export default Plotly;
}
