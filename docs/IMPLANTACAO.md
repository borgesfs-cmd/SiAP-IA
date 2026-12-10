# Colocar o Synapsi no ar (sem instalar nada no Mac)

Synapsi é o nome oficial do produto. Os identificadores técnicos existentes (`siap-ia` e `borgesfs-cmd/SiAP-IA`) permanecem válidos nesta implantação.

Arquitetura escolhida, porque o computador local é antigo:

```
Navegador (Mac, celular)  →  Streamlit Community Cloud (roda o app, grátis)
                                       │
                                       └→ Neon (banco PostgreSQL, grátis)  ← os dados ficam aqui
```

Por que dois serviços: o Streamlit Cloud **apaga arquivos locais** quando o app reinicia. Por isso o banco
precisa ficar fora dele. Produção é o padrão e exige PostgreSQL com TLS e senha de acesso de pelo menos 16 caracteres. SQLite só em ambiente explicitamente marcado como desenvolvimento ou teste.

> Planos gratuitos e telas dessas plataformas mudam com frequência. Se algum botão tiver outro nome, procure a opção equivalente.

## 1. Banco de dados (Neon) — ~5 min
1. Acesse <https://neon.tech> e entre com sua conta GitHub ou Google.
2. **Create project** → nome `siap-ia` → região **São Paulo (sa-east-1)**, se disponível; senão, a mais próxima.
3. Na tela do projeto, clique em **Connect** e copie a *connection string*
   (começa com `postgresql://` e termina com `?sslmode=require`).
4. Guarde essa linha: ela é a senha do seu banco. Não a envie por chat nem e-mail.

## 2. Aplicativo (Streamlit Community Cloud) — ~10 min
1. Acesse <https://share.streamlit.io> e entre com a **conta GitHub** dona do repositório `siap-ia`.
   Autorize o acesso a repositórios privados quando for solicitado.
2. **Create app** → opção de implantar a partir do GitHub.
   - Repository: `borgesfs-cmd/SiAP-IA` · Branch: `main` · Main file: `app.py`
   - App URL: escolha algo discreto.
3. **Advanced settings**:
   - Python: **3.12** ou mais recente (testado em 3.12 e 3.14)
   - Secrets: cole o texto abaixo e **substitua todo o conteúdo entre aspas** pelos seus valores.
     Em `DATABASE_URL` vai a connection string inteira copiada do Neon. O texto de exemplo não funciona.
     ```toml
     DATABASE_URL = "postgresql://...copiado do Neon...?sslmode=require"
     APP_PASSWORD = "uma frase longa só sua"
     SIAP_AMBIENTE = "producao"
     ```
4. **Deploy**. A primeira subida leva alguns minutos. O inventário inicial é carregado automaticamente.
5. Depois de publicado: **Settings → Sharing** → deixe o app **privado** e convide só o seu e-mail.
   Ficam duas camadas de acesso: o login do Streamlit e a senha do app.

## Consultor IA (opcional; bloqueado por padrão em produção)

Não envie dados clínicos a provedores externos. A opção administrativa `SIAP_IA_EXTERNA = "somente_sinteticos"` destina-se exclusivamente a experimentos com dados sintéticos; não é um detector automático de anonimização. Não habilite para uso clínico sem revisão formal de privacidade.
1. Crie uma chave em <https://console.anthropic.com> → **API keys**. O uso é cobrado pela Anthropic; defina um limite de gastos no console.
2. No app, abra **🔑 Chave da API**, cole a chave e clique em **Testar e salvar**. Ela é guardada criptografada com a senha do app (`APP_PASSWORD`), então essa senha precisa estar nos Secrets.
3. Abra **💡 Consultor IA**, leia o termo, marque a concordância e clique em **Ativar**.

Se você trocar a `APP_PASSWORD`, a chave salva deixa de abrir: basta colá-la de novo. Alternativa avançada: colocar `ANTHROPIC_API_KEY = "..."` nos Secrets, que tem prioridade.

## Se aparecer erro
- **"Banco de dados não configurado corretamente"** (ou `UnicodeEncodeError … idna`): a `DATABASE_URL` está com o texto de exemplo, incompleta ou com espaços. No Streamlit, abra **Manage app → ⋮ → Settings → Secrets**, cole a connection string do Neon entre aspas e salve. O app reinicia sozinho.
- **"Não foi possível conectar"**: confira se o projeto no Neon existe e se a string foi copiada inteira, incluindo `?sslmode=require`.

## 3. Uso no dia a dia
- O app "dorme" após um período sem uso. Ao abrir, clique em *Wake up* e aguarde alguns segundos. Os dados estão no Neon e não se perdem.
- Faça um **backup mensal** em *Auditoria e backup* e guarde o arquivo numa pasta protegida.
  No Mac: Utilitário de Disco → *Arquivo → Nova Imagem → Imagem de Pasta*, com criptografia AES-256.
- Atualizações enviadas ao GitHub (branch `main`) são publicadas automaticamente. Trabalhe em branch separada e valide o CI antes de incorporar alterações.

## 4. Privacidade (lembrete)
- Não cadastre nome, CPF ou contato de avaliandos: use códigos (`AV-2026-001`). A tabela que liga código à pessoa fica **fora** do sistema, sob sua guarda.
- Evidências do SATEPSI são capturas de páginas públicas e não contêm dados pessoais.
- Os planos gratuitos não oferecem contrato de tratamento de dados. Por isso, não use dados identificáveis.

## Restauração segura (PRP ciclo 1)
O backup JSON não é criptografado. Proteja-o fora do aplicativo. A restauração preserva eventos de auditoria atuais e rejeita backups que alterem ou omitam verificações SATEPSI existentes, seus vínculos e identidades. Backups antigos incompatíveis precisam de recuperação assistida em ambiente isolado. Faça cópia protegida antes de restaurar.
