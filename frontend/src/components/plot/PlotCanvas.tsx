import React, { useEffect, useRef } from 'react';
import Plotly from 'plotly.js-dist-min';
import type { BuiltPlotlySpec } from './buildPlotlySpec';

interface Props {
  spec: BuiltPlotlySpec;
  hasData: boolean;
}

export const PlotCanvas: React.FC<Props> = ({ spec, hasData }) => {
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    if (!hasData) {
      Plotly.purge(el);
      return;
    }

    Plotly.react(el, spec.data as Plotly.Data[], spec.layout as Partial<Plotly.Layout>, {
      responsive: false,
      displaylogo: false,
      modeBarButtonsToRemove: ['lasso2d', 'select2d', 'toImage'],
    });
  }, [spec, hasData]);

  useEffect(() => {
    const el = containerRef.current;
    return () => {
      if (el) Plotly.purge(el);
    };
  }, []);

  if (!hasData) {
    return (
      <div className="flex-1 flex items-center justify-center p-8 text-center">
        <div className="max-w-md bg-white border border-dashed border-[#CBD5E1] rounded-lg p-8">
          <div className="text-sm font-semibold text-[#0F172A]">Nenhum dado selecionado</div>
          <p className="mt-1.5 text-xs text-[#64748B] leading-relaxed">
            Clique em <b>Adicionar arquivos</b> no topo para escolher um ou mais arquivos{' '}
            <span className="mono-data">.dat</span> / <span className="mono-data">.xvg</span> (por exemplo, suas réplicas
            em 300K, 350K e 400K) e ajustar o gráfico em tempo real.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex-1 overflow-auto p-6 flex items-start justify-center bg-[#EEF2F6]">
      <div className="bg-white border border-[#CBD5E1] shadow-xs rounded-sm overflow-hidden">
        <div ref={containerRef} />
      </div>
    </div>
  );
};
