# MD Data Hub — Repositório Local & Estúdio de Gráficos para Dinâmica Molecular

Aplicação web local e portável (Windows ↔ Linux) com login restrito para usuários cadastrados, pastas pessoais (*Home*), diretórios compartilhados por permissão, visualização tabular estilo Excel (AG Grid + Polars) e estúdio de gráficos com preview em tempo real (Plotly.js) e exportação em PNG (150/300/600 DPI), SVG e PDF vetorial.

## Como rodar (sem Docker — apenas Python 3.10+)

O frontend já vai compilado dentro de `backend/static/`. Na máquina de destino (Windows ou Linux), **não é necessário ter Node.js instalado**.

### Windows (testes e demonstração)
1. Opcional: copie `.env.example` para `.env` e ajuste `ADMIN_PASSWORD`, `SECRET_KEY` e `PORT`.
2. Dê duplo clique em **`iniciar.bat`** (ou execute `.\iniciar.bat` no terminal).
3. O terminal exibirá o endereço local (`http://localhost:8000`) e o endereço na rede local (`http://<IP-DA-MAQUINA>:8000`) para outros computadores da rede acessarem.

### Linux (produção / máquina do laboratório)
1. Copie a pasta do projeto (incluindo a pasta `data/` caso queira migrar usuários, projetos e arquivos já existentes).
2. Dê permissão de execução e inicie:
   ```bash
   chmod +x iniciar.sh
   ./iniciar.sh
   ```

### Opcional: Docker Compose (Linux)
```bash
cp .env.example .env
docker compose up -d --build
```

## Credenciais iniciais
Na primeira inicialização com o banco vazio, a conta administradora definida em `.env` é criada automaticamente (padrão do `.env.example`: usuário **`admin`**, senha **`admin123`**). Recomenda-se trocar a senha em **Senha** no menu lateral ou editar `.env` antes da primeira execução.

## Gerar dados de demonstração (3 temperaturas × 3 réplicas)
Para testar imediatamente o fluxo de RMSD e RMSF com múltiplas réplicas (300K, 350K, 400K):
```bash
# Windows
.venv\Scripts\python.exe backend\scripts\seed_demo_md.py

# Linux
.venv/bin/python backend/scripts/seed_demo_md.py
```

## Portabilidade e backup
Todos os dados persistentes ficam exclusivamente dentro da pasta `data/`:
- `data/app.db` — banco SQLite (usuários, permissões, árvore de pastas, projetos de gráficos e presets cosméticos)
- `data/storage/blobs/` — arquivos armazenados de forma independente do sistema de arquivos (sem problemas entre Windows e Linux)

Para fazer backup ou migrar de um computador Windows para um computador Linux, basta copiar a pasta `data/` (com o servidor parado).

## Desenvolvimento (caso queira modificar o frontend)
```bash
cd frontend
npm install
npm run build   # gera o bundle atualizado em backend/static/
```
