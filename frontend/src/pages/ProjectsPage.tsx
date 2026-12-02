import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { FolderOpen, Home, LineChart, Plus, Trash2, Users } from 'lucide-react';
import { api, ApiError } from '../api/client';
import type { PlotProjectSummary } from '../types';

export const ProjectsPage: React.FC = () => {
  const navigate = useNavigate();
  const [projects, setProjects] = useState<PlotProjectSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    try {
      setProjects(await api.listProjects());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Erro ao listar projetos');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleDelete = async (p: PlotProjectSummary) => {
    if (!confirm(`Excluir o projeto "${p.name}"?`)) return;
    try {
      await api.deleteProject(p.id);
      setProjects((prev) => prev.filter((x) => x.id !== p.id));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Erro ao excluir projeto');
    }
  };

  return (
    <div className="flex-1 overflow-y-auto p-6">
      <div className="max-w-5xl mx-auto space-y-5">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-lg font-semibold text-[#0F172A]">Projetos de Gráficos Salvos</h1>
            <p className="text-sm text-[#475569]">
              Reabra figuras completas com arquivos, painéis, cores e anotações preservados.
            </p>
          </div>
          <button
            onClick={() => navigate('/studio')}
            className="px-3.5 py-2 text-xs font-medium bg-[#0E7490] hover:bg-[#155E75] text-white rounded-md flex items-center gap-1.5 cursor-pointer"
          >
            <Plus className="w-4 h-4" />
            <span>Novo gráfico</span>
          </button>
        </div>

        {error && (
          <div className="text-xs text-[#BE123C] bg-rose-50 border border-rose-200 rounded px-3 py-2">{error}</div>
        )}

        {loading ? (
          <div className="text-sm text-[#64748B] py-12 text-center">Carregando projetos...</div>
        ) : projects.length === 0 ? (
          <div className="bg-white border border-dashed border-[#CBD5E1] rounded-lg p-12 text-center">
            <div className="text-sm font-medium text-[#0F172A]">Nenhum projeto salvo ainda</div>
            <p className="mt-1 text-xs text-[#64748B]">
              Monte um gráfico no Estúdio e clique em "Salvar projeto" para guardá-lo na sua Home ou em um diretório
              compartilhado.
            </p>
          </div>
        ) : (
          <div className="bg-white border border-[#DCE3EB] rounded-lg divide-y divide-[#DCE3EB]">
            {projects.map((p) => (
              <div key={p.id} className="p-4 flex items-center justify-between gap-4 hover:bg-slate-50/70">
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <LineChart className="w-4 h-4 text-[#0E7490] shrink-0" />
                    <span className="font-semibold text-sm text-[#0F172A] truncate">{p.name}</span>
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 text-[11px] rounded bg-slate-100 text-[#475569]">
                      {p.workspace_kind === 'private' ? (
                        <Home className="w-3 h-3" />
                      ) : (
                        <Users className="w-3 h-3" />
                      )}
                      {p.workspace_name}
                    </span>
                  </div>
                  {p.description && <p className="mt-0.5 text-xs text-[#475569]">{p.description}</p>}
                  <div className="mt-1 text-[11px] text-[#64748B] tabular-nums">
                    {p.series_count} série(s) · atualizado em{' '}
                    {new Date(p.updated_at).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' })}
                    {p.created_by_name ? ` · por ${p.created_by_name}` : ''}
                  </div>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  <button
                    onClick={() => navigate(`/studio?project=${p.id}`)}
                    className="px-3 py-1.5 text-xs font-medium bg-[#ECFEFF] text-[#0E7490] border border-cyan-200 rounded hover:bg-cyan-100 flex items-center gap-1.5 cursor-pointer"
                  >
                    <FolderOpen className="w-3.5 h-3.5" />
                    <span>Abrir no Estúdio</span>
                  </button>
                  {(p.my_role === 'owner' || p.my_role === 'editor') && (
                    <button
                      onClick={() => handleDelete(p)}
                      className="p-1.5 text-slate-400 hover:text-[#BE123C] rounded hover:bg-rose-50 cursor-pointer"
                      title="Excluir projeto"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
