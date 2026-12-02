# Design Specification — MD Data Hub (Repositório Local & Estúdio de Gráficos para Dinâmica Molecular)

**Data:** 2026-12-02  
**Status:** Pronto para aprovação do usuário (pós-revisão técnica)  
**Escopo:** Projeto completo (v1)

---

## 1. Intenção e Porquê

Pesquisadores de dinâmica molecular (MD) acumulam dezenas de arquivos tabulares de saída (`rmsd.dat`, `rmsf.dat` e similares) distribuídos por múltiplas réplicas e temperaturas (por exemplo, 3 réplicas × 3 temperaturas). Hoje, a análise e a finalização visual desses gráficos são feitas em scripts Python, o que torna a iteração cosmética (cores, fontes, legendas, limites de eixo, divisão em painéis) lenta e repetitiva.

Este projeto cria uma aplicação web local e portável para um grupo restrito de usuários com dois propósitos integrados:
1. **Repositório organizado e controlado por usuário:** cada membro acessa com login e senha, mantém sua pasta pessoal (*home*) e pode criar diretórios compartilhados com colegas selecionados, enviando e baixando arquivos diretamente pela interface web.
2. **Inspeção tabular e estúdio visual instantâneo:** abrir arquivos `.dat` diretamente como planilhas e montar figuras científicas (curvas sobrepostas ou divididas em painéis) com customização estética completa e *preview* em tempo real no navegador, sem reexecutar scripts Python a cada ajuste.

A aplicação será testada inicialmente no Windows, demonstrada na rede local (`localhost:porta` no host e `http://<IP>:porta` para outros computadores da rede) e posteriormente portada para uma máquina Linux.

---

## 2. Objetivos, Não-Objetivos e Anti-Objetivos

### Objetivos (v1)
- Acesso autenticado (login e senha) restrito a usuários previamente cadastrados.
- Gerenciador de arquivos web com pasta *home* privada por usuário e criação de diretórios compartilhados entre usuários escolhidos (com controle de permissão leitura vs. edição).
- Upload e download direto de arquivos (incluindo múltiplos arquivos e envio de pastas preservando subpastas, além de download de pasta/seleção em `.zip`).
- Visualização direta de arquivos tabulares (`.dat`, `.xvg`, `.csv`, `.tsv`, `.txt`) em formato de planilha interativa (estilo Excel) com estatísticas rápidas por coluna.
- Estúdio de gráficos com preview instantâneo no navegador, focado em fluxos de MD (RMSD, RMSF e outros), suportando:
  - Curvas sobrepostas no mesmo eixo (ideal para muitas réplicas).
  - Divisão em painéis / *subplots* em grade (ideal para separar temperaturas ou poucas réplicas).
  - Customização cosmética completa em tempo real.
  - Exportação em **PNG (alta resolução/DPI)**, **SVG vetorial** e **PDF vetorial**.
- Instalação facilmente portável entre Windows e Linux, concentrando banco de dados e arquivos em uma única pasta `data/`.

### Não-Objetivos (v1)
- Auto-cadastro público de usuários ou recuperação de senha por e-mail.
- Execução de simulações ou análise de trajetórias binárias (`.xtc`, `.dcd`, `.nc`) e visualização 3D de moléculas (`.pdb`).
- Edição colaborativa simultânea em tempo real (estilo Google Sheets).
- Escalabilidade multi-servidor / alta disponibilidade em nuvem.

