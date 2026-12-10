# Entradas independentes, documentos e materiais de correção

Atualização: 10/12/2026.

## Entrar pelo trabalho necessário

A tela inicial oferece avaliação completa, somente correção, correção e documento ou revisão de documento. As telas de correção e documentos também oferecem entrada direta. Um trabalho avulso gera apenas um código e um contexto de organização, com faixa etária “Não informada” e sem idade presumida. Não exige entrevista, aplicação ou preenchimento de avaliação completa. Materiais, correção/resultados, documentos e dados do processo ficam acessíveis em abas independentes. As pendências administrativas acompanham a modalidade escolhida.

Na avaliação completa, “Outra — descrever” aceita uma finalidade personalizada. O texto é salvo na mesma transação da avaliação, reutiliza uma finalidade ativa equivalente e não cria cadastros órfãos quando a avaliação falha.

## Documentos

O catálogo mostra declaração, atestado psicológico, relatório psicológico, relatório multiprofissional, laudo e parecer, com descrição de uso. Referência oficial consultada: Manual Orientativo de Registro e Elaboração de Documentos Psicológicos, CFP, 2025, p. 12 e seção 4: https://site.cfp.org.br/wp-content/uploads/2025/11/Manual_Orientativo.pdf. O relatório multiprofissional integra a modalidade relatório; o modelo exige delimitar equipe, autoria e contribuição de cada área. O sistema não assina por outros profissionais.

PDF e DOCX podem ser importados para uma prévia de texto, sem gravação nesta primeira etapa. O profissional confere a extração, substitui identificações por marcadores, escolhe a modalidade e confirma o texto antes de salvar. A importação cria um rascunho e mantém os bloqueios de revisão/aprovação existentes. O texto é apresentado para distribuição nas seções adequadas, sem inferir automaticamente qual trecho pertence a cada seção. A formatação original não é preservada. PDF digitalizado sem texto exige transcrição manual; não há OCR ou envio externo de documentos nesta entrega.

## Materiais de correção

Cada trabalho aceita folha de respostas, desenho, material gráfico ou outro material, com descrição e vínculo opcional à aplicação do instrumento. Formatos: PNG, JPG/JPEG, WEBP, PDF e DOCX; até 3 MB por arquivo. Imagens estáticas têm até 16 megapixels, são preservadas sem redimensionamento e convertidas para PNG, removendo EXIF/GPS e outros metadados pessoais. PDF e DOCX são validados pelo conteúdo; DOCX com macros/objetos incorporados, arquivos criptografados e estruturas acima dos limites são recusados.

O profissional confirma que o material está sem identificação pessoal e que tem autorização para seu uso. CPF, e-mail e telefone detectáveis em textos são recusados; nomes em imagens ou textos não podem ser identificados automaticamente com garantia. Não há detecção visual de identificadores nesta entrega. O nome original do arquivo não é persistido.

Os anexos ficam no mesmo PostgreSQL, com binário carregado apenas quando solicitado, metadados, hash SHA-256 e auditoria. Download exige sessão autenticada, usa `no-store`, nome genérico e cabeçalhos de anexo/sandbox. Não há diretório ou URL pública de uploads. Os anexos entram no backup transacional existente.

O envio de material não produz interpretação clínica, correção normativa ou diagnóstico automático. A entrada avulsa permite registrar resultados obtidos em fonte oficial e anotações técnicas do profissional. Isso não certifica a elegibilidade de instrumentos nem substitui as regras SATEPSI de aplicação profissional, que continuam nos serviços existentes.

## Migração e validação

Migração aditiva `0008`: coluna `avaliacoes.fluxo_entrada` com padrão “avaliacao” para os registros existentes e tabela `anexos_avaliacao`. A versão anterior recebeu primeiro compatibilidade com `0007` e `0008`, permitindo a atualização sem interromper o acesso.

Testes abrangem entrada independente, finalidade livre e rollback, tipos normativos, prévia sem persistência, bloqueios de emissão, validação de arquivos, remoção de metadados de imagens, vínculo ao processo correto, acesso autenticado, download privado e ida/volta em backup. O PostgreSQL descartável do CI recebe um schema temporário exclusivo para testar migração e upload. A homologação de navegador usa apenas banco e arquivos fictícios, com HTTPS local e certificado efêmero.
