# Planejamento tecnico

## Objetivo

Entregar um programa local com interface simples para resolver a instalacao de certificados `.pfx`/`.p12` em Linux, com foco no caminho mais confiavel para Linux Mint, Debian e Ubuntu:

- instalar dependencias necessarias
- importar certificado para NSS compartilhado dos navegadores Chromium-like
- importar para perfis Firefox detectados
- instalar CA/intermediaria no trust store do sistema quando fizer sentido

## Linguagem e stack escolhidas

### Linguagem principal

Python 3

Motivos:

- ja existe por padrao em Debian, Ubuntu e Mint
- boa integracao com subprocessos do sistema
- permite interface local sem depender de Electron, Node ou navegador externo
- reduz o custo de distribuicao para um utilitario pequeno

### Interface

Tkinter/ttk

Motivos:

- faz parte do ecossistema padrao do Python
- atende a exigencia de uma interface local simples
- evita empilhar dependencias extras de GUI para uma ferramenta operacional

Observacao:

- o bootstrap `run.sh` instala `python3-tk` automaticamente se o runtime grafico ainda nao estiver presente

### Ferramentas de sistema usadas

- `openssl` para validar o PFX/P12 e extrair certificados
- `pk12util` para importar PKCS#12 nas bases NSS
- `certutil` para criar e preparar bases NSS
- `apt-get` para instalar dependencias
- `update-ca-certificates` para publicar certificados no trust store do sistema
- `pkexec` ou `sudo` para as etapas que exigem root

## Estrutura proposta

```text
certificate-installer/
├── cert_installer/
│   ├── __init__.py
│   ├── app.py
│   └── core.py
├── context.txt
├── PLANEJAMENTO.md
├── README.md
├── root_helper.sh
└── run.sh
```

## Responsabilidade de cada arquivo

### `run.sh`

- verifica se `python3` existe
- garante que `tkinter` esteja disponivel
- sobe a interface com `python3 -m cert_installer.app`

### `root_helper.sh`

- concentra as acoes privilegiadas
- instala pacotes via `apt-get`
- publica certificados no trust store do sistema
- reduz a quantidade de comandos root espalhados no codigo Python

### `cert_installer/core.py`

- detecta sistema operacional e navegadores
- valida o PFX/P12
- detecta perfis do Firefox
- cria e prepara bases NSS
- executa importacoes
- faz extracao da cadeia CA/intermediaria

### `cert_installer/app.py`

- interface grafica
- selecao do arquivo
- captura de senhas
- marcacao dos destinos
- feedback de status e log
- execucao em thread para nao travar a tela

## Fluxo funcional

1. Usuario abre o app com `./run.sh`.
2. Bootstrap instala `python3-tk` se necessario.
3. Interface detecta:
   - distro
   - suporte a `apt`
   - presenca de `pkexec`/`sudo`
   - perfis Firefox
   - base NSS compartilhada do Chromium
4. Usuario escolhe o arquivo `.pfx`/`.p12`.
5. Usuario informa a senha do PFX.
6. Opcionalmente informa a senha do NSS/Firefox se existir senha primaria.
7. Usuario marca os alvos:
   - dependencias
   - Chromium-like
   - perfis Firefox
   - trust store do sistema
8. App valida o PFX com `openssl`.
9. App tenta o modo padrao do OpenSSL e cai para `-legacy` quando necessario.
10. App executa cada etapa e registra tudo no painel de log.

## Tratamento de erros

### Arquivo invalido

- arquivo ausente
- extensao inesperada
- caminho quebrado

Acao:

- bloquear execucao antes de chamar ferramentas do sistema

### Senha incorreta ou PFX corrompido

- falha na leitura com `openssl pkcs12`

Acao:

- abortar a execucao logo no inicio
- mostrar mensagem clara para o usuario revisar senha/arquivo

### PFX legado

- falha no modo padrao
- sucesso apenas com `openssl -legacy`

Acao:

- tentar automaticamente o modo legado
- registrar no resumo que o arquivo exigiu compatibilidade antiga

### Dependencias ausentes

- `pk12util`, `certutil` ou `openssl` inexistentes

Acao:

- orientar o app a instalar com `apt`
- se a instalacao falhar e os binarios continuarem ausentes, abortar

### Falha de elevacao

- ausencia de `pkexec` e `sudo`
- negacao de permissao

Acao:

- retornar erro dedicado
- explicar que as etapas de `apt` e trust store exigem privilegios

### Base NSS protegida por senha

- Firefox com senha primaria/master password

Acao:

- campo opcional de senha NSS
- enviar a senha por arquivo temporario, nao pela linha de comando

### PFX sem cadeia CA/intermediaria

- usuario marcou instalacao no sistema
- arquivo tem apenas certificado do cliente

Acao:

- registrar aviso
- pular somente a etapa de trust store
- manter importacao de navegadores, se aplicavel

### Falha parcial

- um alvo instala e outro nao

Acao:

- nao derrubar o processo inteiro sem necessidade
- continuar os alvos independentes
- mostrar resumo final de sucessos, avisos e erros

## Decisoes de seguranca

- senhas nao ficam hardcoded
- senhas do PFX e do NSS sao gravadas em arquivos temporarios com permissao `0600`
- uso de helper root isolado para reduzir superficie de erro
- interface nao imprime senhas no log

## Limites conhecidos

- fluxo de dependencias foi desenhado para distros Debian-like
- trust store do sistema depende de o PFX conter certificados CA/intermediarios
- se o ambiente grafico nao tiver agente de autenticacao do `pkexec`, pode ser necessario abrir o app pelo terminal com `sudo`

## Proximos passos possiveis

- empacotar como `.deb`
- criar `.desktop` para aparecer no menu do sistema
- permitir remocao/reinstalacao de certificados
- adicionar exportacao do log para arquivo
