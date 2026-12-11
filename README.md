# Synapsi

> Nome oficial do produto: **Synapsi**. A denominação anterior SIAP-IA é mantida apenas em referências históricas e identificadores técnicos necessários à compatibilidade.

**Sistema Inteligente de Avaliação Psicológica** — uso pessoal e não comercial.

Versão atual: **MVP + Consultor IA, Análise qualitativa, Painéis e Estatística de pesquisa**, com interface redesenhada (modos claro e escuro, página inicial com primeiros passos, ajuda “Como usar” em cada página).
- **Pesquisa (estatística):** bases anonimizadas (CSV/XLSX), descritivas, alfa e ômega, análise de itens, análise fatorial exploratória e **confirmatória** (validada contra o lavaan) e TRI (2PL e resposta graduada). Inclui um conjunto de exemplo simulado.
- **Painéis:** visão geral do trabalho, percentis transcritos por avaliação, linha do tempo e comparativo entre avaliações.
- **🔑 Chave da API:** cole a chave do Claude no próprio app; ela é testada e guardada criptografada.
- **Consultor IA (opcional):** sugestões metodológicas, revisão de redação e códigos qualitativos via API do Claude, com texto pseudonimizado e consentimento prévio. Basta colar a chave na aba 🔑 Chave da API (uso cobrado pela Anthropic).
- **Análise qualitativa:** livro de códigos, codificação de trechos literais de entrevistas, matriz e evidências.
- **Exportações:** documentos em **PDF** e Word; **registro documental** completo de cada avaliação; **relatório de pesquisa** com tabelas APA.
- **Biblioteca de textos:** seus modelos e frases, inseridos com um clique nos documentos.
- **Documentos psicológicos:** laudo, atestado, relatório, parecer e declaração (estrutura da Res. CFP 06/2019). Rascunho montado com os dados da avaliação, aprovação com confirmação de autoria, emissão com código de integridade (SHA-256), retificação e arquivo Word. **O nome da pessoa avaliada é digitado só na hora de baixar o arquivo e nunca é gravado.**
- **Avaliações:** caso identificado só por código (AV-AAAA-NNN), finalidade, perfil (faixa etária, idade, escolaridade), demanda, entrevistas/observações, instrumentos aplicados e resultados transcritos do manual. O sistema recusa textos com CPF, e-mail ou telefone.
- **Finalidades:** Psicodiagnóstico, Avaliação neuropsicológica, Trânsito, Porte/posse de arma, Seleção, Treinamento e Pesquisa, além das que você incluir.
- **Catálogo de testes:** cadastro, versões independentes (ex.: d2 e d2-R), busca e edição com histórico.
- **Monitor SATEPSI (modo assistido):** você consulta o [site oficial](https://satepsi.cfp.org.br/) e registra a situação com evidência; o sistema bloqueia uso profissional de tudo que não estiver favorável **e** dentro da validade (padrão 90 dias). A verificação pode valer para todas as finalidades ou só para algumas. Um teste bloqueado não pode ser registrado numa avaliação.
- **Auditoria e backup:** toda alteração é registrada; backup integral em JSON e **restauração** pela própria tela.

O inventário inicial (15 testes / 16 versões, incluindo HTP) entra como **não verificado**, portanto bloqueado.

> O sistema não armazena identificação direta de pessoas avaliadas e não substitui o julgamento profissional.

## Integração web — 10/12/2026

Repositório oficial: [borgesfs-cmd/Synapsi](https://github.com/borgesfs-cmd/Synapsi). A interface web privada passa a chamar o núcleo Python existente e o mesmo PostgreSQL do Streamlit. Avaliações, baterias, aplicação/resultados, documentos, catálogo/SATEPSI, perfil, auditoria e análises de pesquisa estão conectados. Veja [arquitetura, validação e funcionalidades ainda mantidas no Streamlit](docs/INTEGRACAO_WEB.md).

## Dashboard e consultoria técnica

A interface web inclui dashboard por trabalho, filtros, percentis transcritos, cálculo aritmético com regra informada, descrição visual de desenhos e integração profissional. Veja [limites e validação](docs/DASHBOARD_E_APOIO.md) e a [matriz de competências e habilidades](docs/COMPETENCIAS_E_HABILIDADES.md). A matriz distingue recursos entregues de habilidades ainda em desenvolvimento.

## Consultoria fundamentada ao acervo privado

A consulta por trabalho recupera fichas metodológicas revisadas com referência, localizador, versão/hash e limites. Exige uma sessão privada própria, mesmo com a demonstração aberta. O modo documental não chama IA; a síntese generativa opcional exige chave e consentimento. Veja [funcionamento e validação](docs/CONSULTORIA_FUNDAMENTADA.md).

## Como usar
O sistema roda na nuvem e é acessado pelo navegador (não precisa instalar nada no Mac).
Siga **[docs/IMPLANTACAO.md](docs/IMPLANTACAO.md)** para colocá-lo no ar (≈20 minutos, gratuito).

## Desenvolvimento
```bash
pip install -r requirements.txt -r requirements-dev.txt
pytest -q
streamlit run app.py
```
O GitHub Actions roda os testes a cada envio. Regras do projeto para o Claude: [CLAUDE.md](CLAUDE.md).

## Documentos
- [Documento Mestre v1.1](docs/DOCUMENTO_MESTRE.md)
- [Histórico da conversa de planejamento](docs/HISTORICO_CONVERSA.md)
- [Guia de implantação](docs/IMPLANTACAO.md)

Referências: [SATEPSI](https://satepsi.cfp.org.br/) · [CFP](https://site.cfp.org.br/) · LGPD (Lei nº 13.709/2018).


### Padrão de desenvolvimento de qualquer avaliação

O dashboard oferece uma estrutura comum a todas as finalidades e entradas, inclusive
processos sem testagem: demanda e hipóteses; procedimentos e origem dos dados;
correção ou organização qualitativa; análise das evidências; interpretação fundamentada;
síntese integrada em resposta à demanda; convergências, divergências, alternativas,
limites, conduta e referências. Campos não aplicáveis devem ser justificados.

A redação integra entrevistas, observações, documentos e instrumentos disponíveis.
Dados fictícios, relatos, achados e hipóteses precisam ser identificados. A mesma
estrutura orienta o consultor do acervo, que continua limitado às fontes recuperadas.
O formulário não implementa interpretação automática, normas ou critérios específicos
de instrumentos. O desenvolvimento é salvo no registro auditado, junto dos IDs das
fontes disponíveis; integrações anteriores continuam compatíveis. A síntese é redação
para revisão profissional e não emite nem aprova documentos automaticamente.


### Modelos completos para demonstração

A galeria **Modelos completos** identifica casos pelo contexto `MODELO SYNAPSI V1`.
São dois casos por finalidade principal (14 no total), com registros de entrevista,
história, observações, planejamento/bateria, análise integrada e devolutiva. Cada
caso tem PDF, DOCX, gráfico PNG e um breve sinal sonoro explicitamente identificado
como teste do reprodutor, sem fala ou entrevista. Os cálculos usam tarefas autorais
e não simulam normas, percentis ou aplicações de instrumentos comerciais.

Os 16 documentos têm redação integral, permanecem como rascunhos demonstrativos e
podem ser exportados sem atribuir autoria ao perfil profissional configurado.
Modelos não recebem aprovação ou emissão profissional. O encerramento dos casos é
administrativo, não valida métodos ou conclusões. As sete baterias salvas são
coleções de referências para planejamento, não foram aplicadas aos personagens e
não alteram a elegibilidade de nenhum instrumento.

Instalação explícita, somente em ambiente aberto de testes:
`python -m scripts.popular_modelos --url https://seu-endereco --aplicar`.
Sem `--aplicar`, o comando apenas mostra o manifesto. Reexecuções retomam dados
pelos marcadores e conferem os casos encerrados; não removem registros existentes.
O script não repete uma escrita cujo resultado seja incerto.