### Anti-Objetivos (o que seria um fracasso mesmo funcionando tecnicamente)
- **Latência em ajustes visuais:** qualquer mudança cosmética no gráfico (cor, fonte, legenda, limites, layout de painéis) exigir chamada de re-renderização ao backend Python.
- **Portabilidade frágil:** exigir instalação manual de servidor PostgreSQL, Docker obrigatório ou bibliotecas nativas C problemáticas no Windows (como Cairo/GTK) para subir o sistema.
- **Travamento com dados reais de MD:** congelar a aba do navegador ao abrir ou plotar arquivos com 100.000+ linhas ou múltiplas réplicas simultâneas.
- **Vazamento entre usuários:** permitir que um usuário liste, baixe ou sobrescreva arquivos fora da sua *home* ou dos diretórios compartilhados com ele (inclusive via manipulação de caminhos/*path traversal*).

---

## 3. Restrições

- **Sistemas operacionais:** desenvolvimento e testes no Windows; execução final em máquina Linux. O mesmo pacote deve rodar em ambos sem alterações no código.
- **Acesso em rede local:** o servidor deve escutar em `0.0.0.0` (porta configurável, padrão `8000`) para atender tanto `localhost:<porta>` quanto outros computadores da rede via `http://<IP-do-host>:<porta>`.
- **Porta única e dependência mínima na máquina destino:** o frontend React é pré-compilado e servido como arquivos estáticos pelo próprio servidor FastAPI. A máquina Linux de destino só precisa de **Python 3.10+** (ou Docker, opcionalmente) — não precisa de Node.js instalado para rodar.
- **Cópia única para migração/backup:** todos os dados persistentes (banco SQLite e arquivos enviados) residem exclusivamente dentro do diretório `data/`. Copiar a pasta do projeto (ou apenas `data/` para outra instalação) migra integralmente o estado do sistema.
- **Somente bibliotecas gratuitas/open-source:** usar estritamente recursos gratuitos do **AG Grid Community** (sem recursos Enterprise licenciados).

---

## 4. Abordagens Consideradas e Escolha

Foram avaliadas quatro opções:
1. **Prototipagem 100% Python (Dash/NiceGUI + Pandas + SQLite):** descartada porque gerenciadores de arquivos com permissões granulares e painéis cosméticos extensos ficam engessados, além de depender de callbacks no servidor que prejudicam a fluidez.
2. **Tudo em Node.js (TypeScript + SQLite + React):** arquitetura simples em uma linguagem, mas exige Node.js na máquina destino e reduz a integração natural com ferramentas científicas Python no futuro.
3. **Containers com Docker Compose + PostgreSQL + Backend + Frontend:** excelente para servidor corporativo fixo, mas exige Docker e serviço de banco dedicado; a máquina atual de testes não possui Docker, adicionando atrito desnecessário à demonstração e à portabilidade.
4. **FastAPI (Python) + Polars + SQLite (via SQLAlchemy) + React (TypeScript) + AG Grid Community + Plotly.js *(Escolhida)*:** combina a interface profissional com preview de latência zero no navegador (React + AG Grid + Plotly.js) e leitura ultrarrápida de arquivos `.dat` (Polars) com a portabilidade sem serviços externos do SQLite (mantendo SQLAlchemy para facilitar migração futura para PostgreSQL, caso necessário).

---

## 5. Especificação Funcional e Decisões de Arquitetura

Itens marcados com `[Decisão do usuário]` refletem pedidos explícitos da conversa; itens marcados com `[Proposta do assistente]` são escolhas técnicas/funcionais adotadas para tornar o sistema coeso e prontas para validação na aprovação.

### 5.1. Usuários, Autenticação e Administração
- `[Decisão do usuário]` Login com usuário e senha apenas para usuários selecionados.
- `[Proposta do assistente]` **Dois papéis:** `admin` e `user`. Não existe tela pública de registro.
- `[Proposta do assistente]` **Primeiro acesso:** na inicialização com banco vazio, cria-se automaticamente uma conta `admin` definida por variáveis de ambiente (`ADMIN_USER`, `ADMIN_PASSWORD` no `.env`, com padrão `admin` / senha gerada ou padrão documentado no console + aviso para troca de senha).
- `[Proposta do assistente]` **Segurança de sessão:** senhas armazenadas com hash forte (`argon2` ou `bcrypt`); autenticação via token de sessão/JWT em cookie `HttpOnly` (`SameSite=Lax`, compatível com acesso por HTTP em rede local).
- `[Proposta do assistente]` **Painel de Administração (somente `admin`):** listar usuários, criar novo usuário (nome de exibição, username, senha inicial, papel), redefinir senha, ativar/desativar conta e alterar a própria senha (disponível para todos os usuários no menu de perfil).

### 5.2. Gerenciador de Arquivos, "Home" e Diretórios Compartilhados
- `[Decisão do usuário]` Cada usuário possui sua própria *home*, pode criar diretórios compartilhados entre usuários selecionados, e enviar/retirar arquivos diretamente.
- `[Proposta do assistente]` **Estrutura de raízes (*Workspaces*):**
  - **Minha Home:** criada automaticamente para cada usuário; acesso exclusivo ao proprietário (nem outros usuários nem o `admin` veem na listagem comum sem permissão).
  - **Diretórios Compartilhados:** qualquer usuário autenticado pode criar um diretório compartilhado, tornando-se seu `owner`, e convidar usuários selecionados da lista de contas ativas com papel **`viewer`** (visualizar tabela, gerar/exportar gráficos e baixar arquivos) ou **`editor`** (tudo do `viewer` + fazer upload, criar subpastas, renomear, mover e excluir arquivos/subpastas). Apenas o `owner` (ou um `admin`) pode alterar membros/permissões ou excluir o diretório compartilhado inteiro.
- `[Proposta do assistente]` **Armazenamento físico à prova de portabilidade Windows ↔ Linux:**
  - A árvore de diretórios e nomes originais dos arquivos ficam no SQLite (tabelas `workspaces`, `workspace_members`, `nodes`).
  - O conteúdo binário dos arquivos fica em `data/storage/blobs/<uuid>` (nome interno sem caracteres especiais).
  - **Motivo:** elimina estruturalmente vulnerabilidades de *path traversal*, evita problemas de sensibilidade a maiúsculas/minúsculas (NTFS vs. ext4) e limite de 260 caracteres no Windows ao copiar `data/` para o Linux, e torna renomear/mover pastas instantâneo.
- `[Proposta do assistente]` **Operações suportadas na interface de arquivos:**
  - Navegação em *breadcrumbs* + árvore lateral (Minha Home / Compartilhados comigo / Meus compartilhados).
  - Upload por botão ou *drag-and-drop* de múltiplos arquivos **e de pastas inteiras** (preservando a hierarquia de subpastas, essencial para subir diretórios de simulações como `300K/rep1/rmsd.dat`).
  - Download de arquivo individual com seu nome original; download de pasta ou de múltiplos arquivos selecionados como `.zip` gerado sob demanda.
  - Criar subpasta, renomear, mover entre pastas do mesmo workspace (ou copiar entre Home e Compartilhado), excluir com confirmação.
  - Busca/filtro rápido por nome ou caminho dentro do workspace (ex.: digitar `rmsd` para listar todos os `rmsd.dat` de todas as subpastas e selecioná-los de uma vez para o Estúdio de Gráficos).
  - Limite configurável por arquivo via `.env` (padrão `500 MB`).

### 5.3. Visualização de Arquivos de Dados em Tabela (Estilo Excel)
- `[Decisão do usuário]` Visualização direta de arquivos de dados em tabela (ex.: `.dat` de RMSD de dinâmica molecular) com experiência semelhante ao Excel; foco principal em `.dat`, incluindo suporte amplo a outros formatos tabulares científicos quando possível (como `.xvg` com ou sem múltiplos blocos separados por `&`).
- `[Proposta do assistente]` **Motor de leitura (Backend com Polars):**
  - Suporte nativo a `.dat`, `.xvg` (GROMACS — tanto tabela única quanto arquivos multi-bloco separados por `&`, expondo um seletor de bloco/conjunto na tabela e no Estúdio), `.csv`, `.tsv` e `.txt` tabulares.
  - **Detecção automática:** identifica delimitador (espaços múltiplos/whitespace, tabulação, vírgula, ponto-e-vírgula), ignora comentários (`#`, `@`, `;`), extrai metadados de cabeçalho quando presentes (como `@ title`, `@ xaxis label`, `@ yaxis label`, `@ s0 legend` em `.xvg` ou comentários `#Frame RMSD` do AMBER/cpptraj) e gera nomes padrão (`Col 1`, `Col 2`, ...) quando o arquivo não tem cabeçalho.
  - **Ajuste manual de parsing:** barra discreta no topo da tabela permite sobrescrever delimitador, número de linhas iniciais a pular, caractere de comentário e linha de cabeçalho, salvando a configuração de leitura e eventuais rótulos personalizados de coluna como metadados no SQLite (sem alterar o arquivo bruto em disco).
- `[Proposta do assistente]` **Interface tabular (Frontend com AG Grid Community):**
  - Grade virtualizada com paginação/carregamento sob demanda pelo backend (suportando arquivos com centenas de milhares de linhas sem travar o navegador).
  - Ordenação, filtragem por coluna, redimensionamento/reordenação de colunas e formatação numérica configurável (casas decimais / notação científica).
  - **Cópia para Excel (compatível com AG Grid Community):** cópia de célula única e de múltiplas linhas selecionadas via `Ctrl+C` (em formato TSV que cola direto nas colunas do Excel), além de ações rápidas "Copiar coluna" e "Copiar página visível" — sem depender de módulos pagos Enterprise.
  - Barra de resumo estatístico por coluna (contagem, mínimo, máximo, média, desvio padrão) calculada pelo Polars sobre 100% do arquivo.
  - **Proteção de dados brutos + edição segura:** abre em modo **somente leitura por padrão**. Para arquivos de até `50.000` linhas (e usuários com permissão de escrita), oferece botão **"Editar tabela"** para ajustar células; ao salvar, arquivos científicos (`.dat`/`.xvg`) sempre são salvos **como nova cópia** (`.dat`, `.csv` ou `.tsv`), preservando o dado bruto original e seus cabeçalhos/comentários intactos. Também permite exportar a tabela tratada em `.csv`/`.tsv`.
  - Botão de atalho **"Plotar este arquivo"** direto na barra da tabela.

### 5.4. Estúdio de Gráficos com Preview em Tempo Real
- `[Decisão do usuário]` Geração de diversos tipos de gráficos (ex.: RMSD e RMSF), suporte a curvas sobrepostas (muitas réplicas) e divisão em painéis/*subplots* (poucas réplicas, suportando painéis independentes/mistos com opção de sincronizar eixos ligada por padrão), customização cosmética completa com preview em tempo real, salvamento tanto de **projetos completos de gráfico** quanto de **presets cosméticos**, e exportação em PNG (alta resolução), SVG e PDF.
- `[Proposta do assistente]` **Fluxo multi-arquivo voltado para MD:**
  - Seleção de um ou vários arquivos simultaneamente (vindos da busca no gerenciador de arquivos ou adicionados via seletor dentro do próprio Estúdio, inclusive combinando arquivos da Home e de pastas compartilhadas, e escolhendo o bloco em arquivos `.xvg` multi-bloco).
  - Cada arquivo pode originar uma ou mais séries (escolhendo coluna X e coluna Y).
  - **Conversão rápida de unidades por série ou global:** fator multiplicativo/offset em X e Y (ex.: multiplicar frames por `0.002` para converter em `ns`, ou multiplicar RMSD em Å por `0.1` para `nm`), evitando editar o `.dat` original.
  - **Tipos de gráficos e templates iniciais:**
    - Linha (padrão RMSD / RMSF), Linha + Marcadores, Dispersão (*Scatter*), Área, Histograma / Distribuição, Boxplot e Violino.
    - Presets rápidos de configuração inicial: *RMSD temporal*, *RMSF por resíduo*, *Comparação estatística (Boxplot/Histograma)*.
- `[Decisão do usuário]` **Modos de layout (curvas sobrepostas + painéis independentes/mistos):**
  - **Curvas Sobrepostas:** todas as séries no mesmo par de eixos.
  - **Dividido em Painéis (*Subplots*):** grade configurável (`linhas × colunas`), atribuição de cada série (ou grupo) a um painel específico e controle de espaçamento horizontal/vertical.
  - **Sincronizar eixos (ativo por padrão) vs. Painéis independentes:** por padrão, os painéis herdam a configuração global de eixos e tipo de gráfico (ideal para comparar 300K / 350K / 400K em 1 clique). Ao desativar a sincronização em um painel, ele pode definir **tipo de gráfico próprio** (ex.: RMSD em linha no Painel 1 + Histograma do RMSD no Painel 2) e **rótulos, limites e escalas (linear/log) independentes** (ex.: RMSD em cima e RMSF embaixo).
- `[Proposta do assistente]` **Agrupamento de réplicas, transformações estatísticas exatas e desempenho:**
  - **Precisão científica em 100% dos dados (Polars no backend):** cálculos que alteram os dados — **Média ± Desvio Padrão** entre réplicas agrupadas, **média móvel (*rolling mean*)** com janela ajustável, e métricas/bins de **Histograma, Boxplot e Violino** — são sempre executados no backend via Polars sobre **100% das linhas originais** (em ~10–50 ms com *debounce* leve), nunca sobre dados previamente reduzidos.
  - **Alinhamento de réplicas para Média ± Desvio Padrão:** usa correspondência direta quando as grades X das réplicas são idênticas; quando diferirem em tamanho ou amostragem, aplica interpolação linear na interseção comum de X e exibe um aviso discreto no painel indicando que houve interpolação. Permite exibir ou ocultar as réplicas individuais mais claras ao fundo.
  - **Preview instantâneo (0 ms) para ajustes cosméticos:** após receber os dados prontos do backend (reduzidos via *downsampling* LTTB para até `15.000` pontos por série no preview interativo, preservando picos e vales), 100% das mudanças cosméticas (cores, fontes, legendas, limites, títulos, grades, margens, tema) atualizam o Plotly.js em memória no navegador sem nenhuma chamada ao servidor.
- `[Proposta do assistente]` **Painel de customização cosmética (organizado por abas):**
  - **Figura & Layout:** título principal, subtítulo, largura e altura (em `px` ou `cm`), proporção, margens (topo/base/esq/dir), cor de fundo externa e interna, tema base (*Publicação Científica* com moldura nos 4 lados, *Limpo/Minimalista*, *Apresentação/Escuro*).
  - **Séries:** nome na legenda, visibilidade (toggle), atribuição de painel, tipo da série (quando painel independente), paleta científica de um clique (*Okabe-Ito* acessível para daltônicos, *Viridis*, *Plasma*, *Tab10*, *Nature/Science*) ou cor individual por série, espessura de linha, estilo (sólida, tracejada, pontilhada, traço-ponto), opacidade, estilo/tamanho de marcador.
  - **Eixos & Grade:** rótulos X e Y (suportando símbolos como `Å`, `Δ`, subscritos/sobrescritos), família e tamanho de fonte (título, eixos, ticks), limites mínimo/máximo (automático ou manual), escala linear ou logarítmica, passo dos *ticks* (*dtick*), direção dos *ticks* (para dentro/fora), espelhamento de moldura (*box/spines*), grade principal e secundária (cor, opacidade, estilo) — globais ou sobrescritos por painel.
  - **Legenda & Anotações:** exibir/ocultar legenda, posição (fora à direita, topo, base, ou dentro em qualquer canto), orientação (vertical/horizontal), tamanho da fonte, fundo/borda da legenda, além de linhas de referência horizontais/verticais (ex.: limiar de RMSD ou região de sítio ativo em RMSF) e rótulos de texto opcionais.
- `[Decisão do usuário]` **Persistência de Projetos Completos de Gráfico e Presets Cosméticos:**
  - **Projetos de Gráfico salvos:** o usuário pode salvar a figura completa (referências aos arquivos/blocos, colunas X/Y, conversões de unidade, agrupamentos de réplicas, atribuições de painel, anotações, linhas de referência e toda a customização visual) na sua **Home** (privado) ou em um **Diretório Compartilhado** (onde colegas com permissão `viewer` podem abrir/exportar/duplicar e `editor` podem atualizar). Ao reabrir, o sistema revalida permissões nos arquivos referenciados e sinaliza claramente caso algum arquivo de origem tenha sido removido, permitindo substituí-lo sem perder o resto do layout.
  - **Presets Cosméticos:** salvamento separado apenas do estilo visual (fontes, paleta, dimensões, margens, tema, estilo de eixos/grade/legenda), privado do usuário ou opcionalmente compartilhado com o grupo, aplicável em 1 clique sobre qualquer novo gráfico.
- `[Proposta do assistente]` **Exportação fiel ao preview sem travar o navegador:**
  - **PNG:** escolha de DPI (`150`, `300`, `600 DPI`), calculado pela escala exata das dimensões da figura.
  - **SVG:** exportação vetorial direta pelo Plotly.js (pronto para Inkscape/Illustrator).
  - **PDF:** exportação vetorial gerada diretamente no navegador a partir do SVG renderizado (via `jsPDF` + `svg2pdf.js`), garantindo fidelidade visual ao preview e **zero dependências nativas de sistema operacional** (sem Cairo/GTK no Windows ou Linux).
  - **Resolução na exportação vetorial:** figuras com até `50.000` pontos totais são exportadas com `100%` dos pontos brutos; acima desse limite, aplica-se LTTB de alta densidade (`50.000` vértices distribuídos entre as séries — visualmente indistinguível em 300–600 DPI e gera arquivos SVG/PDF leves que abrem sem travar no Inkscape/Illustrator), informando o usuário com um aviso discreto.

### 5.5. Portabilidade, Estrutura e Execução (Windows ↔ Linux)
- `[Decisão do usuário]` Fácil portabilidade entre computadores; testes no Windows e execução final no Linux.
- `[Proposta do assistente]` **Organização do repositório:**
  - `backend/` — código FastAPI, modelos SQLAlchemy, parser Polars, serviços de arquivo/autenticação.
  - `frontend/` — código-fonte React + TypeScript + Vite (build gerado em `backend/static/`).
  - `data/` — diretório único de dados persistentes (`app.db` e `storage/blobs/`), ignorado pelo git.
  - `.env.example` — configuração de `HOST`, `PORT`, `DATA_DIR`, `SECRET_KEY`, `ADMIN_USER`, `ADMIN_PASSWORD`, `MAX_UPLOAD_MB`.
  - `iniciar.bat` (Windows) e `iniciar.sh` (Linux) — criam/reaproveitam ambiente Python (`uv` se disponível, senão `python -m venv`), instalam dependências de `backend/requirements.txt`, sobem o servidor em `0.0.0.0:<PORT>` e exibem no terminal a URL local (`http://localhost:<PORT>`) e o IP da rede local (`http://<IP>:<PORT>`).
  - `Dockerfile` e `docker-compose.yml` opcionais (com volume montado em `./data:/app/data`) para deploy alternativo em Linux com Docker.

---

## 6. O Que Fica a Cargo do Implementador

Os pontos abaixo não alteram o escopo do produto e podem ser definidos livremente na etapa de planejamento e implementação:
- Identidade visual detalhada da interface (layout de sidebar, tipografia da UI, esquema de cores, ícones, biblioteca de componentes como Tailwind/shadcn ou equivalente).
- Estrutura exata de rotas REST, schemas Pydantic, tabelas SQLite e índices SQLAlchemy (desde que respeitem o isolamento por workspace/permissões e o armazenamento por `storage_key`).
- Algoritmo específico de *downsampling* LTTB (em Python/Polars ou NumPy) e tamanho de página da tabela AG Grid.
- Detalhes da conversão SVG→PDF com fontes embutidas padrão (ex.: Helvetica/Arial/Times) para evitar problemas de renderização de acentos e símbolos como `Å`.
- Organização da suíte de testes automatizados (backend com `pytest` e verificação de frontend/build).
