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
