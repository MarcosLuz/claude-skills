# Skills do Claude Code (equipe Marcos Luz)

Marketplace de plugins para o Claude Code. Hoje tem um plugin, o **estudio**,
com as skills de produção de imagem e vídeo dos anúncios.

## Instalação (faz uma vez só)

Precisa ter o **Claude Code** instalado. Dentro dele, rode os dois comandos:

```
/plugin marketplace add MarcosLuz/claude-skills
```

```
/plugin install estudio@marcos-skills
```

Pronto. A partir daí as skills funcionam em qualquer pasta, em qualquer projeto,
e as atualizações chegam sozinhas quando o marketplace é atualizado.

Para forçar uma atualização:

```
/plugin marketplace update
```

## Pré-requisito: ffmpeg

As skills deste plugin usam ffmpeg. Instale uma vez, no PowerShell:

```powershell
winget install Gyan.FFmpeg
```

**Feche e reabra o terminal depois de instalar**, senão o ffmpeg não aparece no
PATH. Para conferir se funcionou:

```powershell
ffmpeg -version
```

Se a saída começar com `ffmpeg version`, está certo.

## Skills disponíveis

### `/estudio:realismo`

Tira o aspecto de plástico de imagem e vídeo gerados por IA: contraste local,
microtextura de pele, dessaturação leve, grão de filme e vinheta. Roda 100%
local, não envia arquivo para lugar nenhum e nunca altera os originais.

Uso típico, pedindo ao Claude em português:

> roda o realismo nessa pasta aqui: C:\Users\fulano\Downloads\anuncios

Ou direto no terminal:

```powershell
python "<pasta-do-plugin>\skills\realismo\scripts\realismo.py" "C:\caminho\da\pasta" --so-comparar
```

O `--so-comparar` gera o antes e depois lado a lado para aprovação, sem
processar o lote. Depois de aprovado, rode sem a flag.

**Nível padrão: `medio`.** Use `--nivel suave` em foto de produto e em qualquer
peça que vá receber texto por cima, porque o grão atrapalha a leitura.

**Na fábrica de anúncios, o realismo é o passo antes de queimar a legenda.**
Se rodar depois, o grão cai em cima do texto.

## Como adicionar uma skill nova ao plugin

1. Crie `plugins/estudio/skills/<nome>/SKILL.md`
2. Suba a `version` em `.claude-plugin/marketplace.json` e em
   `plugins/estudio/.claude-plugin/plugin.json`
3. Commit e push na `main`
4. A equipe roda `/plugin marketplace update`

## Ambiente

Testado no Windows 11 com Python 3.12. No Windows o comando é `python`, nunca
`python3` (o `python3` é o atalho da Microsoft Store e não executa o script).
