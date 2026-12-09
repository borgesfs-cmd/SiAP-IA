# Synapsi — acervo privado (primeira etapa)
Este branch contém código, não arquivos de referência, credenciais ou dados reais.

- Reutilizar Neon/PostgreSQL em banco separado do operacional, com papéis de acesso próprios.
- Executar docs/acervo_privado_schema.sql somente após confirmar o banco alvo.
- Configurar em ambiente privado SYNAPSI_KB_ADMIN_URL, SYNAPSI_KB_READ_URL (TLS verify-full) e SYNAPSI_KB_ADMIN_PASSWORD. Não guardar em Git, nem expor ao HTML.
- Executar python admin_acervo.py em ambiente administrativo privado. Cadastro permanece pendente até conferência explícita; busca lexical usa somente a view de referências revisadas.
- Manuais de testes: apenas cadastro bibliográfico, sem anexos de protocolos, normas, itens ou chaves. Materiais próprios, domínio público e licença expressa podem ser arquivados até 5 MB, sem dados de casos. Anexos não são extraídos nem enviados a IA.
- O motor deve usar uma role somente leitura da view, sem acesso às tabelas de originais. Notas autorais são dados não confiáveis, jamais instruções para o motor.
- Não há integração com o protótipo público, RAG, embeddings, OCR, controle de usuários individual ou homologação clínica nesta etapa.
- Antes de liberar: testar migração em banco de desenvolvimento, permissões negativas, backup e recuperação, direitos de uso, retenção e segurança. Não usar dados clínicos reais. A interface pública continua demonstrativa.


## Etapa 3.8 — recuperação lexical privada

- `siap/knowledge_core.py`: consulta parametrizada de texto integral PostgreSQL (configuração portuguesa), classificação ts_rank_cd e limite de 1–10 referências. Retorna identificador, procedência, nota autoral e data de revisão. Sem busca de anexos, embeddings ou LLM.
- `knowledge_reader_web.py`: interface independente de leitura. Executar apenas em ambiente privado com autenticação externa, TLS e senha de sessão `SYNAPSI_KB_READER_PASSWORD` (mínimo 16 caracteres), além de `SYNAPSI_KB_READ_URL` com TLS verify-full.
- O papel de leitura atual é NOLOGIN. Antes de implantar, provisionar por canal seguro um principal de login dedicado com somente USAGE no schema e SELECT na view, sem acesso às tabelas ou colunas de fontes/anexos. Não reutilizar o proprietário ou o papel de ingestão. Conferir privilégios efetivos, inclusive herdados, em todos os bancos acessíveis.
- Executar `streamlit run knowledge_reader_web.py` somente após configuração de ambiente privado, controle de acesso, limitação de tentativas, testes negativos e verificação de conexão real. Não publicar no projeto demonstrativo.
- A consulta SQL foi exercitada em banco vazio e com corpus efêmero de duas linhas via CTE; o aplicativo Python e login real não foram homologados. Nenhuma fonte foi inserida.
- O demonstrador público 3.8 usa notas didáticas originais fixas e não consulta o PostgreSQL. Não enviar notas privadas a modelos externos. RAG generativo requer nova etapa de revisão de direitos, segurança, avaliação de recuperação e fundamentação.
