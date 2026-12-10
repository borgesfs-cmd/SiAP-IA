# Dashboard e apoio à análise

Entrega de 10/12/2026. A interface web oferece dashboard por trabalho, filtros por instrumento e origem, gráfico de percentis transcritos de 0 a 100, tabela com referências, alertas e exportação JSON. Intervalos, comparadores, valores ausentes e inválidos ficam na tabela sem conversão inventada. Zero é um valor válido. Não se combinam percentis em média global; direção da medida, normas, erro e efeito de prática dependem de conferência profissional.

## Cálculo com dados informados

Motor aritmético de soma, média ou acertos, com até 200 itens completos. Itens invertidos exigem limites explícitos. A contagem usa gabarito informado e comparação textual sem distinguir caixa. Não existem itens, normas ou chaves comerciais embutidos. A regra informada precisa ser conferida para o instrumento e edição. Um resultado exploratório não é uma aplicação profissional e não libera instrumentos pelo SATEPSI. As regras existentes de aplicação permanecem inalteradas.

A prévia é recalculada no servidor e não salva registros. O salvamento requer confirmação, preserva método, respostas, regra e fonte num registro versionado do caso e registra seu hash em auditoria. Alterações manuais posteriores não se fazem passar pelo cálculo conferido: a evidência divergente é excluída do dashboard, com alerta. O hash não é assinatura nem certificação. O snapshot usa o registro de avaliação existente, integra o backup transacional e não altera o schema do banco. A leitura humana nos registros/documentos omite o bloco de metadados; o backup e a exportação JSON preservam a evidência completa.

## Desenhos

Leitura de até seis imagens do mesmo processo, com identificação Casa/Árvore/Pessoa/Outro fornecida pelo profissional. Medição por pixels abaixo de limiar escolhido, composição de transparência sobre branco, análise de cópia com lado máximo de 1024 pixels e caixa relativa das marcas. Os originais permanecem íntegros. Imagens totalmente brancas, escuras ou com marcas nas bordas recebem observações de qualidade. O conjunto incompleto é identificado.

É uma descrição da imagem, sem reconhecimento de objetos ou inferência de personalidade, saúde mental ou diagnóstico. Sombra, texto, recorte e iluminação afetam as medidas; elas não representam pressão do traço ou tamanho físico. OCR de folhas de resposta e correção por reconhecimento de respostas ainda não estão implementados. Hipóteses projetivas automáticas não foram implantadas; requerem base científica específica e integração do inquérito e da avaliação pelo profissional.

## Integração profissional

Formulário para pergunta avaliativa, hipótese, evidências convergentes, divergências, alternativas, limites, conduta e referências. A autoria é profissional e não há diagnóstico ou aptidão automáticos. Todas as conclusões e documentos continuam sujeitos à revisão e aos controles de aprovação existentes.

Fontes metodológicas consultadas: documentação oficial Pillow (operações Image.histogram, point e getbbox), https://pillow.readthedocs.io/en/stable/reference/Image.html; NIST, percentis e estatísticas de ordem, https://www.itl.nist.gov/div898/handbook/prc/section2/prc262.htm. Essas referências fundamentam as operações matemáticas/visuais, sem validar interpretações psicológicas de desenhos.
