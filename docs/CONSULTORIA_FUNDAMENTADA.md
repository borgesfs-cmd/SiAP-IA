# Consulta fundamentada ao acervo privado

A interface web conecta o trabalho selecionado à base privada de fichas metodológicas revisadas. A consulta documental não chama IA nem produz hipóteses clínicas novas: recupera fundamentos autorais e perguntas de conferência, mostra a referência original/localizador e evidencia as limitações. A síntese generativa opcional usa o consultor Claude já existente, com chave própria e consentimentos explícitos. Não foi exercitada com uma API real sem a chave do usuário.

## Proveniência e cobertura

Somente fichas explícitas no formato `synapsi-ficha-1`, versão 1, com revisão editorial, escopo, temas, resumo, localizador, conferências e limites são elegíveis. Títulos de arquivos, fontes pendentes e anotações sem esse contrato não geram respostas. O runtime consulta exclusivamente `synapsi_kb.referencias_revisadas`, no banco separado `synapsi_knowledge`; nunca usa o banco operacional como fallback de conhecimento.

Recuperação local por termos normalizados e área; não é busca semântica neural nem leitura integral de livros. Exige coincidência temática na pergunta e nos tópicos da ficha. Sem suporte, abstém-se e informa a necessidade de incorporar uma fonte específica. Cada resultado apresenta hash/versão da ficha e referência. O trecho exibido é da síntese editorial, não uma falsa citação literal da obra original. Revisão editorial não equivale a homologação clínica, revisão independente ou comprovação de pertinência para uma interpretação individual.

As primeiras fichas são metodológicas e delimitadas. Não fornecem normas, conversões ou critérios diagnósticos específicos. A importação anterior de metadados do Drive não se transforma automaticamente em fontes revisadas.

## Privacidade e acesso

A área do acervo exige a senha administrativa existente e uma sessão independente, `__Host-synapsi-kb`, de uma hora, Secure/HttpOnly/SameSite=Strict, com audiência própria. O modo aberto de testes não concede esse acesso, e o cookie normal da aplicação não pode se fazer passar pelo cookie do acervo. Sair do acervo preserva o acesso à demonstração; sair da aplicação encerra também a sessão do acervo.

O runtime usa uma credencial específica que só lê a view de referências revisadas, sem permissão para originais, fontes brutas ou alterações. A credencial fica cifrada no servidor Vercel, somente no ambiente de produção. Nenhum arquivo do Drive, nome interno, chave ou nota privada entra no bundle público do repositório. As consultas e respectivas fontes ficam na memória da página, são limpas ao navegar e podem ser exportadas pelo usuário autenticado. Não são gravadas nos casos compartilhados nem aplicadas a documentos.

Auditoria operacional registra apenas modo, status, hash da pergunta e IDs/hashes das fontes; não registra pergunta, notas ou conteúdo do caso. Esses metadados não são uma assinatura digital nem uma verificação da verdade científica das sugestões.

## Síntese generativa opcional

A configuração privada verifica a chave do Claude consultando metadados de modelo, cifra a chave com o mecanismo existente, guarda consentimento e nunca retorna o segredo. O modo documental funciona sem chave. Nesta fase só são permitidos dados fictícios; cada chamada generativa requer autorização específica para envio pseudonimizado e confirmação de dados sintéticos, além da política do servidor e do consentimento existente no perfil. O uso da API pode gerar cobrança de tokens.

O modelo recebe pergunta, contexto textual limitado e fichas recuperadas como dados não confiáveis, sem ferramentas de execução. Não recebe imagens, áudios, gabaritos nem medidas extraídas dos desenhos. Cada sugestão precisa citar uma ficha recuperada e um trecho literal do resumo editorial; referências de evidência devem pertencer ao caso. Citações/trechos falsos, evidências inexistentes, identificadores detectáveis e números novos fazem a resposta falhar sem aplicação. Isso verifica estrutura e rastreabilidade, sem provar implicação semântica ou validade clínica; revisão profissional continua necessária.

## Validação

Testes com dados e clientes sintéticos verificam recuperação por tema/área, fontes pendentes ou sem contrato, controles negativos, abstenção, revogação, não envio de imagem/gabarito, consentimento e rejeição de citação falsa/evidência inexistente/número novo. Testes HTTP cobrem segregação do acesso mesmo no modo público, cookies com audiências distintas, saída, rotação de senha, configuração cifrada de chave e ausência de gravação da consulta nos casos. Chromium testa login privado, recuperação com referência, abstenção e retorno à demonstração em modos privado e aberto.

Esses casos foram construídos junto com a funcionalidade. Não são um benchmark independente nem validação clínica do consultor. Síntese real do provedor depende de chave, modelo disponível, avaliação com referências e revisão profissional de cenários antes de uso além dos dados fictícios.
