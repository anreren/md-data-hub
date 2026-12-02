import Plotly from 'plotly.js-dist-min';
import { jsPDF } from 'jspdf';
import 'svg2pdf.js';
import type { BuiltPlotlySpec } from './buildPlotlySpec';

function triggerDownload(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

async function renderOffscreenPlot(spec: BuiltPlotlySpec): Promise<HTMLDivElement> {
  const div = document.createElement('div');
  div.style.position = 'fixed';
  div.style.left = '-10000px';
  div.style.top = '-10000px';
  div.style.width = `${spec.widthPx}px`;
  div.style.height = `${spec.heightPx}px`;
  document.body.appendChild(div);
  await Plotly.newPlot(div, spec.data as Plotly.Data[], spec.layout as Partial<Plotly.Layout>, {
    staticPlot: true,
    displayModeBar: false,
  });
  return div;
}

export async function exportFigurePng(spec: BuiltPlotlySpec, dpi: 150 | 300 | 600, filenameBase: string) {
  const scale = dpi / 96;
  const div = await renderOffscreenPlot(spec);
  try {
    const dataUrl = await Plotly.toImage(div, {
      format: 'png',
      width: spec.widthPx,
      height: spec.heightPx,
      scale,
    });
    const res = await fetch(dataUrl);
    const blob = await res.blob();
    triggerDownload(blob, `${filenameBase}_${dpi}dpi.png`);
  } finally {
    Plotly.purge(div);
    div.remove();
  }
}

export async function exportFigureSvg(spec: BuiltPlotlySpec, filenameBase: string) {
  const div = await renderOffscreenPlot(spec);
  try {
    const dataUrl = await Plotly.toImage(div, {
      format: 'svg',
      width: spec.widthPx,
      height: spec.heightPx,
    });
    const svgText = decodeURIComponent(dataUrl.replace(/^data:image\/svg\+xml,/, ''));
    const blob = new Blob([svgText], { type: 'image/svg+xml;charset=utf-8' });
    triggerDownload(blob, `${filenameBase}.svg`);
  } finally {
    Plotly.purge(div);
    div.remove();
  }
}

export async function exportFigurePdf(spec: BuiltPlotlySpec, filenameBase: string) {
  const div = await renderOffscreenPlot(spec);
  try {
    const dataUrl = await Plotly.toImage(div, {
      format: 'svg',
      width: spec.widthPx,
      height: spec.heightPx,
    });
    const svgText = decodeURIComponent(dataUrl.replace(/^data:image\/svg\+xml,/, ''));
    const parser = new DOMParser();
    const svgDoc = parser.parseFromString(svgText, 'image/svg+xml');
    const svgEl = svgDoc.documentElement;

    const widthPt = spec.widthPx * 0.75;
    const heightPt = spec.heightPx * 0.75;
    const orientation = widthPt >= heightPt ? 'landscape' : 'portrait';

    const pdf = new jsPDF({
      orientation,
      unit: 'pt',
      format: [widthPt, heightPt],
    });
    await (pdf as jsPDF & { svg: (el: Element, opts: Record<string, number>) => Promise<void> }).svg(svgEl, {
      x: 0,
      y: 0,
      width: widthPt,
      height: heightPt,
    });
    pdf.save(`${filenameBase}.pdf`);
  } finally {
    Plotly.purge(div);
    div.remove();
  }
}
