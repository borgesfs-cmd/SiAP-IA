# Synapsi — consolidação e integração web

Data: 10/12/2026. Repositório oficial: https://github.com/borgesfs-cmd/Synapsi

## O que foi reunido

O nome anterior do repositório era `SiAP-IA`. A renomeação preservou seu ID, histórico e branches. O pacote Python `siap`, identificadores de banco e nomes de implantação permanecem compatíveis.

Foram reunidas as branches de segurança/integridade, fluxo de avaliações, baterias de pesquisa, qualidade psicométrica, interface operacional e acervo privado. O commit de consolidação tem os respectivos históricos como pais; não se trata de uma reconstrução dos serviços a partir dos protótipos.

| Origem | Conteúdo preservado |
| --- | --- |
| `feat/synapsi-psicometria` | Fluxo administrativo, baterias versionadas, diagnóstico de dados, rejeição de estimativas inválidas e testes |
| `prp/ciclo-1-seguranca` | Produção com PostgreSQL/TLS explícitos, autenticação e invalidação de sessão, preservação de auditoria/SATEPSI na restauração |
| `synapsi-interface-operacional` | Oficina e sessões fictícias, laboratório científico, análises educacionais e verificações visuais |
| `feature/acervo-privado` | Serviços e interfaces de curadoria e recuperação lexical privada |
| Publicação Vercel anterior | Captura do HTML servido em `web/demonstracao-recuperada.html` e cinco imagens `neural-*.webp` |

A captura HTML não é uma recuperação integral dos cinco endpoints científicos da demonstração. A publicação anterior continua recuperável pelo histórico do Vercel: `dpl_Faz2jGqPpcPUL1eCAVp7aubvoTDS`. Seu endereço imutável é https://synapsi-demo-8kggc33nq-borgesfs-cmds-projects.vercel.app. A proteção de acesso do Vercel pode exigir autenticação.

## Arquitetura operacional

`web/operacional.html` e `web/workspace.js` → `/api/core/*` (`api/core.py`) → `siap/web_api.py` → serviços existentes em `siap/` → mesmo PostgreSQL utilizado pelo Streamlit.

A interface web não tem um banco em localStorage. A senha não é enviada a GitHub nem incluída no HTML/JavaScript. O banco não fica no GitHub: ali são versionados código, migrações e documentação.

| Área | Situação nesta interface web |
| --- | --- |
| Autenticação | Senha do servidor, cookie assinado Secure/HttpOnly/SameSite=Strict, oito horas, invalidação ao trocar senha e encerramento da sessão |
| Avaliações | Criar por finalidade, consultar casos codificados e pendências, registrar entrevistas/observações |
| Instrumentos | Consultar catálogo, cadastrar instrumento/versão, registrar nova consulta SATEPSI com evidência e finalidades |
| Baterias | Salvar coleções de referências e revisões imutáveis no PostgreSQL; não representa liberação profissional |
| Aplicação | Registro individual ou coletivo, com a mesma verificação SATEPSI por finalidade usada pelo Streamlit |
| Resultados | Transcrição de escores e classificação da fonte oficial com referência obrigatória |
| Documentos | Criar rascunho, editar seções, revisar, aprovar com autoria explícita, emitir conteúdo congelado e baixar Word/PDF com aceite |
| Perfil e auditoria | Perfil do profissional e consulta aos eventos; sem apagar histórico |
| Pesquisa | Importar CSV/XLSX anonimizados; qualidade de dados, descritivas, precisão e AFE calculadas por `siap.estatistica` |
| Análise qualitativa, consultor IA, AFC/TRI, laboratório educacional, acervo privado, backup/restauração, edição avançada de cadastros e estados de avaliação | Código e páginas Streamlit preservados; telas ainda não portadas integralmente para esta interface web |

A exportação web mantém o marcador de identificação da pessoa avaliada para preenchimento no documento final. Não há cálculo de normas, itens ou chaves de testes comerciais. Resultados clínicos são transcritos; as análises de pesquisa são calculadas pelas rotinas científicas existentes.

O banco clínico operacional é único. A oficina fictícia e o acervo legado mantêm seus contratos de isolamento anteriores; não foram conectados ao banco clínico nem receberam dados dele. A unificação futura desses repositórios exige uma migração específica, preservando a separação lógica entre registros profissionais, simulações e fontes de conhecimento.

## Configuração

No Vercel, projeto `synapsi-demo`, configurar como segredos `DATABASE_URL` e `APP_PASSWORD`, e `SIAP_AMBIENTE=producao`. Em produção, a conexão exige PostgreSQL com TLS. Nenhuma falha pode provocar troca para SQLite. A API não executa migrações em requisições concorrentes.

O Vercel usa `api/requirements.txt` para a função HTTP. Streamlit e as dependências de desenvolvimento continuam em `requirements.txt`; o núcleo não depende de uma segunda implementação JavaScript das análises.

Migração por implantação:

```bash
python -m scripts.migrar
```

Esse comando exige variáveis de ambiente já configuradas. Nunca colocar credenciais no comando versionado ou em logs. A revisão esperada pela API é `0007`; revisão diferente bloqueia o atendimento até a atualização correspondente do código/banco.

Limites da interface HTTP: formulários até 2 MB; arquivos individuais até 1 MB; análises até 10.000 linhas e 40 colunas numéricas; AFE até 20 colunas. Na alteração de parâmetros, a interface limpa o resultado anterior para evitar associá-lo ao conjunto/método errado.

## Banco e preservação

O projeto Neon identificado é `siap-ia`, região São Paulo, PostgreSQL 18, branch `production`. Foi aplicada transacionalmente a migração aditiva `0006` → `0007`: criação de `baterias_pesquisa` e `itens_bateria_pesquisa`, atualização da versão e registro de auditoria.

Conferência antes/depois: uma avaliação, 14 instrumentos, 15 versões e nenhum documento emitido, sem exclusões. Os 34 eventos de auditoria anteriores permaneceram; a migração adicionou um evento, totalizando 35. Nenhuma consulta SATEPSI foi fabricada, nenhuma bateria clínica ou resultado real foi criado durante os testes.

## Validação e limites da evidência

A primeira publicação de integração foi validada em navegador autenticado: entrada, leitura da base existente, baterias, pesquisa e auditoria; console sem erros. Os testes HTTP usam dados fictícios e bancos isolados, cobrindo autenticação, CSRF, entrada inválida, transação, persistência compartilhada, referências e bloqueios SATEPSI, revisões de baterias, documentos/exportação e análises.

Na primeira consolidação, GitHub Actions executou 334 testes aprovados em Python 3.12 e 3.14, incluindo o PostgreSQL descartável. A ampliação posterior do cadastro/verificações acrescentou um teste de contrato. O resultado final deve ser conferido no workflow do commit implantado.

Essas verificações não são uma homologação clínica ou regulatória de todos os instrumentos. O restante das telas preservadas continua sujeito aos próprios critérios e testes.
