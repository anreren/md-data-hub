import type { AxisOverride, PlotQueryResponse, PlotStudioConfig } from '../../types';
import { hexToRgba, toPixels } from './palettes';

export interface BuiltPlotlySpec {
  data: Record<string, unknown>[];
  layout: Record<string, unknown>;
  widthPx: number;
  heightPx: number;
}

function parseOptionalNumber(val: string): number | null {
  if (!val || !val.trim()) return null;
  const n = Number(val);
  return Number.isFinite(n) ? n : null;
}

function axisRef(prefix: 'x' | 'y', panelIndex: number): string {
  return panelIndex === 0 ? prefix : `${prefix}${panelIndex + 1}`;
}

function layoutAxisKey(prefix: 'xaxis' | 'yaxis', panelIndex: number): string {
  return panelIndex === 0 ? prefix : `${prefix}${panelIndex + 1}`;
}

function buildLegendConfig(style: PlotStudioConfig['style'], fontColor: string) {
  const base: Record<string, unknown> = {
    font: { family: style.fontFamily, size: style.legendFontSize, color: fontColor },
    bgcolor: style.legendBg,
    bordercolor: style.legendBorder ? (style.theme === 'dark' ? '#475569' : '#CBD5E1') : 'rgba(0,0,0,0)',
    borderwidth: style.legendBorder ? 1 : 0,
    orientation: style.legendOrientation,
  };

  switch (style.legendPosition) {
    case 'top':
      return { ...base, orientation: 'h', x: 0.5, xanchor: 'center', y: 1.04, yanchor: 'bottom' };
    case 'bottom':
      return { ...base, orientation: 'h', x: 0.5, xanchor: 'center', y: -0.18, yanchor: 'top' };
    case 'inside-tr':
      return { ...base, x: 0.98, xanchor: 'right', y: 0.98, yanchor: 'top' };
    case 'inside-tl':
      return { ...base, x: 0.02, xanchor: 'left', y: 0.98, yanchor: 'top' };
    case 'inside-br':
      return { ...base, x: 0.98, xanchor: 'right', y: 0.02, yanchor: 'bottom' };
    case 'inside-bl':
      return { ...base, x: 0.02, xanchor: 'left', y: 0.02, yanchor: 'bottom' };
    case 'right':
    default:
      return { ...base, x: 1.02, xanchor: 'left', y: 1, yanchor: 'top' };
  }
}

