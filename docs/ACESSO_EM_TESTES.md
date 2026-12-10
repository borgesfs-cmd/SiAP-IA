# Acesso temporariamente aberto para avaliação da plataforma

Flávio confirmou em 10/12/2026 que esta fase ainda não utiliza dados reais e solicitou retirar temporariamente a senha para que outras pessoas avaliem a plataforma.

O próprio endereço operacional pode funcionar sem login quando o servidor recebe `SYNAPSI_TESTE_ABERTO=1`. A interface mostra um aviso de ambiente de testes e informa que os registros são fictícios e compartilhados entre os avaliadores. A liberação usa o mesmo núcleo e o mesmo banco desta fase, sem criar outro sistema.

A configuração é exclusiva do servidor: parâmetros de URL, armazenamento do navegador e cookies não podem habilitá-la. Quando a liberação está ativa, visitantes não recebem cookies de autenticação que permaneçam válidos depois do encerramento. A senha existente é preservada no segredo `APP_PASSWORD`.

Para voltar ao acesso privado: definir `SYNAPSI_TESTE_ABERTO=0` (ou remover essa variável) e publicar novamente. Ausência da variável mantém a exigência de autenticação. Antes de iniciar o uso com dados reais, reativar a proteção.

Permanecem ativos os controles de origem das requisições, validação de arquivos, revisão e aprovação de documentos, auditoria e regras de uso dos instrumentos. A retirada temporária da senha não equivale à homologação clínica das funcionalidades.

Testes verificam entrada sem senha, identificação visual, criação de trabalho em modo aberto, ausência de sessão emitida aos visitantes, impossibilidade de ativar o modo pelo cliente e restauração do bloqueio quando a liberação termina. A homologação de navegador percorre o mesmo fluxo fictício nos modos privado e aberto.