export function buildPlotlySpec(config: PlotStudioConfig, queryData: PlotQueryResponse | null): BuiltPlotlySpec {
  const { style, series, groups, panels, referenceLines, annotations } = config;
  const isDark = style.theme === 'dark';
  const fontColor = isDark ? '#F1F5F9' : '#0F172A';
  const lineColor = isDark ? '#94A3B8' : '#1E293B';

  const isSubplots = style.layoutMode === 'subplots';
  const rows = isSubplots ? Math.max(1, style.gridRows) : 1;
  const cols = isSubplots ? Math.max(1, style.gridCols) : 1;
  const panelCount = rows * cols;

  const enabledGroupsMap = new Map(groups.filter((g) => g.enabled).map((g) => [g.groupId, g]));
  const seriesById = new Map(series.map((s) => [s.id, s]));
  const traces: Record<string, unknown>[] = [];
  const concatBoundaryShapes: Record<string, unknown>[] = [];

  // 1. Individual series traces
  for (const s of series) {
    if (!s.visible) continue;
    const sData = queryData?.series?.[s.id];
    if (!sData) continue;

    const grpKey = s.groupId.trim();
    const grp = grpKey ? enabledGroupsMap.get(grpKey) : undefined;
    if (grp && (grp.mode === 'concat' || !grp.showReplicas)) continue;

    const pIdx = isSubplots ? Math.min(Math.max(0, s.panelIndex), panelCount - 1) : 0;
    const panelCfg = panels[pIdx];
    const effectiveType =
      isSubplots && !style.syncAxes && panelCfg?.independent ? panelCfg.chartType : s.chartType;

    const xa = axisRef('x', pIdx);
    const ya = axisRef('y', pIdx);
    const effectiveOpacity = grp ? grp.replicaOpacity : s.opacity;

    if (effectiveType === 'histogram' && sData.histogram) {
      const edges = sData.histogram.edges;
      const widths = edges.length >= 2 ? edges.slice(1).map((e, i) => e - edges[i]) : undefined;
      traces.push({
        type: 'bar',
        name: s.name,
        x: sData.histogram.centers,
        y: sData.histogram.counts,
        width: widths,
        xaxis: xa,
        yaxis: ya,
        opacity: effectiveOpacity,
        marker: { color: s.color, line: { color: fontColor, width: 0.5 } },
      });
    } else if (effectiveType === 'box' && sData.summary && sData.summary.count > 0) {
      traces.push({
        type: 'box',
        name: s.name,
        x: [s.name],
        q1: [sData.summary.q1],
        median: [sData.summary.median],
        q3: [sData.summary.q3],
        lowerfence: [sData.summary.min],
        upperfence: [sData.summary.max],
        mean: [sData.summary.mean],
        sd: [sData.summary.std],
        xaxis: xa,
        yaxis: ya,
        opacity: effectiveOpacity,
        marker: { color: s.color },
        line: { color: s.color, width: s.lineWidth },
        fillcolor: hexToRgba(s.color, 0.3),
      });
    } else if (effectiveType === 'violin' && sData.sample_y) {
      traces.push({
        type: 'violin',
        name: s.name,
        y: sData.sample_y,
        xaxis: xa,
        yaxis: ya,
        opacity: effectiveOpacity,
        box: { visible: true },
        meanline: { visible: true },
        line: { color: s.color },
        fillcolor: hexToRgba(s.color, 0.35),
      });
    } else {
      const mode =
        effectiveType === 'scatter'
          ? 'markers'
          : effectiveType === 'markers'
            ? 'lines+markers'
            : 'lines';
      traces.push({
        type: 'scatter',
        mode,
        name: grp ? `${s.name} (réplica)` : s.name,
        showlegend: !grp,
        x: sData.x,
        y: sData.y,
        xaxis: xa,
        yaxis: ya,
        opacity: effectiveOpacity,
        fill: effectiveType === 'area' ? 'tozeroy' : 'none',
        fillcolor: effectiveType === 'area' ? hexToRgba(s.color, 0.22) : undefined,
        line: {
          color: s.color,
          width: grp ? Math.max(1, s.lineWidth * 0.75) : s.lineWidth,
          dash: s.lineDash,
        },
        marker: {
          color: s.color,
          symbol: s.markerSymbol,
          size: s.markerSize,
        },
      });
    }
  }

  // 2. Replica groups: Mean ± SD bands OR Continuous concatenated curves
  for (const grp of groups) {
    if (!grp.enabled) continue;
    const gData = queryData?.groups?.[grp.groupId];
    if (!gData || gData.x.length === 0) continue;

    const pIdx = isSubplots ? Math.min(Math.max(0, grp.panelIndex), panelCount - 1) : 0;
    const xa = axisRef('x', pIdx);
    const ya = axisRef('y', pIdx);

    if (grp.mode === 'concat' || gData.mode === 'concat') {
      const singleColor = grp.concatSingleColor ?? true;
      if (singleColor || !gData.segments || gData.segments.length === 0) {
        traces.push({
          type: 'scatter',
          mode: 'lines',
          x: gData.x,
          y: gData.y || [],
          xaxis: xa,
          yaxis: ya,
          name: grp.label || grp.groupId,
          line: {
            color: grp.color,
            width: grp.lineWidth,
            dash: grp.lineDash,
          },
        });
      } else {
        let prevEndPt: { x: number; y: number } | null = null;
        for (const seg of gData.segments) {
          const src = seriesById.get(seg.series_id);
          // Prepend previous segment's final point so adjacent colored segments join with zero gap
          const segX = prevEndPt ? [prevEndPt.x, ...seg.x] : seg.x;
          const segY = prevEndPt ? [prevEndPt.y, ...seg.y] : seg.y;
          if (seg.x.length > 0) {
            prevEndPt = { x: seg.x[seg.x.length - 1], y: seg.y[seg.y.length - 1] };
          }
          traces.push({
            type: 'scatter',
            mode: 'lines',
            x: segX,
            y: segY,
            xaxis: xa,
            yaxis: ya,
            name: src?.name || seg.series_id,
            opacity: src?.opacity ?? 1,
            line: {
              color: src?.color || grp.color,
              width: src?.lineWidth ?? grp.lineWidth,
              dash: src?.lineDash ?? grp.lineDash,
            },
          });
        }
      }

      if ((grp.showBoundaries ?? true) && gData.boundaries) {
        for (const b of gData.boundaries) {
          concatBoundaryShapes.push({
            type: 'line',
            xref: xa,
            yref: `${ya} domain`,
            x0: b.x,
            x1: b.x,
            y0: 0,
            y1: 1,
            line: {
              color: isDark ? '#64748B' : '#94A3B8',
              width: 1,
              dash: 'dash',
            },
          });
        }
      }
      continue;
    }

    // Upper invisible bound
    traces.push({
      type: 'scatter',
      mode: 'lines',
      x: gData.x,
      y: gData.upper,
      xaxis: xa,
      yaxis: ya,
      line: { width: 0, color: 'rgba(0,0,0,0)' },
      hoverinfo: 'skip',
      showlegend: false,
      name: `${grp.label} +DP`,
    });
    // Lower bound with fill to upper
    traces.push({
      type: 'scatter',
      mode: 'lines',
      x: gData.x,
      y: gData.lower,
      xaxis: xa,
      yaxis: ya,
      fill: 'tonexty',
      fillcolor: hexToRgba(grp.color, grp.bandOpacity),
      line: { width: 0, color: 'rgba(0,0,0,0)' },
      hoverinfo: 'skip',
      showlegend: false,
      name: `${grp.label} -DP`,
    });
    // Mean curve
    traces.push({
      type: 'scatter',
      mode: 'lines',
      x: gData.x,
      y: gData.mean,
      xaxis: xa,
      yaxis: ya,
      name: grp.label || grp.groupId,
      line: {
        color: grp.color,
        width: grp.lineWidth,
        dash: grp.lineDash,
      },
    });
  }

  // 3. Layout & Axes
  const widthPx = toPixels(style.width, style.widthUnit);
  const heightPx = toPixels(style.height, style.widthUnit);

  const titleText = style.subtitle
    ? `${style.title}<br><span style="font-size:${Math.max(10, style.titleFontSize - 4)}px;color:${
        isDark ? '#94A3B8' : '#475569'
      }">${style.subtitle}</span>`
    : style.title;

  const layout: Record<string, unknown> = {
    width: widthPx,
    height: heightPx,
    paper_bgcolor: style.paperBg,
    plot_bgcolor: style.plotBg,
    font: { family: style.fontFamily, size: style.tickFontSize, color: fontColor },
    title: titleText
      ? {
          text: titleText,
          font: { family: style.fontFamily, size: style.titleFontSize, color: fontColor },
          x: 0.5,
          xanchor: 'center',
        }
      : undefined,
    margin: {
      t: style.marginTop,
      r: style.marginRight,
      b: style.marginBottom,
      l: style.marginLeft,
    },
    showlegend: style.showLegend,
    legend: buildLegendConfig(style, fontColor),
    barmode: 'overlay',
    hovermode: 'closest',
  };

  if (isSubplots) {
    layout.grid = {
      rows,
      columns: cols,
      pattern: 'independent',
      xgap: style.hSpacing,
      ygap: style.vSpacing,
    };
  }

  const buildAxisObj = (
    axisCfg: AxisOverride,
    showGrid: boolean,
    matchesAxis?: string,
    showTitle = true
  ) => {
    const minN = parseOptionalNumber(axisCfg.min);
    const maxN = parseOptionalNumber(axisCfg.max);
    const dtickN = parseOptionalNumber(axisCfg.dtick);
    const obj: Record<string, unknown> = {
      title: showTitle && axisCfg.label
        ? { text: axisCfg.label, font: { family: style.fontFamily, size: style.axisTitleFontSize, color: fontColor } }
        : undefined,
      type: axisCfg.scale,
      range: minN !== null && maxN !== null ? [minN, maxN] : undefined,
      autorange: minN !== null && maxN !== null ? false : true,
      dtick: dtickN !== null ? dtickN : undefined,
      ticks: style.ticksDirection,
      ticklen: 5,
      tickwidth: style.spineWidth,
      tickcolor: lineColor,
      tickfont: { family: style.fontFamily, size: style.tickFontSize, color: fontColor },
      showline: true,
      linecolor: lineColor,
      linewidth: style.spineWidth,
      mirror: style.mirrorSpines ? 'ticks' : false,
      showgrid: showGrid,
      gridcolor: style.gridColor,
      griddash: style.gridDash,
      minor: style.showMinorGrid
        ? { showgrid: true, gridcolor: hexToRgba(isDark ? '#64748B' : '#94A3B8', 0.2), ticks: style.ticksDirection }
        : { showgrid: false },
      zeroline: false,
    };
    if (matchesAxis) {
      obj.matches = matchesAxis;
    }
    return obj;
  };

  const plotlyAnnotations: Record<string, unknown>[] = [];
  const shapes: Record<string, unknown>[] = [...concatBoundaryShapes];

  for (let p = 0; p < panelCount; p++) {
    const pRow = Math.floor(p / cols);
    const pCol = p % cols;
    const panelCfg = panels[p];
    const isIndep = isSubplots && !style.syncAxes && Boolean(panelCfg?.independent);

    const effX = isIndep && panelCfg ? panelCfg.xAxis : style.xAxis;
    const effY = isIndep && panelCfg ? panelCfg.yAxis : style.yAxis;

    const matchX = isSubplots && !isIndep && style.syncAxes && style.sharedX && p > 0 ? 'x' : undefined;
    const matchY = isSubplots && !isIndep && style.syncAxes && style.sharedY && p > 0 ? 'y' : undefined;

    const showXTitle = !isSubplots || isIndep || !style.sharedX || pRow === rows - 1;
    const showYTitle = !isSubplots || isIndep || !style.sharedY || pCol === 0;

    layout[layoutAxisKey('xaxis', p)] = buildAxisObj(effX, style.showGridX, matchX, showXTitle);
    layout[layoutAxisKey('yaxis', p)] = buildAxisObj(effY, style.showGridY, matchY, showYTitle);

    // Panel subtitle annotation above subplot
    if (isSubplots && panelCfg?.title) {
      plotlyAnnotations.push({
        text: `<b>${panelCfg.title}</b>`,
        xref: `${axisRef('x', p)} domain`,
        yref: `${axisRef('y', p)} domain`,
        x: 0.5,
        y: 1.03,
        xanchor: 'center',
        yanchor: 'bottom',
        showarrow: false,
        font: { family: style.fontFamily, size: Math.max(11, style.axisTitleFontSize - 1), color: fontColor },
      });
    }
  }

  // 4. Reference lines
  for (const rl of referenceLines) {
    const targetPanels =
      !isSubplots
        ? [0]
        : rl.panelIndex < 0
          ? Array.from({ length: panelCount }, (_, i) => i)
          : [Math.min(rl.panelIndex, panelCount - 1)];

    for (const p of targetPanels) {
      const xa = axisRef('x', p);
      const ya = axisRef('y', p);
      if (rl.orientation === 'h') {
        shapes.push({
          type: 'line',
          xref: `${xa} domain`,
          yref: ya,
          x0: 0,
          x1: 1,
          y0: rl.value,
          y1: rl.value,
          line: { color: rl.color, width: rl.width, dash: rl.dash },
        });
        if (rl.label) {
          plotlyAnnotations.push({
            text: rl.label,
            xref: `${xa} domain`,
            yref: ya,
            x: 0.99,
            y: rl.value,
            xanchor: 'right',
            yanchor: 'bottom',
            showarrow: false,
            font: { family: style.fontFamily, size: Math.max(10, style.tickFontSize - 1), color: rl.color },
          });
        }
      } else {
        shapes.push({
          type: 'line',
          xref: xa,
          yref: `${ya} domain`,
          x0: rl.value,
          x1: rl.value,
          y0: 0,
          y1: 1,
          line: { color: rl.color, width: rl.width, dash: rl.dash },
        });
        if (rl.label) {
          plotlyAnnotations.push({
            text: rl.label,
            xref: xa,
            yref: `${ya} domain`,
            x: rl.value,
            y: 0.98,
            xanchor: 'left',
            yanchor: 'top',
            showarrow: false,
            font: { family: style.fontFamily, size: Math.max(10, style.tickFontSize - 1), color: rl.color },
          });
        }
      }
    }
  }

  // 5. Custom text annotations
  for (const ann of annotations) {
    const p = isSubplots ? Math.min(Math.max(0, ann.panelIndex), panelCount - 1) : 0;
    plotlyAnnotations.push({
      text: ann.text,
      xref: axisRef('x', p),
      yref: axisRef('y', p),
      x: ann.x,
      y: ann.y,
      showarrow: false,
      font: { family: style.fontFamily, size: ann.fontSize, color: ann.color },
    });
  }

  if (shapes.length > 0) layout.shapes = shapes;
  if (plotlyAnnotations.length > 0) layout.annotations = plotlyAnnotations;

  return { data: traces, layout, widthPx, heightPx };
}
